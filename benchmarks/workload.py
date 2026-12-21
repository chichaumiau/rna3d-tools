"""Run the fixed 1EHZ deck and hash numerical results and reports."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, default=ROOT / "build/nuclsq.jar")
    parser.add_argument("--cycles", type=int, default=6)
    args = parser.parse_args()
    java_home = os.environ.get("JAVA_HOME")
    java = Path(java_home, "bin/java") if java_home else "java"
    with tempfile.TemporaryDirectory(prefix="nuclsq-workload-") as tmp:
        output = Path(tmp, "result")
        run = subprocess.run(
            [java, "-XX:ActiveProcessorCount=2", "-Xms32m", "-Xmx256m", "-jar", args.jar,
             ROOT / "examples/1ehz", output, str(args.cycles)],
            check=True, capture_output=True, timeout=45,
        )
        checksum = hashlib.sha256(run.stdout)
        for path in sorted(output.iterdir()):
            if path.name == "LSQ.DAT.tmp":
                continue
            body = path.read_bytes()
            if path.suffix == ".OUT":
                body = b"\n".join(line for line in body.splitlines() if not line.startswith((b" DATE:", b" TIME:")))
            checksum.update(path.name.encode("ascii"))
            checksum.update(body)
        print(checksum.hexdigest())


if __name__ == "__main__":
    main()
