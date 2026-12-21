"""Run a small and a long fixed drawing with label collisions and paired edges."""

from hashlib import sha256
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from rna3d_rnasearch import layout


def drawing(size=1080):
    width = 36
    residues, edges = [], []
    for i in range(size):
        row, slot = divmod(i, width)
        x = width - 1 - slot if row % 2 else slot
        point = (20 + x * 18, 20 + row * 19)
        if i % 53 == 12:
            point = residues[-1]["x"], residues[-1]["y"]
        residues.append(dict(id=f"A:{i + 1}", label="ACGU"[i % 4], chain="A",
                             x=point[0], y=point[1]))
        if i:
            edges.append(dict(id=f"b{i}", source=f"A:{i}", target=f"A:{i + 1}", kind="backbone"))
        if i >= width + 4 and i % 7 == 0:
            edges.append(dict(id=f"p{i}", source=f"A:{i + 1 - width - 4}", target=f"A:{i + 1}",
                              kind="pair", pseudoknot=i % 3 == 0))
    return dict(canvas=dict(width=685, height=40 + 19 * (1 + size // width), font_size=8, margin=8),
                residues=residues, edges=edges)


if __name__ == "__main__":
    small = json.loads((root / "examples/crowded-pseudoknot.json").read_text())
    digest = sha256()
    for doc in (small, drawing()):
        result = layout(doc)
        assert doc["edges"] == result["edges"] and doc["canvas"] == result["canvas"]
        metrics = result["rnasearch_layout"]
        assert metrics["after"]["overlaps"] <= metrics["before"]["overlaps"]
        assert metrics["after"]["crossings"] <= metrics["before"]["crossings"]
        digest.update(json.dumps(result, separators=(",", ":"), sort_keys=True).encode())
        print(len(doc["residues"]), len(doc["edges"]), metrics["before"], metrics["after"])
    print(digest.hexdigest())
