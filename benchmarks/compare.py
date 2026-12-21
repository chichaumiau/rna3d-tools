"""Compare two working trees with alternating full workload executions."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import statistics
import subprocess
import sys
import time


def sample(tree, inputs, repeat):
    env = dict(os.environ, PYTHONPATH=str(tree / "src"), LC_ALL="C",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    flags = ["-l"] if sys.platform == "darwin" else ["-f", "%M"]
    before = time.perf_counter_ns()
    result = subprocess.run(
        ["/usr/bin/time", *flags, sys.executable, "-B", str(tree / "benchmarks/workload.py"),
         *inputs, "--repeat", str(repeat)],
        env=env, cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=True, timeout=120,
    )
    elapsed = time.perf_counter_ns() - before
    match = re.search(rb"(?m)^\s*(\d+)\s+maximum resident set size\s*$", result.stderr)
    if sys.platform != "darwin":
        match = re.fullmatch(rb"\s*(\d+)\s*", result.stderr)
    if not match:
        raise RuntimeError("Could not read peak RSS from time output")
    return result.stdout.strip(), elapsed, int(match[1]) * (1 if sys.platform == "darwin" else 1024)


def run(before, after, inputs, rounds, repeat):
    timings = [[], []]
    rss = [[], []]
    expected = None
    for index in range(rounds + 2):
        for side in ([0, 1] if index % 2 == 0 else [1, 0]):
            output, elapsed, memory = sample((before, after)[side], inputs, repeat)
            if expected is None:
                expected = output
            if output != expected:
                raise RuntimeError("The staged report changed")
            if index >= 2:
                timings[side].append(elapsed)
                rss[side].append(memory)
    rng = random.Random(2314)
    ratios = []
    for _ in range(5000):
        draw = rng.choices(range(rounds), k=rounds)
        a, b = (statistics.median(side[i] for i in draw) for side in timings)
        ratios.append(a / b)
    ratios.sort()
    medians = [statistics.median(side) / 1e9 for side in timings]
    return {"platform": platform.platform(), "rounds": rounds, "repeat": repeat,
            "stdout": expected.decode("ascii"), "median_s": medians,
            "ratio": medians[0] / medians[1], "interval_95": [ratios[124], ratios[4874]],
            "median_rss_bytes": [statistics.median(side) for side in rss],
            "timing_samples_ns": timings, "rss_samples_bytes": rss}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "reference", "model"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--rounds", type=int, default=13)
    parser.add_argument("--repeat", type=int, default=5)
    args = parser.parse_args()
    if args.rounds < 3 or args.repeat < 1:
        parser.error("Use at least three rounds and a positive repeat count")
    result = run(args.before.resolve(), args.after.resolve(),
                 [args.reference.resolve(), args.model.resolve()], args.rounds, args.repeat)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
