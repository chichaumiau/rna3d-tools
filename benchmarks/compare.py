"""Compare two checked-out renderers with a fixed end-to-end workload."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--runs", type=int, default=13)
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("Use at least three timed pairs")
    trees = [args.before.resolve(), args.after.resolve()]
    collected = [[], []]
    memory = [[], []]
    baseline = None
    for index in range(args.runs + 2):
        for side in ([0, 1] if index % 2 == 0 else [1, 0]):
            folder = trees[side]
            flags = ["-l"] if sys.platform == "darwin" else ["-f", "%M"]
            start = time.perf_counter_ns()
            result = subprocess.run(
                ["/usr/bin/time", *flags, sys.executable, "-B", "benchmarks/workload.py", "examples/small.json"],
                cwd=folder, env=dict(os.environ, PYTHONPATH=str(folder / "src"), LC_ALL="C"),
                capture_output=True, check=True, timeout=30,
            )
            elapsed = time.perf_counter_ns() - start
            baseline = baseline or result.stdout
            if result.stdout != baseline:
                raise RuntimeError("Vector output changed")
            if sys.platform == "darwin":
                match = re.search(rb"(?m)^\s*(\d+)\s+maximum resident set size\s*$", result.stderr)
                factor = 1
            else:
                match = re.fullmatch(rb"\s*(\d+)\s*", result.stderr)
                factor = 1024
            if not match:
                raise RuntimeError("Peak memory unavailable")
            if index >= 2:
                collected[side].append(elapsed)
                memory[side].append(factor * int(match[1]))
    base, trial = [statistics.median(side) / 1e9 for side in collected]
    print(json.dumps({
        "platform": platform.platform(), "runs": args.runs, "median_s": [base, trial],
        "ratio": base / trial, "median_rss_bytes": [statistics.median(side) for side in memory],
        "samples_ns": collected, "rss_bytes": memory, "digest": baseline.decode("ascii"),
    }, indent=2))


if __name__ == "__main__":
    main()
