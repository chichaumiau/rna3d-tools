"""Replay format conversion on a generated, non-biological project."""

import argparse
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare_exports import prepare


def generate(root, pairs, pattern):
    secondary, coordinates = root / "synthetic.bpseq", root / "synthetic.pdb"
    count = pairs * 2
    with secondary.open("w", encoding="ascii") as bpseq, coordinates.open("w", encoding="ascii") as pdb:
        for position in range(1, count + 1):
            if pattern == "local":
                first = position % 2 == 1
                partner = position + 1 if first else position - 1
            else:
                first = position <= pairs
                partner = position + pairs if first else position - pairs
            base = "A" if first else "U"
            bpseq.write(f"{position} {base} {partner}\n")
            pdb.write(f"ATOM  {position:5d} {'P':^4s} {base:>3s} A{position:4d}    "
                      f"{1.25:8.3f}{2.50:8.3f}{3.75:8.3f}  1.00 10.00\n")
    return secondary, coordinates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=2400)
    parser.add_argument("--pattern", choices=("local", "crossing"), default="local")
    args = parser.parse_args()
    if not 1 <= args.pairs <= 4999:
        parser.error("pair count must fit the synthetic PDB numbering")
    with TemporaryDirectory() as temp:
        root = Path(temp)
        source, coordinates = generate(root, args.pairs, args.pattern)
        output = root / "project"
        prepare(source, "bpseq", coordinates, "A", None, output)
        for path in sorted(output.rglob("*")):
            if path.is_file():
                print(path.relative_to(output), sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
