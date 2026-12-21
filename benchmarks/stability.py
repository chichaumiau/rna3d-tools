"""Check repeatability, thread isolation and retained memory with a public structure."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import tracemalloc

import rna3d_drawna as tool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("camera", type=Path)
    args = parser.parse_args()
    data = args.pdb.read_bytes()
    config = json.loads(args.camera.read_text())

    def render(_):
        scene = tool.scene_for(data, config)
        raw = json.dumps(scene, separators=(",", ":"), allow_nan=False).encode("utf-8")
        svg = tool.svg(scene).encode("utf-8")
        return [sha256(raw).hexdigest(), sha256(svg).hexdigest()]

    tracemalloc.start()
    expected = render(0)
    snapshots = []
    for batch in range(5):
        for run in range(20):
            if render(run) != expected:
                raise ValueError(f"Different output for batch {batch}, render {run}")
        snapshots.append(tracemalloc.get_traced_memory()[0])
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(render, range(20)):
            if result != expected:
                raise ValueError("Concurrent render produced different output")
    if snapshots[-1] - snapshots[0] > 64 * 1024:
        raise ValueError("Unexpected retained Python allocation after repeated renders")
    print(json.dumps(dict(sequential=100, concurrent=20, output_sha256=expected,
                          retained_bytes_each_20=snapshots, traced_peak_bytes=peak), indent=2))


if __name__ == "__main__":
    main()
