"""Extract selected chains from local coordinate files and record their origin."""

import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import sys
from tempfile import mkdtemp


@dataclass(frozen=True)
class Record:
    model: int
    chain: str
    line: int
    atom_id: str | None
    text: str


def read_pdb(text):
    """Parse PDB atom and TER rows, preserving all coordinate columns."""
    rows = []
    models = []
    current = None
    explicit = None
    pending_chain = ""
    for number, line in enumerate(text.splitlines(), 1):
        kind = line[:6].strip()
        if kind == "MODEL":
            if explicit is False or current is not None:
                raise ValueError(f"Unexpected MODEL at line {number}")
            explicit = True
            try:
                models.append(int(line[10:14]))
            except ValueError as exc:
                raise ValueError(f"Invalid MODEL number at line {number}") from exc
            current = len(models)
        elif kind == "ENDMDL":
            if explicit is not True or current is None:
                raise ValueError(f"Unexpected ENDMDL at line {number}")
            current = None
            pending_chain = ""
        elif kind in ("ATOM", "HETATM"):
            if explicit is None:
                explicit = False
                models.append(1)
                current = 1
            if current is None or len(line) < 54:
                raise ValueError(f"Truncated or out-of-model atom at line {number}")
            try:
                xyz = tuple(float(line[start:start + 8]) for start in (30, 38, 46))
            except ValueError as exc:
                raise ValueError(f"Invalid coordinate at line {number}") from exc
            if not all(map(math.isfinite, xyz)):
                raise ValueError(f"Non-finite coordinate at line {number}")
            pending_chain = line[21].strip()
            rows.append(Record(current, pending_chain, number, line[6:11].strip(), line))
        elif kind == "TER" and current is not None:
            chain = line[21].strip() if len(line) > 21 else pending_chain
            if rows and rows[-1].atom_id is not None and rows[-1].model == current:
                rows.append(Record(current, chain, number, None, line))
            pending_chain = ""
    if explicit and current is not None:
        raise ValueError("Missing ENDMDL")
    if not rows:
        raise ValueError("No PDB coordinates")
    return models, rows


def read_cif(text):
    """Parse atom_site values without remapping auth or label identifiers."""
    try:
        from Bio.PDB.MMCIF2Dict import MMCIF2Dict
    except ImportError as exc:
        raise ValueError("mmCIF support requires the 'cif' extra (Biopython)") from exc

    document = MMCIF2Dict(StringIO(text))
    doc = {k: v for k, v in document.items() if k.startswith("_atom_site.")}
    required = ("id", "auth_asym_id", "label_asym_id", "auth_seq_id", "label_seq_id",
                "pdbx_PDB_ins_code", "label_comp_id", "label_atom_id", "label_alt_id",
                "Cartn_x", "Cartn_y", "Cartn_z")
    for name in required:
        if f"_atom_site.{name}" not in doc:
            raise ValueError(f"Missing atom_site field {name}")
    count = len(doc["_atom_site.id"])
    if not count or any(len(v) != count for v in doc.values()):
        raise ValueError("Empty or inconsistent mmCIF atom_site block")

    models = {}
    rows = []
    for idx, atom_id in enumerate(doc["_atom_site.id"]):
        model = doc.get("_atom_site.pdbx_PDB_model_num")
        serial = int(model[idx]) if model else 1
        ordinal = models.setdefault(serial, len(models) + 1)
        chain = doc["_atom_site.auth_asym_id"][idx]
        xyz = tuple(float(doc[f"_atom_site.Cartn_{axis}"][idx]) for axis in "xyz")
        if not all(map(math.isfinite, xyz)):
            raise ValueError(f"Non-finite coordinate for mmCIF atom {atom_id}")
        rows.append(Record(ordinal, chain, idx + 1, atom_id, ""))
    return list(models), rows, doc


def select_batch(rows, requests):
    outputs = [[] for _ in requests]
    by_chain = defaultdict(list)
    for output, (model, chains) in zip(outputs, requests):
        for chain in chains:
            by_chain[model, chain].append(output)
    for row in rows:
        for output in by_chain.get((row.model, row.chain), ()):
            output.append(row)
    return outputs


