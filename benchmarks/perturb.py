"""Create a small rigid offset at one residue for a score regression."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("original", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
if args.original.resolve() == args.output.resolve():
    parser.error("Choose a different output file")
with args.original.open(encoding="ascii") as source, args.output.open("x", encoding="ascii") as out:
    for line in source:
        if line.startswith(("ATOM  ", "HETATM")) and line[21:27] == "A  35 ":
            line = line[:30] + f"{float(line[30:38]) + 0.379:8.3f}" + line[38:]
        out.write(line)
