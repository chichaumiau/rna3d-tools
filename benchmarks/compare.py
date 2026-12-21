"""Alternate exact-output RNArtistCore rendering of two installed JARs."""

import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from render import drawing_inputs, snapshot


def timed(jar, mode):
    with tempfile.TemporaryDirectory(prefix="rnartist-timing-") as temp:
        folder = Path(temp)
        args, expected = drawing_inputs(folder, mode)
        originals = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        command = [
            "java", "-Xmx1g", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true", "-jar",
            str(jar), *map(str, args),
        ]
        resources = folder / "time.log"
        if sys.platform == "darwin":
            measured = ["/usr/bin/time", "-o", str(resources), "-l", *command]
        elif sys.platform == "linux" and Path("/usr/bin/time").is_file():
            measured = ["/usr/bin/time", "-o", str(resources), "-f", "maximum_rss_kb=%M", *command]
        else:
            measured = command
        start = time.perf_counter_ns()
        result = subprocess.run(measured, cwd=folder, check=True, capture_output=True, text=True, timeout=90)
        elapsed = (time.perf_counter_ns() - start) / 1e9
        peak = None
        if measured != command:
            time_log = resources.read_text()
            resources.unlink()
            if sys.platform == "darwin":
                match = re.search(r"^\s*(\d+)\s+maximum resident set size$", time_log, re.MULTILINE)
            else:
                match = re.search(r"^maximum_rss_kb=(\d+)$", time_log, re.MULTILINE)
            assert match is not None, time_log
            peak = int(match.group(1)) * (1024 if sys.platform == "linux" else 1)
        report = snapshot(folder, originals, result, expected)
        return elapsed, peak, report


def compare(baseline, candidate, mode, count):
    report = None
    runs = {"baseline": [], "candidate": []}
    jars = {"baseline": baseline, "candidate": candidate}
    for round_number in range(count + 1):
        sides = list(jars)
        if round_number % 2:
            sides.reverse()
        for side in sides:
            elapsed, peak, obs = timed(jars[side], mode)
            if report is None:
                report = obs
            assert report == obs, (mode, side, round_number)
            if round_number:
                runs[side].append({"seconds": elapsed, "rss_bytes": peak})
    medians = {side: statistics.median(item["seconds"] for item in jobs) for side, jobs in runs.items()}
    peak = {side: max((item["rss_bytes"] or 0 for item in jobs), default=0) or None for side, jobs in runs.items()}
    return {"mode": mode, "runs": runs, "medians_s": medians, "peak_rss_bytes": peak,
            "speedup": medians["baseline"] / medians["candidate"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=lambda value: Path(value).resolve(strict=True))
    parser.add_argument("candidate", type=lambda value: Path(value).resolve(strict=True))
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--mode", action="append", choices=["single", "uniform", "mixed"])
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("at least three measured pairs per mode are required")
    for mode in args.mode or ["single", "uniform", "mixed"]:
        print(json.dumps(compare(args.baseline, args.candidate, mode, args.runs)), flush=True)


if __name__ == "__main__":
    main()
