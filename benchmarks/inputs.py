"""Build a comparison grid from RNAView's observed canonical RNA pairs."""

import argparse
from itertools import combinations_with_replacement
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from idi import read_bases, residue_base


ROW = re.compile(r"^\s*\d+_\d+,\s*(\w):\s*(\d+) [ACGU]-[ACGU]\s+(\d+) (\w):.*\b(?:cis|tran)\b")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("annotation", type=Path)
    args = parser.parse_args()
    with args.pdb.open() as stream:
        residues = read_bases(stream)
    pairs = []
    for line in args.annotation.read_text().splitlines():
        match = ROW.search(line)
        if not match:
            continue
        first_chain, first_number, second_number, second_chain = match.groups()
        pair = [f"{first_chain}:{first_number}", f"{second_chain}:{second_number}"]
        try:
            for address in pair:
                residue_base(residues, address)
        except ValueError:
            continue
        pairs.append(pair)
    if not pairs:
        parser.error("No observed pairs with complete base frames")
    print(json.dumps([first + second for first, second in combinations_with_replacement(pairs, 2)]))


if __name__ == "__main__":
    main()
