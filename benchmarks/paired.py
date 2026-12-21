"""Alternate complete conversions and require matching output bytes."""

import argparse
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
from time import perf_counter


def sample(directory, pattern):
    mac = platform.system() == "Darwin"
    timer = ["/usr/bin/time", "-l"] if mac else ["/usr/bin/time", "-f", "rss %M"]
    rss_pattern = r"(\d+)\s+maximum resident set size" if mac else r"rss (\d+)"
    start = perf_counter()
    proc = subprocess.run([*timer, sys.executable, "-B", "benchmarks/workload.py", "--pattern", pattern],
                          cwd=directory, capture_output=True, check=True)
    elapsed = perf_counter() - start
    rss = int(re.search(rss_pattern, proc.stderr.decode())[1]) * (1 if mac else 1024)
    return proc.stdout, {"seconds": elapsed, "peak_rss_bytes": rss}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--pattern", choices=("local", "crossing"), default="local")
    args = parser.parse_args()
    directories = {"baseline": args.baseline, "candidate": args.candidate}
    outputs = {}
    for name, directory in directories.items():
        outputs[name], _ = sample(directory, args.pattern)
    if outputs["baseline"] != outputs["candidate"]:
        raise ValueError("Warm-up project files differ")
    samples = {name: [] for name in directories}
    for pair in range(12):
        order = tuple(directories) if pair % 2 == 0 else tuple(reversed(directories))
        for name in order:
            output, measured = sample(directories[name], args.pattern)
            if output != outputs["baseline"]:
                raise ValueError(f"Project file digests changed in pair {pair + 1}: {name}")
            samples[name].append(measured)
    medians = {name: {key: median(row[key] for row in runs) for key in runs[0]}
               for name, runs in samples.items()}
    print(json.dumps({"pattern": args.pattern, "pairs": 12, "platform": platform.platform(),
                      "python": platform.python_version(), "medians": medians,
                      "speedup": medians["baseline"]["seconds"] / medians["candidate"]["seconds"],
                      "artifacts": outputs["baseline"].decode().splitlines(), "samples": samples}, indent=2))


if __name__ == "__main__":
    main()
