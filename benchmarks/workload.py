"""Replay label-to-column and column-to-label lookups on a long RNA mapping."""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rna3d_s2s import MappingIndex, map_columns, pairs_for


def main():
    size = 2900
    bases = "ACGU" * (size // 4)
    row = "-".join(bases[i:i + 57] for i in range(0, size, 57))
    residues = []
    for n, base in enumerate(bases, 1):
        residues.append(dict(model=1, auth_chain="RNA_LONG", label_chain="E", label_seq_id=n,
                             auth_seq_id=str(n // 2), insertion="A" if n % 2 else "",
                             component=base, observed_components=[base] if n % 17 else [],
                             base=base, observed=bool(n % 17)))
    pairs, _ = pairs_for(bases, bases, 1)
    index = MappingIndex({"columns": map_columns(row, 1, pairs, residues)})
    hits = []
    for n in range(18000):
        lab = 1 + (7919 * n) % size
        r = residues[lab - 1]
        col = index.reverse(1, "RNA_LONG", r["auth_seq_id"], r["insertion"])
        if col is None:
            assert not r["observed"]
            hits.append(None)
        else:
            hit = index.column(col)
            assert r["label_seq_id"] == hit["residue"]["label_seq_id"]
            hits.append(hit["target_index"])
    print(len(hits), sha256(json.dumps(hits, separators=(",", ":")).encode()).hexdigest())


if __name__ == "__main__":
    main()
