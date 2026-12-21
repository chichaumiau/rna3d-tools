"""Verify installed CLI output with the pinned Java project reader."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from workload import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    actual = args.install.resolve()
    source = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(dir=args.scratch) as temporary:
        temp = Path(temporary)
        bpseq, coordinates = generate(temp, 3, "local")
        ct = temp / "synthetic.ct"
        records = [line.split() for line in bpseq.read_text().splitlines()]
        ct.write_text("6 synthetic fixture\n" + "".join(
            f"{i} {base} {i - 1} {i + 1 if i < 6 else 0} {partner} {i}\n"
            for i, (_, base, partner) in enumerate(records, 1)), encoding="ascii")
        reference = temp / "expected.tsv"
        reference.write_text("CHAIN\tA\nSEQUENCE\tAUAUAU\nPAIR\t1\t2\nPAIR\t3\t4\nPAIR\t5\t6\n" +
                             "".join(f"ATOM\t{i}\t{i}\tP\t1.25\t2.5\t3.75\n" for i in range(1, 7)),
                             encoding="ascii")
        runtime = f"{actual / 'classes'}:{actual / 'lib'}/*"
        subprocess.run(["javac", "-cp", runtime, "-d", temp, source / "VerifyPreparedProject.java"], check=True)
        for kind, path in (("ct", ct), ("bpseq", bpseq)):
            output = temp / kind
            subprocess.run(["rna3d-assemble-prepare", kind, path, coordinates, output, "--chain", "A"],
                           cwd=temp, check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["java", "-Djava.awt.headless=true", "-Dassemble2.offline=true",
                            f"-Dassemble2.home={actual}", f"-Duser.home={temp / 'home'}", "-cp", f"{temp}:{runtime}",
                            "VerifyPreparedProject", output, reference], cwd=temp, check=True)


if __name__ == "__main__":
    main()
