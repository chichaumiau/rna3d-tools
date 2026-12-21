"""Run the complete profile and print a result digest at 1e-8 angstrom."""

import argparse
import hashlib
import io
import json
from pathlib import Path

from rna3d_dp.cli import write_profile
from rna3d_dp.coordinates import coordinate_pairs


def rounded(value):
    if isinstance(value, float):
        return round(value, 8) + 0.0
    if isinstance(value, list):
        return [rounded(v) for v in value]
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    pairs, identities = coordinate_pairs(args.model, args.reference)
    digests = hashlib.sha256()
    for _ in range(args.repeat):
        for full in (True, False):
            destination = io.StringIO()
            write_profile(destination, pairs, {"residues": identities}, full=full)
            digests.update(json.dumps(rounded(json.loads(destination.getvalue())),
                                      sort_keys=True).encode("utf-8"))
    print(len(pairs), digests.hexdigest())


if __name__ == "__main__":
    main()
