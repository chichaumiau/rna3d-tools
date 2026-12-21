"""Alternating end-to-end runs of two already built NUCLIN packages."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import time


def sample(project):
    mac = platform.system() == "Darwin"
    start = time.perf_counter()
    completed = subprocess.run(
        ["/usr/bin/time", "-l" if mac else "-v", "sh", "benchmarks/run.sh"],
        cwd=project, capture_output=True, text=True, check=True, timeout=60,
        env={**os.environ, "LC_ALL": "C"},
    )
    elapsed = time.perf_counter() - start
    memory = re.search(
        r"(\d+)\s+maximum resident set size" if mac else r"Maximum resident set size \(kbytes\): (\d+)",
        completed.stderr,
    )
    if not memory:
        raise ValueError("Peak resident set missing from /usr/bin/time output")
    rss_mib = int(memory[1]) / (1048576 if mac else 1024)
    return {"seconds": elapsed, "rss_mib": rss_mib}, completed.stdout.strip()


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("baseline", type=Path)
parser.add_argument("candidate", type=Path)
parser.add_argument("--pairs", type=int, default=12)
args = parser.parse_args()
if args.pairs < 2:
    parser.error("at least two alternating pairs are required")
projects = {"baseline": args.baseline, "candidate": args.candidate}
samples = {name: [] for name in projects}
expected = sample(args.baseline)[1]
if sample(args.candidate)[1] != expected:
    raise ValueError("warmup output differs")
for index in range(args.pairs):
    for name in list(projects)[::(-1 if index % 2 else 1)]:
        record, result = sample(projects[name])
        if result != expected:
            raise ValueError(f"{name} changed output at pair {index + 1}")
        samples[name].append(record)
medians = {
    name: {field: statistics.median(record[field] for record in records) for field in ("seconds", "rss_mib")}
    for name, records in samples.items()
}
print(json.dumps({
    "platform": platform.platform(), "pairs": args.pairs, "result": expected,
    "samples": samples, "medians": medians,
    "speedup": medians["baseline"]["seconds"] / medians["candidate"]["seconds"],
}, indent=2))