def request_list(plan, models):
    if not isinstance(plan, dict) or not plan:
        raise ValueError("Plan must be a nonempty object keyed by output names")
    names = set()
    requests = []
    for name, request in plan.items():
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
            raise ValueError(f"Invalid output name {name!r}")
        slug = name.casefold()
        if slug in names:
            raise ValueError(f"Conflicting output name {name!r}")
        names.add(slug)
        if not isinstance(request, dict) or set(request) - {"model", "chains"}:
            raise ValueError(f"Invalid selection for {name!r}")
        if "model" not in request and len(models) != 1:
            raise ValueError(f"Choose an explicit MODEL ordinal for {name!r}")
        model = request.get("model", 1)
        if type(model) is not int or not 1 <= model <= len(models):
            raise ValueError(f"MODEL ordinal out of range for {name!r}")
        chains = request.get("chains")
        if (not isinstance(chains, list) or not chains
                or any(not isinstance(c, str) or c != c.strip() for c in chains)
                or len(set(chains)) != len(chains)):
            raise ValueError(f"Expected distinct chain IDs for {name!r}")
        requests.append((model, frozenset(chains)))
    return requests


def read_normalizer():
    try:
        import rnapuzzles
        from rnapuzzles.pdb.normalizer import PDBNormalizer
    except ImportError as exc:
        raise ValueError("The evaluation-1.4rc1 profile requires RNA-Puzzles toolkit 1.4.0rc1") from exc
    if rnapuzzles.__version__ != "1.4.0rc1":
        raise ValueError("The evaluation-1.4rc1 profile requires RNA-Puzzles toolkit 1.4.0rc1")
    data = Path(rnapuzzles.__file__).parent / "data"
    residues, atoms = data / "residues.list", data / "atoms.list"
    normalizer = PDBNormalizer(residues, atoms, keep_unsupported=True)
    identity = {p.name: sha256(p.read_bytes()).hexdigest() for p in (residues, atoms)}
    return normalizer, identity


def pdb_identity(line):
    return dict(chain=line[21].strip(), residue=line[22:26].strip(),
                insertion=line[26].strip(), component=line[17:20].strip(),
                atom=line[12:16].strip(), altloc=line[16].strip(),
                record=line[:6].strip())


def cif_identity(doc, idx):
    def field(name):
        return doc["_atom_site." + name][idx]

    return {name: field(name) for name in
            ("auth_asym_id", "label_asym_id", "auth_seq_id", "label_seq_id", "pdbx_PDB_ins_code",
             "label_comp_id", "label_atom_id", "label_alt_id")}


def prepare_pdb_output(path, selected, normalizer):
    # Atomicity is provided by the caller's staging directory.
    path.write_text("".join(row.text + "\n" for row in selected) + "END\n", encoding="ascii")
    if normalizer is None:
        mapping = []
        for number, row in enumerate(selected, 1):
            if row.atom_id is not None:
                identity = pdb_identity(row.text)
                mapping.append(dict(source_row=row.line, output_row=number, atom_id=row.atom_id,
                                    before=identity, after=identity.copy()))
        return mapping

    origin = {row.atom_id: row for row in selected if row.atom_id is not None}

    if len(origin) != sum(row.atom_id is not None for row in selected):
        raise ValueError("Normalization requires unique PDB atom serials")
    clean = path.with_suffix(".normalized.pdb")
    with redirect_stdout(sys.stderr):
        if not normalizer.parse(path, clean):
            raise ValueError("RNA-Puzzles normalization failed")
    mapping = []
    used = set()
    for number, new in enumerate(clean.read_text(encoding="ascii").splitlines(), 1):
        if not new.startswith(("ATOM  ", "HETATM")):
            continue
        atom_id = new[6:11].strip()
        old = origin.get(atom_id)
        if old is None or atom_id in used or old.text[30:54] != new[30:54]:
            raise ValueError("Normalizer changed atomic coordinates or correspondence")
        used.add(atom_id)
        mapping.append(dict(source_row=old.line, output_row=number, atom_id=atom_id,
                            before=pdb_identity(old.text), after=pdb_identity(new),
                            occupancy_before=old.text[54:60].strip(),
                            occupancy_after=new[54:60].strip()))
    mapping.extend(dict(source_row=row.line, output_row=None, atom_id=atom_id,
                        before=pdb_identity(row.text), after=None)
                   for atom_id, row in origin.items() if atom_id not in used)
    clean.replace(path)
    return mapping


