"""Deterministically select disjoint and overlapping chain subsets from a large PDB."""

from hashlib import sha256
from pathlib import Path
import string
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rna3d_pdb_batch import process


def fixture(path):
    chains = string.ascii_uppercase + string.ascii_lowercase + string.digits
    rows = []
    for chain in chains:
        for n in range(1, 601):
            ident = len(rows) + 1
            rows.append(f"ATOM  {ident:5d} {chr(32)}P{chr(32) * 2}   A {chain}{n:4d}"
                        f"    {n * .20:8.3f}{-n * .31:8.3f}{n * .13:8.3f}"
                        "  1.00 20.00           P\n")
        rows.append("TER\n")
    path.write_text("".join(rows) + "END\n", encoding="ascii")
    requests = {f"chain_{i:02d}": {"chains": [chain]} for i, chain in enumerate(chains)}
    requests.update({f"adjacent_{i:02d}": {"chains": [chains[i], chains[i + 1]]}
                     for i in range(0, len(chains) - 1, 4)})
    return requests


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "benchmark.pdb"
        dest = Path(directory) / "outputs"
        result = process(source, fixture(source), dest)
        digest = sha256()
        for p in sorted(dest.iterdir()):
            digest.update(p.read_bytes())
        print(len(result["outputs"]), digest.hexdigest())
