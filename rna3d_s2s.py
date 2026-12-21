"""Trace an existing alignment row to a deposited mmCIF RNA chain."""

import argparse
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import math
from pathlib import Path
import re
import sys


GAPS = frozenset("-.")
RNA_LETTERS = frozenset("ACGUTNRYKMSWBDHVX")


def canonical(sequence):
    key = sequence.upper().replace("T", "U")
    if any(letter not in RNA_LETTERS for letter in key):
        raise ValueError("Unsupported RNA letter")
    return key


def read_alignment(text, fmt, target, start=None):
    from Bio import AlignIO

    # Read Stockholm through the same parser as other Biopython workflows.
    aligned = AlignIO.read(StringIO(text), fmt)
    matches = [str(record.seq) for record in aligned if record.id == target]
    if len(matches) != 1:
        raise ValueError(f"Expected one exact alignment identifier {target!r}")
    row = matches[0]
    letters = canonical("".join(c for c in row if c not in GAPS))
    if not letters:
        raise ValueError("Target row contains no residues")
    numbers = re.search(r"/(\d+)-(\d+)$", target)
    step = 1
    if numbers:
        first, last = (int(v) for v in numbers.groups())
        if min(first, last) < 1 or abs(last - first) + 1 != len(letters):
            raise ValueError("Target identifier range disagrees with ungapped row")
        if start is not None and start != first:
            raise ValueError("Explicit start disagrees with target identifier range")
        start = first
        step = -1 if first > last else 1
    elif start is None:
        start = 1
    if type(start) is not int or start < 1:
        raise ValueError("Target start must be a positive integer")
    return row, letters, start, step


def category(doc, prefix, fields):
    cols = []
    for key in fields:
        if prefix + key not in doc:
            raise ValueError(f"Missing mmCIF field {prefix + key}")
        cols.append(doc[prefix + key])
    if len({len(v) for v in cols}) != 1:
        raise ValueError(f"Inconsistent mmCIF category {prefix}")
    return zip(*cols)


def marker(value):
    return None if value in (".", "?") else value


def structure_read(text, author_chain, model, label_chain=None):
    from Bio.PDB.MMCIF2Dict import MMCIF2Dict

    doc = MMCIF2Dict(StringIO(text))
    scheme = list(category(doc, "_pdbx_poly_seq_scheme.",
                           ["asym_id", "entity_id", "seq_id", "mon_id", "pdb_strand_id",
                            "auth_seq_num", "pdb_ins_code"]))
    candidate_labels = {row[0] for row in scheme if row[4] == author_chain}
    if label_chain is None:
        if len(candidate_labels) != 1:
            raise ValueError(f"Expected one polymer label chain for {author_chain!r}. "
                             f"Choose explicitly from {sorted(candidate_labels)}.")
        label_chain = next(iter(candidate_labels))
    if label_chain not in candidate_labels:
        raise ValueError("Label chain does not belong to the author chain")
    chain = sorted((row for row in scheme if row[0] == label_chain and row[4] == author_chain),
                   key=lambda row: int(row[2]))
    if len({row[1] for row in chain}) != 1:
        raise ValueError("Label chain resolves to multiple polymer entities")
    entity = chain[0][1]
    sequences = [canonical("".join(sequence.split())) for ident, kind, sequence in
                 category(doc, "_entity_poly.", ["entity_id", "type", "pdbx_seq_one_letter_code_can"])
                 if ident == entity and kind == "polyribonucleotide"]
    if len(sequences) != 1:
        raise ValueError("Expected one RNA polymer canonical sequence in the mmCIF")
    polymer = sequences[0]
    if [int(row[2]) for row in chain] != list(range(1, len(polymer) + 1)):
        raise ValueError("Polymer scheme has missing, duplicate or unsupported label sequence indices")

    atoms = category(doc, "_atom_site.", ["pdbx_PDB_model_num", "label_asym_id", "label_seq_id",
                     "auth_asym_id", "auth_seq_id", "pdbx_PDB_ins_code", "label_comp_id",
                     "Cartn_x", "Cartn_y", "Cartn_z", "occupancy"])
    seen_model = False
    observed = {}
    for atom in atoms:
        m, label, seq, auth, residue, ins, comp, x, y, z, occupancy = atom
        if int(m) != model:
            continue
        seen_model = True
        if label != label_chain or marker(seq) is None:
            continue
        number = int(seq)
        if not 1 <= number <= len(chain) or auth != author_chain:
            raise ValueError("Atom cites an inconsistent chain or label sequence position")
        occ = 1 if marker(occupancy) is None else float(occupancy)
        if not math.isfinite(occ) or occ < 0:
            raise ValueError("Invalid atom occupancy")
        if occ == 0 or any(marker(v) is None for v in (x, y, z)):
            continue
        if not all(math.isfinite(float(v)) for v in (x, y, z)):
            raise ValueError("Non-finite atom coordinate")
        key = (residue, marker(ins) or "")
        if marker(residue) is None:
            raise ValueError("Observed residue lacks an author identifier")
        previous, comps = observed.setdefault(number, (key, set()))
        if previous != key:
            raise ValueError("Conflicting author residue identifiers for one label position")
        comps.add(comp)
    if not seen_model:
        raise ValueError(f"Model {model} does not exist")

    residues = []
    used_author = set()
    for _, _, seq, mon, _, residue, ins in chain:
        number = int(seq)
        key, comps = observed.get(number, ((marker(residue), marker(ins) or ""), set()))
        if comps:
            if key in used_author:
                raise ValueError("Observed author residue key is not unique in this chain")
            used_author.add(key)
        residues.append(dict(model=model, auth_chain=author_chain, label_chain=label_chain,
                             label_seq_id=number, auth_seq_id=key[0], insertion=key[1],
                             component=mon, observed_components=sorted(comps),
                             base=polymer[number - 1], observed=bool(comps)))
    return polymer, residues


