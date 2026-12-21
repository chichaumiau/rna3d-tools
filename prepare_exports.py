"""Prepare documented CT/BPSEQ and PDB exports for pinned Assemble2 replay."""

import argparse
import hashlib
from heapq import heappop, heappush
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from xml.etree import ElementTree as ET

from rna3d_pdb_batch import read_pdb


ASSEMBLE2_UPSTREAM = "1e8840f8973d18168f1bd8fc1565313096119ecd"
ASSEMBLE2_SHA = "f9f7261c540e0041846a5408147238adc6b4f4e1"
COORDINATE_READER_SHA = "dd562b609ad1b2b418479377321a8e2bbe5c5edd"
RESIDUES = {"A", "C", "G", "U"}
ATOM_ALIASES = {"OP1": "O1P", "OP2": "O2P", "OP3": "O3P"}
BACKBONE_ATOMS = frozenset("P PA PB PG O1P O2P O3P O1A O2A O3A O1B O2B O3B O1G O2G O3G "
                           "C1' C2' O2' C3' O3' C4' O4' C5' O5'".split())
BASE_ATOMS = {base: frozenset(atoms.split()) for base, atoms in {
    "A": "N9 C8 N7 C5 N6 C6 N1 C2 N3 C4", "C": "N1 C6 C5 N4 C4 N3 O2 C2",
    "G": "N9 C8 N7 C5 O6 C6 N1 N2 C2 N3 C4", "U": "N1 C6 C5 O4 C4 N3 O2 C2",
}.items()}


def read_secondary(path, file_format):
    return parse_secondary(path.read_bytes().decode("ascii"), file_format)


