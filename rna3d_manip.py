"""Observe and compare fragments of deposited RNA structures."""

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from string import ascii_uppercase

import numpy as np


BASES = frozenset("ACGU")
FIT_ATOMS = ("C1'", "C3'", "C4'")
CONTACT_ATOMS = frozenset(("N1", "N2", "N3", "N4", "N6", "N7", "O2", "O4", "O6"))
GEOMETRY_ATOMS = frozenset((*FIT_ATOMS, "O3'", "P", "O4'")) | CONTACT_ATOMS


@dataclass(frozen=True)
class Residue:
    chain: str
    number: int
    insertion: str
    name: str
    segment: int
    atoms: dict = field(default_factory=dict)

    @property
    def position(self):
        return (self.chain, self.number, self.insertion)


def read_pdb(lines, model=1):
    """Read one model ordinal, retaining chain, insertion and TER identity."""
    residues = []
    current = None
    seen = set()
    conformers = []
    ordinal = 0
    active = model == 1
    segment = 0
    for line in lines:
        record = line[:6].strip()
        if record == "MODEL":
            ordinal += 1
            active = ordinal == model
        if not active:
            continue
        if record == "ENDMDL":
            break
        if record == "TER":
            segment += 1
            current = None
        if record not in {"ATOM", "HETATM"}:
            continue
        if len(line) < 60:
            raise ValueError("Truncated coordinate record")
        name = line[17:20].strip()
        key = (segment, line[21].strip(), int(line[22:26]), line[26].strip(), name)
        if current != key:
            if key in seen:
                raise ValueError("Residue records must be contiguous within each TER segment")
            seen.add(key)
            current = key
            residues.append(Residue(*key[1:], segment))
            conformers.append({})
        atom = line[12:16].strip().replace("*", "'")
        if name not in BASES or atom not in GEOMETRY_ATOMS:
            continue
        alt = line[16].strip()
        occupancy = float(line[54:60])
        coords = tuple(float(line[col:col + 8]) for col in (30, 38, 46))
        if not all(map(math.isfinite, (*coords, occupancy))):
            raise ValueError("Nonfinite coordinate or occupancy")
        group = conformers[-1].setdefault(alt, {})
        if atom not in group or occupancy > group[atom][0]:
            group[atom] = (occupancy, coords)
    if not residues:
        raise ValueError(f"No coordinate records for model {model}")
    for residue, groups in zip(residues, conformers):
        alts = sorted(alt for alt in groups if alt)
        if alts:
            chosen = max(alts, key=lambda alt: sum(x[0] for x in groups[alt].values()) / len(groups[alt]))
            residue.atoms.update((atom, value[1]) for atom, value in groups[chosen].items())
        residue.atoms.update((atom, value[1]) for atom, value in groups.get("", {}).items())
    return tuple(residues)


def follows(left, right):
    if left.segment != right.segment or left.chain != right.chain:
        return False
    if left.number + 1 == right.number:
        return not right.insertion
    suffix = left.insertion or "@"
    return (left.number == right.number and right.insertion in ascii_uppercase
            and len(right.insertion) == 1 and ord(right.insertion) == ord(suffix) + 1)


class FragmentCollection:
    """Search for exact canonical sequences among contiguous observations."""

    def __init__(self, residues):
        self.residues = tuple(residues)
        spans = []
        start = 0
        for i, residue in enumerate(self.residues):
            canonical = residue.name in BASES
            if not canonical or (i > start and not follows(self.residues[i - 1], residue)):
                if i > start:
                    spans.append((start, "".join(r.name for r in self.residues[start:i])))
                start = i + (not canonical)
        if start < len(self.residues):
            spans.append((start, "".join(r.name for r in self.residues[start:])))
        self._spans = tuple(spans)

    def find(self, sequence):
        if not sequence or set(sequence) - BASES:
            raise ValueError("Sequence must contain only A, C, G and U")
        count = len(sequence)
        for start, bases in self._spans:
            match = bases.find(sequence)
            while match != -1:
                offset = start + match
                yield self.residues[offset:offset + count]
                match = bases.find(sequence, match + 1)