class AmbiguousMapping(ValueError):
    def __init__(self, first, last):
        self.first = first
        self.last = last
        super().__init__("Multiple exact correspondences; supply an explicit mapping")


def embedding(shorter, longer):
    def greedy(a, b):
        indices = []
        start = 0
        for letter in a:
            match = b.find(letter, start)
            if match < 0:
                return None
            indices.append(match)
            start = match + 1
        return indices

    first = greedy(shorter, longer)
    if first is None:
        raise ValueError("No exact ordered correspondence; supply an explicit mapping")
    reverse = greedy(shorter[::-1], longer[::-1])
    last = [len(longer) - 1 - i for i in reversed(reverse)]
    return first, last


def pairs_for(target, polymer, start, explicit=None, step=1):
    if explicit is not None:
        pairs = []
        if not isinstance(explicit, dict) or not isinstance(explicit.get("pairs"), list):
            raise ValueError("Explicit mapping must contain a pairs list")
        for row in explicit["pairs"]:
            if (not isinstance(row, dict)
                    or type(row.get("target_index")) is not int
                    or type(row.get("label_seq_id")) is not int):
                raise ValueError("Explicit rows require integer target_index and label_seq_id")
            i, j = step * (row["target_index"] - start), row["label_seq_id"] - 1
            if not 0 <= i < len(target) or not 0 <= j < len(polymer):
                raise ValueError("Explicit mapping is outside the target or structure")
            if target[i] in "ACGU" and target[i] != polymer[j]:
                raise ValueError("Explicit mapping does not agree with known RNA base")
            if pairs and (i <= pairs[-1][0] or j <= pairs[-1][1]):
                raise ValueError("Explicit mapping must be unique and increasing on both sides")
            pairs.append((i, j))
        if not pairs:
            raise ValueError("Explicit mapping is empty")
        return pairs, "explicit"
    if any(c not in "ACGU" for c in target + polymer):
        raise ValueError("Non-canonical or ambiguous letters require an explicit mapping")
    target_short = len(target) <= len(polymer)
    first, last = embedding(target, polymer) if target_short else embedding(polymer, target)

    def orient(indices):
        return list(enumerate(indices)) if target_short else [(i, j) for j, i in enumerate(indices)]

    if first != last:
        def display(indices):
            return [{"target_index": start + i * step, "label_seq_id": j + 1} for i, j in orient(indices)]

        raise AmbiguousMapping(display(first), display(last))
    return orient(first), "unique_exact"


