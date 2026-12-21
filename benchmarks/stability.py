"""Repeat the actual batch API and check deterministic outputs across retries."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile

from rna3d_pdb_batch import process


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "source.pdb"
        source.write_text(
            "ATOM      1  C1'   A A   1      11.234  -7.111   0.001  0.50 20.00           C\n"
            "TER\n"
            "ATOM      2  C1'   C B   1      21.234 -17.111  10.001  0.50 20.00           C\n"
            "TER\nEND\n",
            encoding="ascii",
        )
        original = sha256(source.read_bytes()).hexdigest()
        expected = None
        failures = 0
        for run in range(100):
            dest = root / f"run_{run}"
            if run % 10 == 0:
                try:
                    process(source, {"ok": {"chains": ["A"]}, "bad": {"chains": ["C"]}}, dest)
                except ValueError:
                    failures += 1
                else:
                    raise AssertionError("Unexpected successful run with missing chain")
                assert not dest.exists()

            process(source, {"one": {"chains": ["A"]}, "both": {"chains": ["A", "B"]}}, dest)
            result = sha256(b"".join(p.read_bytes() for p in sorted(dest.iterdir()))).hexdigest()
            expected = expected or result
            assert result == expected
        assert sha256(source.read_bytes()).hexdigest() == original
        assert not list(root.glob(".*"))
        print(json.dumps({"successful_replays": 100, "expected_failures_retried": failures,
                          "output_sha256": expected, "source_sha256": original}))


if __name__ == "__main__":
    main()
