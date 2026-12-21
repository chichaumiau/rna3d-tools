"""Alternate aligned runs of two copies of the exact workload."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import random
import re
import statistics
import subprocess
import sys
import time


def measure(root):
    command = [sys.executable, "-B", "benchmarks/workload.py"]
    if sys.platform == "darwin":
        command = ["/usr/bin/time", "-l", *command]
        pattern = rb"(\d+)\s+maximum resident set size"
        unit = 1
    else:
        command = ["/usr/bin/time", "-f", "%M", *command]
        pattern = rb"^\s*(\d+)\s*$"
        unit = 1024
    begin = time.perf_counter_ns()
    run = subprocess.run(command, cwd=root, capture_output=True, check=True, timeout=90)
    elapsed = time.perf_counter_ns() - begin
    rss = int(re.search(pattern, run.stderr).group(1)) * unit
    return elapsed, rss, run.stdout.decode().strip()


def bootstrap(pairs):
    """Approximate 95% paired bootstrap interval of the ratio of medians."""
    rand = random.Random(1093)
    ratios = []
    for _ in range(10000):
        old, new = zip(*rand.choices(pairs, k=len(pairs)))
        ratios.append(statistics.median(old) / statistics.median(new))
    ratios.sort()
    return [ratios[249], ratios[9749]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--runs", type=int, default=13)
    args = parser.parse_args()
    old, new = args.baseline.resolve(), args.candidate.resolve()
    if args.runs < 3:
        parser.error("--runs must be at least 3")
    if (old / "benchmarks/workload.py").read_bytes() != (new / "benchmarks/workload.py").read_bytes():
        parser.error("Use identical workload scripts")
    for _ in range(2):
        expected = measure(old)[2]
        if expected != measure(new)[2]:
            raise ValueError("Warmup outputs differ")
    samples = [[], []]
    roots = [old, new]
    for iteration in range(args.runs):
        for index in ((0, 1) if iteration % 2 == 0 else (1, 0)):
            elapsed, rss, result = measure(roots[index])
            if result != expected:
                raise ValueError("A timed run changed output")
            samples[index].append((elapsed, rss))
    clocks = [[ns for ns, _ in side] for side in samples]
    medians = [statistics.median(side) for side in clocks]
    print(json.dumps({
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "modules_sha256": [hashlib.sha256((path / "rna3d_rnasearch.py").read_bytes()).hexdigest()
                           for path in roots],
        "workload_output": expected,
        "runs": args.runs,
        "warmup_runs_per_variant": 2,
        "median_ns": medians,
        "median_peak_rss_bytes": [statistics.median(rss for _, rss in side) for side in samples],
        "max_peak_rss_bytes": [max(rss for _, rss in side) for side in samples],
        "speedup": medians[0] / medians[1],
        "interval_95": bootstrap(list(zip(*clocks))),
        "samples_ns_rss_bytes": samples,
    }, indent=2))


if __name__ == "__main__":
    main()