def map_columns(row, start, pairs, residues, step=1, absent="outside_structure"):
    by_target = dict(pairs)
    rows = []
    index = 0
    for column, symbol in enumerate(row, 1):
        if symbol in GAPS:
            rows.append(dict(column=column, target_index=None, symbol=symbol, status="gap", residue=None))
            continue
        pos = by_target.get(index)
        residue = residues[pos] if pos is not None else None
        status = absent if residue is None else ("observed" if residue["observed"] else "unresolved")
        rows.append(dict(column=column, target_index=start + index * step, symbol=symbol, status=status, residue=residue))
        index += 1
    return rows


def map_report(alignment, structure, fmt, target, chain, model=1, label_chain=None, start=None, explicit=None):
    alignment_bytes, structure_bytes = Path(alignment).read_bytes(), Path(structure).read_bytes()
    row, target_sequence, start, step = read_alignment(alignment_bytes.decode("utf-8"), fmt, target, start)
    polymer, residues = structure_read(structure_bytes.decode("utf-8"), chain, model, label_chain)
    pairs, mode = pairs_for(target_sequence, polymer, start, explicit, step)
    columns = map_columns(row, start, pairs, residues, step,
                          "unmapped" if mode == "explicit" else "outside_structure")
    explicit_digest = None if explicit is None else sha256(json.dumps(
        explicit, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return dict(schema_version=1, target=target, start=start, target_step=step,
                alignment_index_base=1, polymer_index_base=1,
                alignment_sha256=sha256(alignment_bytes).hexdigest(),
                structure_sha256=sha256(structure_bytes).hexdigest(),
                explicit_mapping_sha256=explicit_digest, structure_chain=chain, model=model,
                mapping_policy=mode, columns=columns)


def author_key(model, chain, number, insertion):
    return model, chain, str(number), insertion


class MappingIndex:
    """Snapshot a report for direct column and observed-residue lookup."""

    def __init__(self, report):
        self.columns = tuple(deepcopy(report["columns"]))
        self._observed = {}
        for row in self.columns:
            if row["status"] != "observed":
                continue
            residue = row["residue"]
            key = author_key(residue["model"], residue["auth_chain"],
                             residue["auth_seq_id"], residue["insertion"])
            if key in self._observed:
                raise ValueError("Duplicate observed author key in report")
            self._observed[key] = row["column"]

    def column(self, ordinal):
        if type(ordinal) is not int or not 1 <= ordinal <= len(self.columns):
            raise ValueError("Alignment column is out of range")
        return deepcopy(self.columns[ordinal - 1])

    def reverse(self, model, chain, number, insertion=""):
        key = author_key(model, chain, number, insertion)
        return self._observed.get(key)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("map")
    build.add_argument("alignment", type=Path)
    build.add_argument("structure", type=Path)
    build.add_argument("--format", choices=["stockholm", "fasta"], required=True)
    build.add_argument("--target", required=True)
    build.add_argument("--chain", required=True)
    build.add_argument("--label-chain")
    build.add_argument("--model", type=int, default=1)
    build.add_argument("--start", type=int)
    build.add_argument("--pairs", type=Path)
    forward = sub.add_parser("column")
    forward.add_argument("report", type=Path)
    forward.add_argument("column", type=int)
    backward = sub.add_parser("residue")
    backward.add_argument("report", type=Path)
    backward.add_argument("--model", type=int, default=1)
    backward.add_argument("--chain", required=True)
    backward.add_argument("--number", required=True)
    backward.add_argument("--insertion", default="")
    args = parser.parse_args(argv)
    try:
        if args.command == "map":
            explicit = json.loads(args.pairs.read_text()) if args.pairs else None
            result = map_report(args.alignment, args.structure, args.format, args.target, args.chain,
                                args.model, args.label_chain, args.start, explicit)
        else:
            index = MappingIndex(json.loads(args.report.read_text()))
            if args.command == "column":
                result = index.column(args.column)
            else:
                result = dict(column=index.reverse(args.model, args.chain, args.number, args.insertion))
    except AmbiguousMapping as exc:
        print(json.dumps(dict(error=str(exc), earliest=exc.first, latest=exc.last)), file=sys.stderr)
        return 1
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
