"""Repeat observed-fragment lookups and preserve the full answer digest."""

import argparse
from hashlib import sha256
import json

from rna3d_manip import load


def workload(filename):
    collection = load(filename, 1)
    queries = ("GCG", "GGA", "CUC", "AAU", "UUC", "CCC", "CGAG", "CGUAG", "CCCCCCC") * 20
    digest = sha256()
    count = 0
    for sequence in queries:
        hits = [[residue.position for residue in fragment] for fragment in collection.find(sequence)]
        digest.update(json.dumps(hits, separators=(",", ":")).encode("ascii"))
        count += len(hits)
    return {"queries": len(queries), "matches": count, "sha256": digest.hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb")
    print(json.dumps(workload(parser.parse_args().pdb), sort_keys=True))
