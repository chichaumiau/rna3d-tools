"""Measure fresh CLI or batch processes from two isolated source trees."""

import argparse
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time


def run(source, command):
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    started = time.perf_counter()
    result = subprocess.run(["/usr/bin/time", "-l", sys.executable, "-B", *command], cwd=source,
                            env=env, capture_output=True, text=True, check=True)
    elapsed = time.perf_counter() - started
    memory = re.search(r"(\d+)\s+maximum resident set size", result.stderr)
    if not memory:
        raise RuntimeError("Process peak RSS was unavailable")
    return ({"seconds": elapsed, "rss_mib": int(memory.group(1)) / 2**20}, result.stdout)


def benchmark(baseline, candidate, command, pairs):
    roots = {"baseline": baseline, "candidate": candidate}
    samples = {name: [] for name in roots}
    _, expected = run(baseline, command)
    _, actual = run(candidate, command)
    if actual != expected:
        raise ValueError("Candidate differs during warmup")
    for index in range(pairs):
        order = list(roots) if index % 2 == 0 else list(reversed(roots))
        for name in order:
            values, output = run(roots[name], command)
            if output != expected:
                raise ValueError(f"Output changed during measured pair {index + 1}")
            samples[name].append(values)
    medians = {name: {key: statistics.median(s[key] for s in samples[name])
                      for key in ("seconds", "rss_mib")} for name in roots}
    return {"pairs": pairs, "medians": medians, "samples": samples,
            "speedup": medians["baseline"]["seconds"] / medians["candidate"]["seconds"],
            "stdout": json.loads(expected)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("--pairs", type=int, default=12)
    parser.add_argument("--single", action="store_true")
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    pdb = str(args.pdb.resolve())
    command = ["-m", "rna3d_manip", "find", pdb, "GCG"] if args.single else ["-m", "benchmarks.lookup", pdb]
    print(json.dumps(benchmark(args.baseline.resolve(), args.candidate.resolve(), command, args.pairs), indent=2))


if __name__ == "__main__":
    main()
