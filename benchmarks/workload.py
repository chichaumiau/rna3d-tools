"""Draw the same saved layout in both supported formats and hash the files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from print2d.cli import main


def tile(layout, copies):
    span = layout["canvas"]["width"]
    canvas = dict(layout["canvas"], width=span * copies)
    residues, edges = [], []
    for index in range(copies):
        prefix = f"{index}|"
        residues.extend(dict(item, id=prefix + item["id"], x=item["x"] + span * index)
                        for item in layout["residues"])
        edges.extend(dict(edge, id=prefix + edge["id"], source=prefix + edge["source"],
                          target=prefix + edge["target"]) for edge in layout["edges"])
    return {"canvas": canvas, "residues": residues, "edges": edges}


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("--copies", type=int, default=450)
    args = parser.parse_args()
    if args.copies < 1:
        parser.error("copies must be positive")
    layout = tile(json.loads(args.template.read_bytes()), args.copies)
    with TemporaryDirectory(prefix="print2d-bench-") as temporary:
        folder = Path(temporary)
        path = folder / "saved.json"
        path.write_text(json.dumps(layout), encoding="utf-8")
        for suffix in ("ps", "svg"):
            out = folder / ("output." + suffix)
            if main([str(path), str(out)]) != 0:
                raise SystemExit(1)
            data = out.read_bytes()
            print(suffix, len(data), sha256(data).hexdigest())


if __name__ == "__main__":
    run()