def parse_secondary(text, file_format):
    lines = [line.split() for line in text.splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        raise ValueError("Secondary structure is empty")
    is_ct = file_format == "ct"
    if is_ct and int(lines.pop(0)[0]) != len(lines):
        raise ValueError("CT must contain one complete structure")
    sequence, partners = [], []
    for position, row in enumerate(lines, 1):
        if len(row) != (6 if is_ct else 3) or int(row[0]) != position:
            raise ValueError(f"Expected a complete row for position {position}")
        if row[1] not in RESIDUES:
            raise ValueError(f"Unsupported residue at position {position}")
        if is_ct:
            previous, following = int(row[2]), int(row[3])
            if (previous, following) != (position - 1, position + 1 if position < len(lines) else 0):
                raise ValueError(f"CT backbone breaks require manual review at position {position}")
            int(row[5])
        sequence.append(row[1])
        partners.append(int(row[4] if is_ct else row[2]))
    if not sequence:
        raise ValueError("Secondary structure has no residue rows")
    for position, partner in enumerate(partners, 1):
        if partner and (not 0 < partner <= len(sequence) or partner == position
                        or partners[partner - 1] != position):
            raise ValueError(f"Invalid or non-reciprocal partner at position {position}")
    return "".join(sequence), [(i, j) for i, j in enumerate(partners, 1) if i < j]


def read_coordinates(text, chain, model):
    models, records = read_pdb(text)
    if model is None and len(models) != 1:
        raise ValueError("Multiple models require an explicit --model ordinal")
    model = 1 if model is None else model
    if not 1 <= model <= len(models):
        raise ValueError(f"Model ordinal {model} is out of range")
    residues, preceding_label = {}, None
    for record in records:
        line = record.text
        if record.model != model or record.chain != chain or not line.startswith("ATOM  "):
            continue
        if line[16] != " ":
            raise ValueError(f"Alternate location requires review at PDB line {record.line}")
        residue = line[17:20].strip()
        label = f"{int(line[22:26])}{line[26].strip()}"
        if residue not in RESIDUES or not re.fullmatch(r"-?\d+[A-Za-z]?", label):
            raise ValueError(f"Unsupported source residue {residue} {chain}:{label}")
        if label != preceding_label and label in residues:
            raise ValueError(f"Source residue {chain}:{label} recurs out of order")
        preceding_label = label
        saved_residue, atoms = residues.setdefault(label, (residue, {}))
        atom = line[12:16].strip().replace("*", "'")
        atom = ATOM_ALIASES.get(atom, atom)
        if not atom or residue != saved_residue or atom in atoms:
            raise ValueError(f"Conflicting source residue or atom at PDB line {record.line}")
        if atom not in BACKBONE_ATOMS and atom not in BASE_ATOMS[residue]:
            raise ValueError(f"Pinned Assemble2 cannot represent atom {atom!r} at PDB line {record.line}")
        atoms[atom] = [line[start:start + 8].strip() for start in (30, 38, 46)]
    if not residues:
        raise ValueError(f"No ATOM residues in model {model} chain {chain!r}")
    return model, residues


def grouped_helices(pairs):
    unused = set(pairs)
    helices = []
    active_ends = []
    for first, last in pairs:
        if (first, last) not in unused:
            continue
        length = 0
        while (first + length, last - length) in unused:
            unused.remove((first + length, last - length))
            length += 1
        # Starts are ordered. Only earlier ends still to the right can cross this helix.
        while active_ends and active_ends[0] <= first:
            heappop(active_ends)
        crossing = bool(active_ends and active_ends[0] < last)
        heappush(active_ends, last)
        helices.append((first, last, length, crossing))
    return helices


def write_xml(path, element):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(element).write(path, encoding="utf-8", xml_declaration=True)


def write_project(root, name, chain, sequence, pairs, residues, record):
    molecule_id, secondary_id, tertiary_id = (f"{i:024x}.rnaml" for i in (1, 2, 3))
    doc = ET.Element("rnaml")
    molecule = ET.SubElement(doc, "molecule", type="rna")
    ET.SubElement(ET.SubElement(molecule, "identity"), "name").text = chain
    ET.SubElement(ET.SubElement(molecule, "sequence", length=str(len(sequence))),
                  "seq-data").text = sequence
    write_xml(root / "Molecules" / molecule_id, doc)

    doc = ET.Element("rnaml")
    tertiary = ET.SubElement(doc, "tertiary-structure", {"name": name, "molecule-ids": molecule_id})
    for position, (label, (_, atoms)) in enumerate(residues.items(), 1):
        base = ET.SubElement(tertiary, "base", {"base-id": label, "position": str(position)})
        for atom, (x, y, z) in atoms.items():
            ET.SubElement(base, "atom", type=atom, x=x, y=y, z=z)
    write_xml(root / "TertiaryStructures" / tertiary_id, doc)

    doc = ET.Element("rnaml")
    secondary = ET.SubElement(doc, "structure-annotation", {
        "name": name, "molecule-ids": molecule_id, "tertiary-structure-id": tertiary_id,
    })
    for index, (first, last, length, crossing) in enumerate(grouped_helices(pairs), 1):
        attrs = {"name": f"H{index}", "base5-id": str(first), "base3-id": str(last), "length": str(length)}
        if crossing:
            attrs["type"] = "pseudoknot"
        ET.SubElement(secondary, "helix", attrs)
    display = ET.SubElement(secondary, "secondary-structure-display")
    for index in range(len(sequence)):
        row, col = divmod(index, 20)
        ET.SubElement(display, "ss-base-coord", {
            "base-id": str(index + 1), "x": str(40 + 24 * col), "y": str(50 + 32 * row),
        })
    write_xml(root / "SecondaryStructures" / secondary_id, doc)
    session = ET.Element("session")
    ET.SubElement(session, "user-selections")
    write_xml(root / ".session.xml", session)
    (root / "source-provenance.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def prepare(secondary, file_format, pdb, chain, model, output):
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}")
    secondary_bytes, pdb_bytes = secondary.read_bytes(), pdb.read_bytes()
    sequence, pairs = parse_secondary(secondary_bytes.decode("ascii"), file_format)
    model, residues = read_coordinates(pdb_bytes.decode("ascii"), chain, model)
    observed = "".join(base for base, _ in residues.values())
    if sequence != observed:
        raise ValueError("Secondary-structure sequence and selected deposited chain differ")
    source = {role: {"filename": path.name, "sha256": hashlib.sha256(data).hexdigest()}
              for role, path, data in (("secondary", secondary, secondary_bytes), ("coordinates", pdb, pdb_bytes))}
    labels = list(residues)
    record = {"schema": "rna3d.assemble-migration/1.0.0", "purpose": "documented interchange preparation",
              "target_upstream_commit": ASSEMBLE2_UPSTREAM, "target_commit": ASSEMBLE2_SHA,
              "coordinate_reader_commit": COORDINATE_READER_SHA, "format": file_format,
              "source_sha256": source, "model_ordinal": model, "chain": chain,
              "coordinates_angstrom": True, "pairs": pairs, "sequence": sequence,
              "source_residue_labels": labels, "atom_count": sum(len(atoms) for _, atoms in residues.values()),
              "display_coordinates": "generated grid for replay", "native_project": False}
    temporary = Path(tempfile.mkdtemp(prefix=".assemble-preparation-", dir=output.parent))
    try:
        write_project(temporary, secondary.stem, chain, sequence, pairs, residues, record)
        temporary.rename(output)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("format", choices=("ct", "bpseq"))
    parser.add_argument("secondary", type=Path)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--chain", required=True)
    parser.add_argument("--model", type=int, help="one-based model ordinal")
    args = parser.parse_args(argv)
    if len(args.chain) != 1 or not args.chain.strip():
        parser.error("choose one non-blank PDB chain")
    if args.model is not None and args.model < 1:
        parser.error("model ordinal must be positive")
    try:
        record = prepare(args.secondary, args.format, args.pdb, args.chain, args.model, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Assemble export preparation: {error}\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
