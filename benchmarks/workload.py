"""Build and export complete fixed-camera scenes for a public PDB structure."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rna3d_drawna as tool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("--repeats", type=int, default=6)
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    data = args.pdb.read_bytes()
    digest = sha256(data).hexdigest()
    raw = json.loads(Path(__file__).with_name("1s72-camera.json").read_text())
    expected = None
    timings = dict(parse=0, render=0, export=0, serialize=0)
    for _ in range(args.repeats):
        start = time.perf_counter_ns()
        config = tool.settings(raw)
        anchors = tool.read_anchors(data.decode("ascii"), config)
        parsed = time.perf_counter_ns()
        scene = tool.geometry(anchors, config, digest)
        rendered = time.perf_counter_ns()
        output = tool.svg(scene).encode("utf-8")
        exported = time.perf_counter_ns()
        scene_bytes = json.dumps(scene, separators=(",", ":"), allow_nan=False).encode("utf-8")
        serialized = time.perf_counter_ns()
        result = {
            "input_sha256": digest,
            "scene_sha256": sha256(scene_bytes).hexdigest(),
            "svg_sha256": sha256(output).hexdigest(),
            "anchors": len(scene["points"]),
            "edges": len(scene["edges"]),
            "breaks": len(scene["breaks"]),
            "svg_bytes": len(output),
        }
        if expected is not None and result != expected:
            raise ValueError("Repeated render produced different output")
        expected = result
        timings["parse"] += parsed - start
        timings["render"] += rendered - parsed
        timings["export"] += exported - rendered
        timings["serialize"] += serialized - exported
    if args.measure:
        print(json.dumps(timings), file=sys.stderr)
    print(json.dumps(expected, sort_keys=True))


if __name__ == "__main__":
    main()
