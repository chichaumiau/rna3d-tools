"""Freeze canonical deposited residues as a legacy NUCLIN input deck."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("pdb", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("chain")
parser.add_argument("first", type=int)
parser.add_argument("last", type=int)
args = parser.parse_args()
if len(args.chain) != 1 or not 0 < args.first <= args.last:
    parser.error("Choose one PDB chain and a positive residue interval")
residues = {}
for line in args.pdb.read_text(encoding="ascii").splitlines():
    if line.startswith("ENDMDL"):
        break
    if not line.startswith("ATOM  ") or line[21] != args.chain or line[16] not in (" ", "A"):
        continue
    number = int(line[22:26])
    if not args.first <= number <= args.last:
        continue
    base = line[17:20].strip()
    if base not in "ACGU" or len(base) != 1 or line[26] != " ":
        raise ValueError(f"Unsupported deposited residue {args.chain}:{number}")
    atom = line[12:16].strip().replace("*", "'")
    atom = {"OP1": "O1P", "OP2": "O2P", "OP3": "O3P"}.get(atom, atom)
    element = line[76:78].strip()
    if element not in {"C", "N", "O", "P"}:
        continue
    coords = [float(line[i:i + width]) for i, width in ((30, 8), (38, 8), (46, 8), (60, 6), (54, 6))]
    rows = residues.setdefault((number, base), {})
    if atom in rows:
        raise ValueError(f"Duplicate atom {atom} for residue {number}")
    rows[atom] = (element, coords)
if [number for number, _ in residues] != list(range(args.first, args.last + 1)):
    raise ValueError("Fixture interval must contain every deposited residue")
if len(residues) >= 999:
    raise ValueError("Fixture exceeds the legacy residue limits")

output = args.output
output.mkdir(parents=True, exist_ok=False)
sequence = "".join(base for _, base in residues)
sequence_lines = "-\n".join(sequence[i:i + 70] for i in range(0, len(sequence), 70))
# MODEL defaults as produced by Assemble2 Rnart, with no secondary interaction restraints.
settings = f"Deposited PDB {args.pdb.stem.upper()} {args.chain} {args.first}-{args.last}\n\n{sequence_lines}\n\n    3\n\nMODEL\n    0    0    0    0    0\n"
(output / "NUCLIN.DAT").write_text(settings, encoding="ascii")
(output / "HBND.DAT").touch()
with (output / "ATOMS.DAT").open("w", encoding="ascii") as stream:
    index = 0
    for residue_index, ((_, base), atoms) in enumerate(residues.items(), start=1):
        for name, (element, coords) in atoms.items():
            index += 1
            code = "CNOP".index(element) + 1
            stream.write(f"{index:5d}  {base}{residue_index:3d}{name:5s} {code:1d}"
                         + "".join(f"{value:10.4f}" for value in coords) + "\n")
