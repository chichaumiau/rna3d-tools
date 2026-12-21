"""Prepare a display-only RNArtistCore bundle from RNAView 3.0.0 reports."""

import argparse
import hashlib
import json
import re
from pathlib import Path

PAIR = re.compile(
    r"^\s*(?P<left>\d+)_(?P<right>\d+),\s*"
    r"(?P<left_chain>[^:\s]*):\s*(?P<left_number>-?\d+)(?P<left_icode>[A-Za-z])?\s+"
    r"\S+\s+(?P<right_number>-?\d+)(?P<right_icode>[A-Za-z])?\s+(?P<right_chain>[^:\s]*):\s+(?P<annotation>.*)"
)


def read_report(report):
    lines = report.read_text().splitlines()
    begin = lines.index("BEGIN_base-pair")
    end = lines.index("END_base-pair", begin)
    return [(number, line) for number, line in enumerate(lines[begin + 1:end], begin + 2) if line.strip()]


def read_residues(stacks):
    payload = json.loads(stacks.read_text())
    if payload.get("schema_version") != 1 or not isinstance(payload.get("residues"), list):
        raise ValueError("Expected RNAView stacking report schema version 1")
    residues = {}
    chains = {}
    ids = set()
    for residue in payload["residues"]:
        index = int(residue["index"])
        chain = residue["chain"]
        identity = (chain, residue["resseq"], residue["insertion_code"])
        if index in residues or identity in ids:
            raise ValueError(f"Duplicate RNAView residue {index}")
        ids.add(identity)
        nodes = chains.setdefault(chain, [])
        base = residue.get("base", "").upper()
        node = {
            "id": f"model-{payload['model']}:residue-{index}",
            "pdb_id": identity,
            "draw_position": len(nodes) + 1,
            "label": base if base in {"A", "C", "G", "U"} else "X",
            "source": residue,
        }
        nodes.append(node)
        residues[index] = node
    if not residues:
        raise ValueError("RNAView report has no residues")
    return payload, residues, chains


def resolve(match, residues, field):
    node = residues.get(int(match[field]))
    reported = (
        match[f"{field}_chain"],
        int(match[f"{field}_number"]),
        match[f"{field}_icode"],
    )
    if node and node["pdb_id"] == reported:
        return node
    return None


def drawing_inputs(chains, residues, report):
    pairs = {chain: [] for chain in chains}
    rows = []
    for line_number, line in read_report(report):
        row = {"id": f"rnaview-line-{line_number}", "raw": line, "drawn": False}
        rows.append(row)
        match = PAIR.match(line)
        if not match:
            row["reason"] = "unrecognized endpoint syntax"
            continue
        left, right = (resolve(match, residues, field) for field in ("left", "right"))
        if not left or not right:
            row["reason"] = "missing residue mapping"
            continue
        row["ends"] = [left["id"], right["id"]]
        if left["pdb_id"][0] != right["pdb_id"][0]:
            row["reason"] = "interchain interaction"
            continue
        annotation = match["annotation"]
        if not re.match(r"^(?:\+/\+|-/-|W/W)\s+cis\b", annotation) or "!" in annotation:
            row["reason"] = "retained raw annotation"
            continue
        chain = left["pdb_id"][0]
        start, end = sorted((left["draw_position"], right["draw_position"]))
        if start == end or any(
            start in (a, b) or end in (a, b) or start < a < end < b or a < start < b < end
            for a, b in pairs[chain]
        ):
            row["reason"] = "crossing or repeated endpoint"
            continue
        if left["label"] == "X" or right["label"] == "X":
            row["reason"] = "unmapped display base"
            continue
        row["drawn"] = True
        pairs[chain].append((start, end))
    return pairs, rows


def write_bundle(report, stacks, folder):
    if folder.exists():
        raise ValueError("Choose a new bundle directory")
    payload, residues, chains = read_residues(stacks)
    pairs, rows = drawing_inputs(chains, residues, report)
    folder.mkdir()
    data = folder / "input"
    data.mkdir()
    drawings = []
    for number, (chain, nodes) in enumerate(chains.items(), 1):
        name = f"chain-{number}"
        brackets = ["."] * len(nodes)
        for start, end in pairs[chain]:
            brackets[start - 1], brackets[end - 1] = "(", ")"
        label_string = "".join(node["label"] for node in nodes)
        (data / f"{name}.vienna").write_text(f">{name}\n{label_string}\n{''.join(brackets)}\n")
        drawings.append({"file": f"input/{name}.vienna", "chain": chain, "nodes": nodes})
    input_hashes = {}
    for kind, path in (("interactions.out", report), ("stacks.json", stacks)):
        content = path.read_bytes()
        (folder / kind).write_bytes(content)
        input_hashes[kind] = hashlib.sha256(content).hexdigest()
    manifest = {"schema_version": 1, "model": payload["model"], "drawings": drawings,
                "interactions": rows, "source_sha256": input_hashes}
    (folder / "annotation.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("stacks", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        write_bundle(args.report, args.stacks, args.output)
    except (ValueError, KeyError, TypeError, OSError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