def prepare_cif_output(path, selected, doc):
    from Bio.PDB import MMCIFIO

    indices = [row.line - 1 for row in selected]
    subset = {field: [values[idx] for idx in indices] for field, values in doc.items()}
    subset["data_"] = "chain_selection"
    writer = MMCIFIO()
    writer.set_dict(subset)
    writer.save(str(path))
    return [dict(source_row=row.line, output_row=number, atom_id=row.atom_id,
                 before=cif_identity(doc, row.line - 1), after=cif_identity(doc, row.line - 1))
            for number, row in enumerate(selected, 1)]


def process(source, plan, destination, profile="preserve"):
    """Publish one new directory of selected coordinates and correspondence."""
    source, destination = Path(source), Path(destination)
    if os.path.lexists(destination):
        raise FileExistsError(f"Output directory exists: {destination}")
    # Reserve a sibling lock so two invocations cannot publish to the same path.
    lock = destination.with_name("." + destination.name + ".lock")
    lock.mkdir()
    stage = None
    try:
        source_bytes = source.read_bytes()
        suffix = source.suffix.lower()
        if suffix in (".pdb", ".ent"):
            suffix = ".pdb"
            models, rows = read_pdb(source_bytes.decode("ascii"))
            doc = None
        elif suffix in (".cif", ".mmcif"):
            suffix = ".cif"
            models, rows, doc = read_cif(source_bytes.decode("utf-8"))
        else:
            raise ValueError("Use a .pdb, .ent, .cif or .mmcif file")
        requests = request_list(plan, models)
        if profile == "evaluation-1.4rc1" and doc is None:
            normalizer, rules = read_normalizer()
        elif profile == "preserve":
            normalizer, rules = None, None
        else:
            raise ValueError("The specified normalization profile requires PDB input")
        stage = Path(mkdtemp(prefix="." + destination.name + ".", dir=destination.parent))
        summary = dict(source_sha256=sha256(source_bytes).hexdigest(),
                       profile=profile, rules_sha256=rules, outputs={})
        for name, selection, selected in zip(plan, requests, select_batch(rows, requests)):
            model, chains = selection
            missing = chains - {row.chain for row in selected if row.atom_id is not None}
            if missing:
                raise ValueError(f"Selection {name!r} has missing chains: {sorted(missing)}")
            filename = name + suffix
            path = stage / filename
            mapping = (prepare_pdb_output(path, selected, normalizer) if doc is None
                       else prepare_cif_output(path, selected, doc))
            (stage / (name + ".json")).write_text(json.dumps(mapping, separators=(",", ":")) + "\n")
            summary["outputs"][name] = dict(coordinates=filename, sha256=sha256(path.read_bytes()).hexdigest(),
                                              model_ordinal=model, model_serial=models[model - 1],
                                              chains=sorted(chains),
                                              atoms_written=sum(item["output_row"] is not None for item in mapping),
                                              atoms_dropped=sum(item["output_row"] is None for item in mapping))
        (stage / "manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
        if os.path.lexists(destination):
            raise FileExistsError(f"Output directory exists: {destination}")
        stage.rename(destination)
        return summary
    finally:
        if stage is not None and stage.exists():
            shutil.rmtree(stage)
        lock.rmdir()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--profile", choices=["preserve", "evaluation-1.4rc1"], default="preserve")
    args = parser.parse_args(argv)

    def unique_keys(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Plan contains duplicate object keys")
        return obj

    try:
        plan = json.loads(args.plan.read_text(), object_pairs_hook=unique_keys)
        old_handler = signal.signal(signal.SIGTERM, interrupted)
        try:
            manifest = process(args.source, plan, args.destination, args.profile)
        finally:
            signal.signal(signal.SIGTERM, old_handler)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    print(json.dumps(manifest, separators=(",", ":")))


def interrupted(_signum, _frame):
    raise InterruptedError("Interrupted before publishing the output")


if __name__ == "__main__":
    main()
