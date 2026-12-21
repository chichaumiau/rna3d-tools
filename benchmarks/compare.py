"""Compare observed first-paint time and peak RSS in alternating GUI launches."""

import argparse
import json
import platform
import re
import statistics
import tempfile
import time
from pathlib import Path

from desktop import CLASSES, run


def collect(jar, classes, scenario, resources):
    start = time.perf_counter()
    report, paint = run(jar, classes, scenario, resources)
    wall = time.perf_counter() - start
    text = resources.read_text()
    if platform.system() == "Darwin":
        peak = int(re.search(r"^\s*(\d+)\s+maximum resident set size$", text, re.MULTILINE).group(1))
    else:
        peak = int(text.strip()) * 1024
    return report, {"first_pulse_s": paint, "process_s": wall, "peak_rss_bytes": peak}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=lambda value: Path(value).resolve(strict=True))
    parser.add_argument("candidate", type=lambda value: Path(value).resolve(strict=True))
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--scenario", choices=("startup", "replay"), default="startup")
    parser.add_argument("--classes", type=lambda value: Path(value).resolve(strict=True), default=CLASSES)
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("Use at least three measured pairs")
    jars = {"baseline": args.baseline, "candidate": args.candidate}
    samples = {side: [] for side in jars}
    reference = None
    with tempfile.TemporaryDirectory(prefix="rnartist-resources-") as temp:
        resources = Path(temp) / "time.txt"
        for index in range(args.runs + 1):
            order = tuple(jars)
            if index % 2:
                order = order[::-1]
            for side in order:
                report, timing = collect(jars[side], args.classes, args.scenario, resources)
                if reference is None:
                    reference = report
                assert report == reference, side
                if index:
                    samples[side].append(timing)
    medians = {side: {key: statistics.median(item[key] for item in runs)
                      for key in ("first_pulse_s", "process_s")}
               for side, runs in samples.items()}
    peak = {side: max(item["peak_rss_bytes"] for item in runs) for side, runs in samples.items()}
    print(json.dumps({"scenario": args.scenario, "runs": samples, "medians": medians,
                      "peak_rss_bytes": peak, "output": reference}, indent=2))


if __name__ == "__main__":
    main()
