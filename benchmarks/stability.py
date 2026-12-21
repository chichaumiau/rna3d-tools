"""Replay an annotated drawing and verify that only layout changes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from rna3d_rnasearch import layout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    original = args.input.read_bytes()
    source = json.loads(original)
    expectation = None
    for _ in range(100):
        result = layout(source)
        assert result["edges"] == source["edges"] and result["canvas"] == source["canvas"]
        output = json.dumps(result, separators=(",", ":"))
        if expectation is None:
            expectation = output
        assert output == expectation
    assert original == args.input.read_bytes() and source == json.loads(original)
    print(json.dumps({"replays": 100, "input_sha256": sha256(original).hexdigest(),
                      "drawing_sha256": sha256(expectation.encode()).hexdigest()}))


if __name__ == "__main__":
    main()
