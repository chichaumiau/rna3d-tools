"""Alternate matching workload runs and verify byte-identical output."""

import argparse
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
from time import perf_counter


def sample(checkout, workload):
    system = platform.system()
    if system == "Darwin":
        timer = ["/usr/bin/time", "-l"]
        pattern = r"(\d+)\s+maximum resident set size"
        scale = 1
    elif system == "Linux":
        timer = ["/usr/bin/time", "-f", "peak_rss_kib %M"]
        pattern = r"peak_rss_kib (\d+)"
        scale = 1024
    else:
        raise ValueError(f"Unsupported timing platform: {system}")
    started = perf_counter()
    result = subprocess.run([*timer, sys.executable, "-B", "benchmarks/workload.py", *workload],
                            cwd=checkout, capture_output=True, check=True)
    elapsed = perf_counter() - started
    memory = re.search(pattern, result.stderr.decode())
    if memory is None:
        raise ValueError("No peak RSS measurement")
    return result.stdout, {"seconds": elapsed, "peak_rss_bytes": int(memory[1]) * scale}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("mode", choices=("compare", "lookup"))
    parser.add_argument("source", type=Path)
    parser.add_argument("requests", type=Path)
    parser.add_argument("--repeat", type=int, default=500)
    parser.add_argument("--runs", type=int, default=12)
    args = parser.parse_args()
    if args.runs < 2:
        parser.error("--runs must be at least two")
    workload = [args.mode, str(args.source.resolve()), str(args.requests.resolve()), "--repeat", str(args.repeat)]
    checkouts = {"baseline": args.baseline, "candidate": args.candidate}
    stdout, _ = sample(args.baseline, workload)
    warmup, _ = sample(args.candidate, workload)
    if stdout != warmup:
        raise ValueError("The warm-up output differs")
    samples = {name: [] for name in checkouts}
    for i in range(args.runs):
        order = tuple(checkouts) if i % 2 == 0 else tuple(reversed(checkouts))
        for key in order:
            output, measurement = sample(checkouts[key], workload)
            if output != stdout:
                raise ValueError(f"Output differs in round {i + 1}, {key}")
            samples[key].append(measurement)
    medians = {variant: {metric: median(row[metric] for row in rows) for metric in rows[0]}
               for variant, rows in samples.items()}
    print(json.dumps({"platform": platform.platform(), "python": platform.python_version(), "threads": 1,
                      "runs": args.runs, "mode": args.mode, "stdout": json.loads(stdout),
                      "medians": medians, "speedup": medians["baseline"]["seconds"] / medians["candidate"]["seconds"],
                      "samples": samples}, indent=2))


if __name__ == "__main__":
    main()
