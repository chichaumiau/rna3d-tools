"""Repeat frozen query batches and emit a deterministic result receipt."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from idi import compare_observed, lookup_references, read_bases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("compare", "lookup"))
    parser.add_argument("source", type=Path)
    parser.add_argument("requests", type=Path)
    parser.add_argument("--repeat", type=int, default=500)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    requests = json.loads(args.requests.read_text()) * args.repeat
    with args.source.open() as stream:
        if args.mode == "compare":
            result = compare_observed(read_bases(stream), requests)
        else:
            result = lookup_references(stream, requests)
    digest = sha256(json.dumps(result, allow_nan=False).encode("ascii")).hexdigest()
    print(json.dumps({"queries": len(result), "result_sha256": digest}))


if __name__ == "__main__":
    main()
