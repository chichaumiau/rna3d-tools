"""Isodiscrepancy from measured geometry of two observed RNA base pairs."""

import argparse
from csv import DictReader
from dataclasses import dataclass
import json
from math import atan2, hypot, isfinite, pi, remainder, sqrt
from pathlib import Path


def isodiscrepancy(distance_difference, shifts, angles=None, *, flipped=False):
    """Evaluate the two IDI equations in Stombaugh et al. (2009).

    Distances are in angstroms and angles are in radians. The two shifts
    come from superposing the first and second bases, respectively.
    For the flipped case the paper specifies a fixed angular penalty.
    """
    if not isfinite(distance_difference):
        raise ValueError("C1' distance difference must be finite")
    first_shift, second_shift = shifts
    if any(not isfinite(shift) or shift < 0 for shift in (first_shift, second_shift)):
        raise ValueError("Projected shifts must be finite and nonnegative")
    translation = hypot(first_shift, second_shift) / sqrt(2)

    if flipped:
        if angles is not None:
            raise ValueError("Flipped comparisons use a fixed angular penalty")
        rotation = 3 * pi
    else:
        if angles is None:
            raise ValueError("Both superposition angles are required")
        first_angle, second_angle = angles
        if any(not isfinite(angle) or abs(angle) > pi for angle in (first_angle, second_angle)):
            raise ValueError("Angles must be principal rotations in radians")
        rotation = sqrt(2) * hypot(first_angle, second_angle)

    return hypot(distance_difference, translation, rotation)


def subtract(a, b):
    return tuple(left - right for left, right in zip(a, b, strict=True))


def dot(a, b):
    return sum(left * right for left, right in zip(a, b, strict=True))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y * w - z * v, z * u - x * w, x * v - y * u)


def unit(vector):
    length = hypot(*vector)
    if length < 1e-10 or not isfinite(length):
        raise ValueError("Degenerate base frame")
    return tuple(component / length for component in vector)


@dataclass(frozen=True)
class Base:
    """Observed C1', N1/N9, and an in-plane point toward the WC edge."""

    sugar: tuple[float, float, float]
    nitrogen: tuple[float, float, float]
    wc_landmark: tuple[float, float, float]

    def frame(self):
        for point in (self.sugar, self.nitrogen, self.wc_landmark):
            if len(point) != 3 or not all(map(isfinite, point)):
                raise ValueError("Each observed position must have three finite coordinates")
        x_axis = unit(subtract(self.sugar, self.nitrogen))
        normal = unit(cross(x_axis, subtract(self.wc_landmark, self.nitrogen)))
        return x_axis, cross(normal, x_axis), normal


def directed_geometry(anchor, other, anchor_frame, other_frame):
    x_axis, y_axis, normal = anchor_frame
    position = subtract(other.sugar, anchor.nitrogen)
    bond = subtract(other.nitrogen, other.sugar)
    u, v = dot(bond, x_axis), dot(bond, y_axis)
    alignment = dot(normal, other_frame[2])
    if hypot(u, v) < 1e-10 or abs(alignment) < 1e-10:
        raise ValueError("Base orientation cannot be resolved in the projected plane")
    return (dot(position, x_axis), dot(position, y_axis)), atan2(v, u), alignment < 0


def pair_geometry(first, second):
    """Measure both superposition directions once for an observed base pair."""
    first_frame = first.frame()
    second_frame = second.frame()
    return (
        hypot(*subtract(first.sugar, second.sugar)),
        directed_geometry(first, second, first_frame, second_frame),
        directed_geometry(second, first, second_frame, first_frame),
    )


def compare_pairs(left, right):
    """Compare pair geometries in input order, using the 2009 paper equations."""
    left_distance, *left_directions = left
    right_distance, *right_directions = right
    shifts, angles, flips = [], [], []
    for a, b in zip(left_directions, right_directions, strict=True):
        shifts.append(hypot(*subtract(a[0], b[0])))
        angles.append(remainder(a[1] - b[1], 2 * pi))
        flips.append(a[2] != b[2])
    flipped = any(flips)
    return isodiscrepancy(left_distance - right_distance, shifts,
                          None if flipped else angles, flipped=flipped)


class ReferenceMatrix:
    """Read a published matrix without inferring absent observations."""

    def __init__(self, stream):
        reader = DictReader(stream, delimiter="\t")
        expected = {"family", "first_exemplar", "second_exemplar", "idi_angstrom"}
        if not reader.fieldnames or len(reader.fieldnames) != len(expected) or set(reader.fieldnames) != expected:
            raise ValueError("Unexpected IDI matrix columns")
        values = {}
        for row in reader:
            family = row["family"]
            first, second = row["first_exemplar"], row["second_exemplar"]
            if not family or not first or not second or not row["idi_angstrom"] or None in row:
                raise ValueError(f"Incomplete IDI matrix row {reader.line_num}")
            score = float(row["idi_angstrom"])
            if not isfinite(score) or score < 0:
                raise ValueError(f"Invalid IDI matrix score at row {reader.line_num}")
            key = (family, *sorted((first, second)))
            if key in values and values[key] != score:
                raise ValueError(f"Conflicting IDI scores at row {reader.line_num}")
            values[key] = score
        self._values = values

    def lookup(self, family, first_exemplar, second_exemplar):
        return self._values.get((family, *sorted((first_exemplar, second_exemplar))))


