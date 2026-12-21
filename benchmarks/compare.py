"""Compare phase timings and peak memory for alternating independent processes."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import random
import re
from statistics import median
import subprocess
import sys
import time


def measure(root, pdb):
    command = [sys.executable, "-B", "benchmarks/workload.py", str(pdb), "--measure"]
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
    return (dict(json.loads(run.stderr.splitlines()[0]), process=elapsed),
            int(re.search(pattern, run.stderr, re.MULTILINE).group(1)) * unit,
            json.loads(run.stdout))


def bootstrap(pairs):
    """Approximate 95% paired bootstrap interval for the ratio of medians."""
    randomizer = random.Random(1093)
    ratios = []
    for _ in range(10000):
        baseline, candidate = zip(*randomizer.choices(pairs, k=len(pairs)))
        ratios.append(median(baseline) / median(candidate))
    ratios.sort()
    return [ratios[249], ratios[9749]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("--runs", type=int, default=15)
    args = parser.parse_args()
    roots = [args.baseline.resolve(), args.candidate.resolve()]
    pdb = args.pdb.resolve()
    if args.runs < 3:
        parser.error("--runs must be at least 3")
    for path in ("benchmarks/workload.py", "benchmarks/1s72-camera.json"):
        if (roots[0] / path).read_bytes() != (roots[1] / path).read_bytes():
            parser.error("Use identical workload files on both paths")
    expected = measure(roots[0], pdb)[2]
    for index in (1, 1, 0):
        if measure(roots[index], pdb)[2] != expected:
            raise ValueError("Warmup outputs differ")
    samples = [[], []]
    for iteration in range(args.runs):
        for index in ((0, 1) if iteration % 2 == 0 else (1, 0)):
            phases, rss, result = measure(roots[index], pdb)
            if result != expected:
                raise ValueError("A timed run changed output")
            samples[index].append((phases, rss))
    statistics = {}
    for phase in samples[0][0][0]:
        clocks = [[times[phase] for times, _ in side] for side in samples]
        medians = [median(side) for side in clocks]
        statistics[phase] = dict(median_ns=medians, speedup=medians[0] / medians[1],
                                 interval_95=bootstrap(list(zip(*clocks))))
    print(json.dumps({
        "system": platform.platform(),
        "python": platform.python_version(),
        "modules_sha256": [sha256((path / "rna3d_drawna.py").read_bytes()).hexdigest() for path in roots],
        "workload_output": expected,
        "runs": args.runs,
        "warmup_runs_per_variant": 2,
        "phases": statistics,
        "median_peak_rss_bytes": [median(rss for _, rss in side) for side in samples],
        "max_peak_rss_bytes": [max(rss for _, rss in side) for side in samples],
        "samples_ns_rss_bytes": samples,
    }, indent=2))


if __name__ == "__main__":
    main()
