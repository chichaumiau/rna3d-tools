"""Alternate the two browser replay builds and compare output and timing."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("baseline", type=Path)
parser.add_argument("candidate", type=Path)
parser.add_argument("--pairs", type=int, default=12)
parser.add_argument("--rnaml", type=Path)
args = parser.parse_args()
if not 3 <= args.pairs <= 100:
    parser.error("--pairs must be between 3 and 100")
paths = {"baseline": args.baseline.resolve(), "candidate": args.candidate.resolve()}
environment = os.environ.copy()
if args.rnaml:
    environment["RNAMLVIEW_BENCH_RNAML"] = str(args.rnaml.resolve())


def run(side):
    darwin = platform.system() == "Darwin"
    prefix = ["/usr/bin/time", "-l" if darwin else "-v"]
    start = time.perf_counter()
    result = subprocess.run(prefix + ["node", "benchmarks/replay.mjs", "--timings"],
                            cwd=paths[side], env=environment, text=True, capture_output=True, check=True)
    wall = time.perf_counter() - start
    output = json.loads(result.stdout)
    elapsed = json.loads(next(line for line in result.stderr.splitlines() if line.startswith("{")))["elapsed_ms"]
    match = re.search(r"(\d+)\s+maximum resident set size" if darwin else r"Maximum resident set size \(kbytes\):\s*(\d+)",
                      result.stderr)
    rss = int(match[1]) * (1 if darwin else 1024) / 1024 ** 2
    return output, {"wall_s": wall, "browser_drag_ms": elapsed, "command_peak_rss_mib": rss}


expected, _ = run("baseline")
assert run("candidate")[0] == expected
samples = {side: [] for side in paths}
for index in range(args.pairs):
    for side in (paths if index % 2 == 0 else reversed(paths)):
        output, measurements = run(side)
        assert output == expected, (side, output, expected)
        samples[side].append(measurements)
medians = {side: {key: statistics.median(sample[key] for sample in values) for key in values[0]}
           for side, values in samples.items()}
print(json.dumps({"platform": platform.platform(), "pairs": args.pairs, "expected_output": expected,
                  "medians": medians, "samples": samples}, indent=2))