def read_bases(pdb_lines):
    residues = {}
    model_active = False
    for line in pdb_lines:
        record = line[:6].strip()
        if record == "MODEL":
            if model_active or residues:
                raise ValueError("Ambiguous PDB model boundary")
            model_active = True
        elif record == "ENDMDL":
            break
        elif record == "ATOM":
            component = line[17:20].strip()
            atom = line[12:16].strip().replace("*", "'")
            if component not in {"A", "C", "G", "U"} or atom not in {"C1'", "N1", "N3", "N9"}:
                continue
            if len(line.rstrip("\r\n")) < 54:
                raise ValueError("Truncated base atom coordinate record")
            key = (line[21], line[22:27].strip())
            alternate = line[16]
            coordinates = tuple(float(line[start:start + 8]) for start in (30, 38, 46))
            atoms = residues.setdefault(key, {})
            atom_key = (component, atom, alternate)
            if atom_key in atoms and atoms[atom_key] != coordinates:
                raise ValueError(f"Multiple positions for {key} {atom} altloc {alternate!r}")
            atoms[atom_key] = coordinates
    return residues


def residue_base(residues, address):
    chain, sep, number = address.partition(":")
    if not sep or len(chain) > 1 or not number:
        raise ValueError(f"Expected CHAIN:RESIDUE with insertion code if present: {address}")
    atoms = residues.get((chain or " ", number))
    if not atoms:
        raise ValueError(f"Canonical RNA residue unavailable: {address}")
    components = {key[0] for key in atoms}
    if len(components) != 1:
        raise ValueError(f"Ambiguous residue component: {address}")
    component = next(iter(components))
    purine = component in {"A", "G"}
    names = ("C1'", "N9", "N1") if purine else ("C1'", "N1", "N3")
    for alternate in (" ", "A"):
        points = [atoms.get((component, name, " "), atoms.get((component, name, alternate)))
                  for name in names]
        if all(point is not None for point in points):
            return Base(*points)
    raise ValueError(f"Incomplete base frame for {address}: {', '.join(names)}")


def compare_observed(residues, requests):
    geometries = {}

    def geometry(first, second):
        key = (first, second)
        if key not in geometries:
            geometries[key] = pair_geometry(residue_base(residues, first), residue_base(residues, second))
        return geometries[key]

    results = []
    for left_first, left_second, right_first, right_second in requests:
        left = geometry(left_first, left_second)
        right = geometry(right_first, right_second)
        results.append(compare_pairs(left, right))
    return results


def lookup_references(stream, requests):
    matrix = ReferenceMatrix(stream)
    return [matrix.lookup(*request) for request in requests]


def table3_class(score):
    if score is None:
        return None
    if score <= 2.0:
        return "isosteric"
    if score <= 3.3:
        return "near-isosteric"
    if score <= 5.0:
        return "non-isosteric"
    return "very-different"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    compare = sub.add_parser("compare", help="Compare ordered pairs of observed bases in a PDB file")
    compare.add_argument("pdb", type=Path)
    lookup = sub.add_parser("lookup", help="Look up published scores without imputing missing values")
    lookup.add_argument("matrix", type=Path)
    lookup.add_argument("--table3-classes", action="store_true", help="Include 2009 Table 3 score categories")
    for command in (compare, lookup):
        command.add_argument("requests", type=Path, help="A JSON array with one list per query")
    args = parser.parse_args(argv)
    try:
        requests = json.loads(args.requests.read_text())
        width = 4 if args.command == "compare" else 3
        if not isinstance(requests, list) or any(
            not isinstance(row, list) or len(row) != width or not all(isinstance(x, str) for x in row)
            for row in requests
        ):
            raise ValueError(f"Expected an array of {width}-element string arrays")
        if args.command == "compare":
            with args.pdb.open() as stream:
                values = compare_observed(read_bases(stream), requests)
        else:
            with args.matrix.open(newline="") as stream:
                values = lookup_references(stream, requests)
    except (OSError, ValueError) as error:
        parser.exit(1, f"rna3d-idi: {error}\n")
    result = {"units": "angstrom", "values": values}
    if args.command == "lookup" and args.table3_classes:
        result["classes"] = [table3_class(value) for value in values]
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
