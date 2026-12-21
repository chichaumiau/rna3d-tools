"""Build the reproducible 1EHZ drawing from RNAView 3.0.0 output."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from rna3d_rnasearch import Drawing, layout


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def section(text, name):
    _, matched, tail = text.partition("BEGIN_" + name + "\n")
    body, ended, _ = tail.partition("END_" + name)
    if not matched or not ended:
        raise ValueError(f"Missing RNAView section {name}")
    return body.splitlines()


def graph(pdb, report, stacks):
    if not any(line[:9] == "HEADER   " and line[62:66] == "1EHZ"
               for line in pdb.read_text().splitlines() if len(line) >= 66):
        raise ValueError("Expected the 1EHZ PDB deposit")
    residue_data = json.loads(stacks.read_text())
    if (residue_data["schema_version"], residue_data["model"], residue_data["method"]) != (
            1, 1, "ring-plane-overlap-v1"):
        raise ValueError("Expected RNAView 3.0.0 model 1 stacking records")
    seq = residue_data["residues"]
    if [(r["index"], r["chain"], r["resseq"], r["insertion_code"]) for r in seq] != [
            (i, "A", i, None) for i in range(1, 77)]:
        raise ValueError("Unexpected RNAView residue order for the public example")
    residues = [dict(id=f"A:{r['resseq']}", label=r["base"].upper(), chain=r["chain"],
                     source_residue=r["residue_name"], residue_number=r["resseq"])
                for r in seq]
    backbone = [dict(id=f"backbone:{i}", kind="backbone", source=f"A:{i}",
                     target=f"A:{i+1}", source_rule="consecutive deposited residues in 1EHZ")
                for i in range(1, 76)]
    text = report.read_text()
    lines = section(text, "base-pair")
    base_edges = []
    for n, record in enumerate(lines, 1):
        match = re.fullmatch(r"\s*(\d+)_(\d+),\s+A:\s+(\d+)\s+(\S+)\s+(\d+)\s+A:\s+(.*)", record)
        if match is None:
            raise ValueError(f"Unexpected 1EHZ RNAView record {n}")
        i, j, p, bases, q, detail = match.groups()
        if (i, j) != (p, q):
            raise ValueError("RNAView index and PDB residue number differ")
        kind = "stacking" if detail.strip() == "stacked" else "pair"
        base_edges.append(dict(id=f"out:{n}", kind=kind, source=f"A:{p}", target=f"A:{q}",
                               source_record=record, bases=bases, annotation=detail,
                               tertiary_marker="!" in detail))
    stacking = [dict(id=f"stacks:{n}", kind="stacking", source=f"A:{item['i']}",
                     target=f"A:{item['j']}", source_record=item)
                for n, item in enumerate(residue_data["stacks"], 1)
                if item["legacy_stacked"] or item["geometry_stacked"]]
    source = dict(pdb_id="1EHZ", annotator="RNAView 3.0.0", input_sha256=digest(pdb),
                  pair_records_sha256=sha256("\n".join(lines).encode()).hexdigest(),
                  stack_records_sha256=digest(stacks), raw_base_pair_records=len(base_edges),
                  geometry_or_legacy_stack_records=len(stacking),
                  raw_multiplets=section(text, "multiplets"))
    doc = dict(canvas=dict(width=510, height=240, font_size=12, margin=12),
               residues=residues, edges=backbone + base_edges + stacking, annotation_source=source)
    positions = Drawing(doc).positions
    for index, (r, point) in enumerate(zip(residues, positions)):
        # Make one crowded starting position in the diagram, leaving every
        # feature of the input annotation intact.
        r["x"], r["y"] = positions[34] if index == 35 else point
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("stacks", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    initial = graph(args.pdb, args.out, args.stacks)
    result = layout(initial, max_moves=20)
    assert initial["edges"] == result["edges"] and initial["canvas"] == result["canvas"]
    args.directory.mkdir()
    for name, data in (("initial.json", initial), ("resolved.json", result)):
        (args.directory / name).write_text(json.dumps(data, indent=2) + "\n")
    metrics = result["rnasearch_layout"]
    print(json.dumps({"annotation_source": initial["annotation_source"],
                      "residues": len(initial["residues"]), "edges": len(initial["edges"]),
                      "before": metrics["before"], "after": metrics["after"]}))


if __name__ == "__main__":
    main()
