"""Compare selection workloads on the same machine and confirm equal output."""
import argparse
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time

def measure(script, fixture):
    cmd = ["node", str(script), str(fixture), "6000"]
    if sys.platform == "darwin":
        cmd = ["/usr/bin/time", "-l", *cmd]
        pattern = rb"^ +([0-9]+) +maximum resident set size$"
        unit = 1024 * 1024
    elif sys.platform.startswith("linux") and Path("/usr/bin/time").is_file():
        cmd = ["/usr/bin/time", "-f", "%M max RSS KiB", *cmd]
        pattern = rb"^([0-9]+) max RSS KiB$"
        unit = 1024
    else:
        pattern = None
        unit = 1
    start = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, check=True, timeout=30)
    seconds = time.perf_counter() - start
    match = re.search(pattern, r.stderr, re.M) if pattern else None
    return r.stdout, {"seconds": seconds, "rss_mib": int(match[1]) / unit if match else None}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("before", type=Path, help="path to baseline bench/selection.mjs")
    ap.add_argument("after", type=Path, help="path to optimized bench/selection.mjs")
    ap.add_argument("fixture", type=Path)
    ap.add_argument("--runs", type=int, default=13)
    args = ap.parse_args()
    if args.runs < 3:
        ap.error("Use at least three measured pairs.")
    evidence = {"before": [], "after": []}
    expected = None
    for i in range(-2, args.runs):
        order = ("before", "after") if i % 2 == 0 else ("after", "before")
        for side in order:
            outcome, measure_row = measure(getattr(args, side), args.fixture)
            if expected is None:
                expected = outcome
            if expected != outcome:
                raise ValueError("Workload output changed.")
            if i >= 0:
                evidence[side].append(measure_row)
    medians = {side: {key: statistics.median(item[key] for item in rows if item[key] is not None)
                      for key in ("seconds", "rss_mib") if rows[0][key] is not None}
               for side, rows in evidence.items()}
    print(json.dumps({"stdout": expected.decode(), "samples": evidence, "medians": medians,
                      "speedup": medians["before"]["seconds"] / medians["after"]["seconds"]}, indent=2))


if __name__ == "__main__":
    main()