def round_distance(value):
    return round(float(value), 6) + 0.0


def observations(fragment):
    """Report measured joins and local orientation of observed sugar atoms."""
    joins = []
    for left, right in zip(fragment, fragment[1:]):
        if "O3'" in left.atoms and "P" in right.atoms:
            delta = math.dist(left.atoms["O3'"], right.atoms["P"])
            joins.append({"angstrom": round_distance(delta), "status": "observed"})
        else:
            joins.append({"angstrom": None, "status": "anchor_missing"})
    orientation = []
    for residue in fragment:
        coords = [residue.atoms.get(atom) for atom in (*FIT_ATOMS, "O4'")]
        volume = None
        if all(point is not None for point in coords):
            origin, *others = np.asarray(coords, dtype=float)
            volume = round_distance(np.linalg.det(np.asarray(others) - origin) / 6)
        orientation.append(volume)
    return {"sequence": "".join(r.name for r in fragment),
            "residues": [r.position for r in fragment],
            "joins": joins, "signed_sugar_volume_angstrom3": orientation}


def compare_fragments(reference, moving):
    """Fit matching observed anchors using the A4 row-vector SVD convention."""
    if len(reference) != len(moving) or not reference:
        raise ValueError("Fragments must have the same positive length")
    fixed, mobile, missing = [], [], []
    for i, (left, right) in enumerate(zip(reference, moving), start=1):
        for atom in FIT_ATOMS:
            if atom in left.atoms and atom in right.atoms:
                fixed.append(left.atoms[atom])
                mobile.append(right.atoms[atom])
            else:
                missing.append([i, atom])
    result = {"matched_atoms": len(fixed), "missing_atoms": missing, "rmsd_angstrom": None}
    if len(fixed) < 3:
        return dict(result, status="insufficient_anchors")
    fixed, mobile = np.asarray(fixed), np.asarray(mobile)
    target = fixed - fixed.mean(axis=0)
    shifted = mobile - mobile.mean(axis=0)
    left, singular, right = np.linalg.svd(shifted.T @ target)
    if singular[1] <= 1e-12 * singular[0]:
        return dict(result, status="degenerate_anchors")
    if np.linalg.det(left @ right) < 0:
        left[:, -1] *= -1
    rotation = left @ right
    residual = shifted @ rotation - target
    return dict(result, status="observed", rotation_determinant=round_distance(np.linalg.det(rotation)),
                rmsd_angstrom=round_distance(np.sqrt(np.mean(np.sum(residual**2, axis=1)))))


def selected(collection, sequence, position):
    matches = [fragment for fragment in collection.find(sequence) if fragment[0].position == position]
    if len(matches) == 1:
        return matches[0]
    reason = "Ambiguous" if matches else "Missing"
    raise ValueError(f"{reason} contiguous fragment at {position}")


def replay(reference, moving, sequence, first, second):
    left = selected(reference, sequence, first)
    right = selected(moving, sequence, second)
    return {"reference": observations(left), "moving": observations(right),
            "alignment": compare_fragments(left, right)}


def trace_assembly(collection, parts):
    """Replay an ordered, overlapping assembly already observed in one deposition."""
    if len(parts) < 2:
        raise ValueError("Trace requires at least two deposited fragments")
    fragments = [selected(collection, sequence, start) for start, sequence in parts]
    combined = list(fragments[0])
    joins = []
    for index, fragment in enumerate(fragments[1:], start=2):
        overlap = next((i for i, residue in enumerate(combined) if residue is fragment[0]), None)
        if overlap is None or overlap == 0:
            raise ValueError(f"Fragment {index} must start inside the observed trace")
        tail = combined[overlap:]
        if len(tail) >= len(fragment) or any(a is not b for a, b in zip(tail, fragment)):
            raise ValueError(f"Fragment {index} must extend the trace with an identical overlap")
        joins.append({"part": index, "overlap": [r.position for r in tail],
                      "alignment": compare_fragments(tail, fragment[:len(tail)]),
                      "junction": observations(fragment[len(tail) - 1:len(tail) + 1])["joins"][0]})
        combined.extend(fragment[len(tail):])
    return {"trace": observations(combined), "overlap_checks": joins}


