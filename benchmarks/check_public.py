"""Verify deposited public anchors and SVG metadata on independent structures."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree

import rna3d_drawna as tool


FIXTURES = {
    "1EHZ": ("3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f", (76, 75, 0)),
    "1S72": ("8d8dc3e2bf605928b6d2063d1db28b3ac8c410b5082a825f70ee47e9a147d4a8", (2864, 2852, 11)),
    "4TNA": ("ec88291bec667e33de2e34b92829b7f53ea187adf4747cf390620050443b5edd", (75, 73, 1)),
    "1TRA": ("e70d9ce8190cf2600fd963f4a4b52e9cb7c13fb59f8a8d2b93ecf32a890f1db2", (75, 73, 1)),
}


def verify(name, data, config):
    digest, expected_counts = FIXTURES[name]
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Different public snapshot of {name}")
    scene = tool.scene_for(data, config)
    deposited = data.decode("ascii").splitlines()
    points, edges, breaks = (scene[key] for key in ("points", "edges", "breaks"))
    if (len(points), len(edges), len(breaks)) != expected_counts:
        raise ValueError(f"Unexpected numbers of anchors, edges or breaks for {name}")
    for point in points:
        atom = deposited[point["source_line"] - 1]
        identity = (atom[17:20].strip(), atom[21].strip(), int(atom[22:26]), atom[26].strip(), atom[16].strip())
        if identity != tuple(point[key] for key in ("component", "chain", "number", "insertion", "altloc")):
            raise ValueError(f"Different source atom identity for {name} {point['id']}")
        if atom[12:16].strip() != "P" or tuple(float(atom[k:k + 8]) for k in (30, 38, 46)) != point["xyz"]:
            raise ValueError(f"Different anchor coordinates for {name} {point['id']}")
    svg = tool.svg(scene).encode("utf-8")
    doc = ElementTree.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    if [mark.get("data-residue") for mark in doc.findall(ns + "circle")] != [p["id"] for p in points]:
        raise ValueError(f"Different SVG anchor sequence for {name}")
    allowed = [(edge["source"], edge["target"]) for edge in edges]
    actual = dict.fromkeys((mark.get("data-source"), mark.get("data-target"))
                           for mark in doc.findall(f".//{ns}line"))
    if list(actual) != allowed or set(actual).intersection(map(tuple, breaks)):
        raise ValueError(f"Different SVG edge sequence or broken link for {name}")
    terminal = {edge["target"] for edge in edges if edge["terminal"]}
    arrows = [mark.get("data-direction") for mark in doc.findall(ns + "polygon")]
    if set(arrows) - terminal:
        raise ValueError(f"Arrow identifies a nonterminal anchor for {name}")
    return dict(entry=name, input_sha256=digest, counts=expected_counts, terminal_arrows=len(arrows),
                svg_sha256=sha256(svg).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb_directory", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    short = json.loads((root / "examples/1ehz-camera.json").read_text())
    long = json.loads((root / "benchmarks/1s72-camera.json").read_text())
    print(json.dumps([verify(name, (args.pdb_directory / f"{name}.pdb").read_bytes(),
                             long if name == "1S72" else dict(short, title=f"{name} backbone"))
                      for name in FIXTURES], indent=2))


if __name__ == "__main__":
    main()
