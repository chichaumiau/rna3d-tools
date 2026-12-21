"""Compare two NUCLSQ JARs using matched alternating runs and peak RSS."""

import argparse
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
from time import perf_counter


def measure(jar):
    mac = sys.platform == "darwin"
    time_flags = ["-l"] if mac else ["-f", "%M"]
    workload = Path(__file__).with_name("workload.py")
    command = ["/usr/bin/time", *time_flags, sys.executable, "-B", workload, "--jar", jar]
    start = perf_counter()
    result = subprocess.run(command, check=True, capture_output=True, text=True, timeout=45)
    duration = perf_counter() - start
    if mac:
        rss = int(re.search(r"(\d+)\s+maximum resident set size", result.stderr)[1])
    else:
        rss = int(result.stderr.strip()) * 1024
    return {"seconds": duration, "peak_rss_mib": rss / (1024 * 1024), "digest": result.stdout.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--pairs", type=int, default=12)
    args = parser.parse_args()
    jars = {"baseline": args.baseline.resolve(), "candidate": args.candidate.resolve()}
    samples = {key: [] for key in jars}
    expected = measure(jars["baseline"])["digest"]
    assert measure(jars["candidate"])["digest"] == expected
    for pair in range(args.pairs):
        order = ("baseline", "candidate") if pair % 2 == 0 else ("candidate", "baseline")
        for version in order:
            sample = measure(jars[version])
            assert sample["digest"] == expected
            samples[version].append(sample)
    medians = {version: {field: median(row[field] for row in rows) for field in ("seconds", "peak_rss_mib")}
               for version, rows in samples.items()}
    print(json.dumps({"samples": samples, "pairs": args.pairs, "platform": platform.platform(),
                      "medians": medians, "digest": expected}, indent=2))


if __name__ == "__main__":
    main()