def contact_distances(collection, first, second, atoms):
    """Measure explicitly named heavy-atom contacts between deposited residues."""
    residues = []
    for endpoint in (first, second):
        matches = [r for r in collection.residues if r.position == endpoint and r.name in BASES]
        if len(matches) != 1:
            raise ValueError(f"Expected one canonical residue at {endpoint}, found {len(matches)}")
        residues.append(matches[0])
    distances = []
    for names in atoms:
        if len(names) != 2 or set(names) - CONTACT_ATOMS:
            raise ValueError("Contacts require two supported nucleobase atom labels")
        points = [residue.atoms.get(atom) for residue, atom in zip(residues, names)]
        distance = None if None in points else round_distance(math.dist(*points))
        distances.append({"atoms": names, "angstrom": distance,
                          "status": "anchor_missing" if distance is None else "observed"})
    return {"residues": [r.position for r in residues], "distances": distances}


def position(values):
    chain, number, insertion = values
    return ("" if chain == "-" else chain, int(number), "" if insertion == "-" else insertion)


def load(filename, ordinal):
    with Path(filename).open(encoding="ascii") as lines:
        return FragmentCollection(read_pdb(lines, ordinal))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=int, default=1, help="input model ordinal, starting at 1")
    commands = parser.add_subparsers(dest="command", required=True)
    lookup = commands.add_parser("find", help="exact canonical sequence matches with measured geometry")
    lookup.add_argument("pdb")
    lookup.add_argument("sequence")
    overlay = commands.add_parser("replay", help="compare two observed fragments")
    overlay.add_argument("reference")
    overlay.add_argument("moving")
    overlay.add_argument("sequence")
    overlay.add_argument("--first", nargs=3, metavar=("CHAIN", "NUMBER", "INSERTION"), required=True)
    overlay.add_argument("--second", nargs=3, metavar=("CHAIN", "NUMBER", "INSERTION"), required=True)
    trace = commands.add_parser("trace", help="replay an ordered overlap of already deposited fragments")
    trace.add_argument("pdb")
    trace.add_argument("--part", nargs=4, metavar=("CHAIN", "NUMBER", "INSERTION", "SEQUENCE"),
                       action="append", required=True)
    contacts = commands.add_parser("contacts", help="measure known contacts without inferring bond chemistry")
    contacts.add_argument("pdb")
    contacts.add_argument("--first", nargs=3, metavar=("CHAIN", "NUMBER", "INSERTION"), required=True)
    contacts.add_argument("--second", nargs=3, metavar=("CHAIN", "NUMBER", "INSERTION"), required=True)
    contacts.add_argument("--atom", nargs=2, action="append", required=True)
    args = parser.parse_args()
    if args.model < 1:
        parser.error("--model must be positive")
    try:
        if args.command == "find":
            result = [observations(fragment) for fragment in load(args.pdb, args.model).find(args.sequence)]
        elif args.command == "contacts":
            result = contact_distances(load(args.pdb, args.model), position(args.first),
                                       position(args.second), args.atom)
        elif args.command == "trace":
            result = trace_assembly(load(args.pdb, args.model),
                                    [(position(part[:3]), part[3]) for part in args.part])
        else:
            result = replay(load(args.reference, args.model), load(args.moving, args.model),
                            args.sequence, position(args.first), position(args.second))
    except (OSError, ValueError) as error:
        parser.exit(2, f"rna3d-manip: {error}\n")
    print(json.dumps(result, ensure_ascii=True, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
