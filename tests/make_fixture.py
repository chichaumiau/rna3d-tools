"""Build a frozen, coordinate-only least squares deck from public PDB data."""

import argparse
from itertools import combinations
from math import dist
from pathlib import Path


def hd_line(index, base, residue, atom, point):
    code = {"C": 1, "N": 2, "O": 3, "P": 4}[atom[0]]
    return f"{index:5d}  {base}{residue:3d}{atom:<5s} {code}" + "".join(
        f"{value:10.4f}" for value in (*point, 1, 1)
    )


def write_deck(folder, title, atoms, restraints):
    folder.mkdir()
    dat = [
        title, "50 0 0 0 0 0 0 0 1 0 0",
        f"{len(atoms)} {len(restraints)} 0 0 0 0 0 0 0 0 0 0 0",
        "0", "1 1 1 90 90 90", "0 0 0 1 2", "0",
        "3 0 0 1 .1 .1 .1 .1 .1",
        "1 1 1 1 1 1 1 1 1 1", "1 1 1 1 1 1 1 1 1 1",
        "1 1 1 1 1 1 1 1 1 1", "1 1 1 1 1 1", "0 2 0 2", "0 .35", "0",
    ]
    (folder / "LSQ.DAT").write_text("\n".join(dat) + "\n", encoding="ascii")
    inp = [hd_line(index, *atom) for index, atom in enumerate(atoms, 1)]
    inp += [f"{index} {a} {b} {target:.8f} {kind}" for index, (a, b, target, kind) in enumerate(restraints, 1)]
    (folder / "LSQ.INP").write_text("\n".join(inp) + "\n", encoding="ascii")


def from_pdb(pdb, folder):
    atoms = []
    seen = set()
    for line in pdb.read_text(encoding="ascii").splitlines():
        if not line.startswith("ATOM  ") or line[16] not in " A":
            continue
        base = line[17:20].strip()
        name = line[12:16].strip().replace("*", "'")
        if base not in {"A", "C", "G", "U"} or not name or name[0] not in "CNOP":
            continue
        residue = int(line[22:26])
        key = (line[21], residue, line[26], name)
        if key in seen:
            continue
        seen.add(key)
        point = tuple(float(line[start:start + 8]) for start in (30, 38, 46))
        atoms.append((base, residue, name, point))

    restraints = []
    for (i, a), (j, b) in combinations(enumerate(atoms, 1), 2):
        if abs(a[1] - b[1]) <= 1:
            target = dist(a[3], b[3])
            if 0.8 < target <= 3.3:
                restraints.append((i, j, target, 1 if target <= 1.85 else 2))
    perturbed = []
    for i, (base, residue, name, point) in enumerate(atoms):
        point = tuple(value + ((i * (axis + 3) + axis) % 11 - 5) * 0.0125 for axis, value in enumerate(point))
        perturbed.append((base, residue, name, point))
    write_deck(folder, pdb.stem.upper() + " coordinate-derived distance fixture", perturbed, restraints)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    from_pdb(args.pdb, args.output_directory)


if __name__ == "__main__":
    main()
