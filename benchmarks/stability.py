"""Repeat observed residue lookups and verify that the input report is immutable."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from rna3d_s2s import MappingIndex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    digest = sha256(args.report.read_bytes()).hexdigest()
    reference = None
    for _ in range(100):
        report = json.loads(args.report.read_text())
        index = MappingIndex(report)
        columns = []
        for row in report["columns"]:
            if row["status"] == "observed":
                r = row["residue"]
                ordinal = index.reverse(r["model"], r["auth_chain"], r["auth_seq_id"], r["insertion"])
                assert ordinal == row["column"] and index.column(ordinal) == row
                columns.append(ordinal)
        assert columns, "Use a report containing observations"
        if reference is None:
            reference = columns
        assert reference == columns
        assert index.reverse(1, "_no_chain_", 1) is None
        try:
            index.column(len(report["columns"]) + 1)
        except ValueError:
            pass
        else:
            raise AssertionError("Out-of-range column accepted")
    assert digest == sha256(args.report.read_bytes()).hexdigest()
    print(json.dumps({"runs": 100, "observed_per_run": len(reference), "report_sha256": digest}))


if __name__ == "__main__":
    main()
