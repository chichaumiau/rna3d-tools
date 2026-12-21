"""Render fixed PDB coordinates as a reproducible orthographic backbone schematic."""

import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import tempfile
from xml.sax.saxutils import escape, quoteattr


RNA = {"A", "C", "G", "U", "I", "DA", "DC", "DG", "DT", "DU", "DI",
       "PSU", "2MG", "H2U", "M2G", "OMC", "OMG", "YYG", "5MC", "7MG", "5MU", "1MA"}
FALLBACK_COLOR = "#35615f"


def bounded(value, name, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper or not math.isfinite(value):
        raise ValueError(f"Invalid {name}")
    return float(value)


def vector(value, name):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{name} must have three coordinates")
    return tuple(bounded(c, name, -1e6, 1e6) for c in value)


def unit(v, name):
    length = math.hypot(*v)
    if length < 1e-9:
        raise ValueError(f"Degenerate {name}")
    return tuple(x / length for x in v)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def paint(value):
    if not isinstance(value, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
        raise ValueError("Colors must be six-digit hex values")
    return value.lower()


def safe_text(value):
    if not isinstance(value, str) or any(
            not (ord(c) in (9, 10, 13) or 0x20 <= ord(c) <= 0xd7ff
                 or 0xe000 <= ord(c) <= 0xfffd or 0x10000 <= ord(c) <= 0x10ffff) for c in value):
        raise ValueError("Invalid XML text")
    return value


def settings(raw):
    if not isinstance(raw, dict):
        raise ValueError("Expected a configuration object")
    model = raw.get("model", 1)
    if type(model) is not int or model < 1:
        raise ValueError("Model number must be positive")
    chains = raw.get("chains")
    if (not isinstance(chains, list) or not chains or
            any(not isinstance(chain, str) or len(chain) > 1 or chain == " " for chain in chains)):
        raise ValueError("Supply PDB chain IDs. For a blank chain use an empty string.")
    if len(set(chains)) != len(chains):
        raise ValueError("Chain list contains duplicates")
    anchor = raw.get("anchor", "P")
    if anchor not in ("P", "C4'"):
        raise ValueError("Anchor must be P or C4'")
    extensions = raw.get("modified_residues", [])
    if (not isinstance(extensions, list) or any(
            not isinstance(name, str) or re.fullmatch(r"[A-Z0-9]{1,3}", name) is None for name in extensions)):
        raise ValueError("Invalid modified_residues")
    toward = unit(vector(raw.get("toward", [0.3, 0.7, 1]), "toward"), "camera direction")
    up = unit(vector(raw.get("up", [0, 1, 0]), "up"), "camera up axis")
    right = unit(cross(up, toward), "camera axes")
    vertical = cross(toward, right)
    width = bounded(raw.get("width", 760), "canvas width", 100, 12000)
    height = bounded(raw.get("height", 540), "canvas height", 100, 12000)
    stroke_width = bounded(raw.get("stroke_width", 3), "stroke width", 0.1, 50)
    margin = bounded(raw.get("margin", 28), "canvas margin", stroke_width * 2, min(width, height) / 3)
    colors = read_colors(raw.get("segments", []), chains)
    return dict(model=model, chains=frozenset(chains), allowed=RNA | set(extensions), anchor=anchor,
                width=width, height=height, margin=margin, stroke_width=stroke_width,
                right=right, vertical=vertical, toward=toward, colors=colors,
                title=safe_text(raw.get("title", "RNA backbone")),
                max_gap=bounded(raw.get("max_anchor_distance", 12.0), "anchor gap", 1, 100))


def read_colors(raw, chains):
    if not isinstance(raw, list):
        raise ValueError("segments must be a list")
    by_chain = defaultdict(list)
    for row in raw:
        if not isinstance(row, dict) or row.get("chain") not in chains:
            raise ValueError("Segment chain must be selected")
        start, end = row.get("start"), row.get("end")
        if type(start) is not int or type(end) is not int or start > end:
            raise ValueError("Segment bounds must be ordered integer residue numbers")
        by_chain[row["chain"]].append((start, end, paint(row.get("color"))))
    for bands in by_chain.values():
        bands.sort()
        if any(a[1] >= b[0] for a, b in zip(bands, bands[1:])):
            raise ValueError("Overlapping color segments on one chain")
    return by_chain


def read_anchors(text, config):
    """Choose one actual anchor per residue, keeping TER boundaries."""
    records = {}
    section = 0
    active = 1
    explicit = False
    saw_coordinates = False
    model_numbers = set()
    alternatives = set()
    wanted = config["model"]
    chains, allowed = config["chains"], config["allowed"]
    anchor = config["anchor"]
    anchor_names = ("C4'", "C4*") if anchor == "C4'" else (anchor,)
    for n, line in enumerate(text.splitlines(), 1):
        kind = "ATOM" if line.startswith(("ATOM  ", "HETATM")) else line[:6].strip()
        if kind == "MODEL":
            if (not explicit and saw_coordinates) or (explicit and active is not None):
                raise ValueError(f"Unexpected MODEL at line {n}")
            explicit = True
            active = int(line[10:14])
            if active < 1 or active in model_numbers:
                raise ValueError(f"Invalid or repeated MODEL at line {n}")
            model_numbers.add(active)
            section += 1
        elif kind == "ENDMDL":
            if not explicit or active is None:
                raise ValueError(f"Unexpected ENDMDL at line {n}")
            active = None
            section += 1
        elif kind == "TER" and active == wanted:
            section += 1
        elif kind in ("ATOM", "HETATM"):
            if explicit and active is None:
                raise ValueError(f"Coordinate outside a model at line {n}")
            saw_coordinates = True
            if active != wanted:
                continue
            if len(line) < 54:
                raise ValueError(f"Truncated coordinate record at line {n}")
            if line[12:16].strip() not in anchor_names:
                continue
            chain = line[21].strip()
            component = line[17:20].strip()
            if chain not in chains or component not in allowed:
                continue
            residue = int(line[22:26])
            insertion = line[26].strip()
            key = (section, chain, residue, insertion)
            pos = tuple(bounded(float(line[k:k+8]), "atom coordinate", -1e5, 1e5) for k in (30, 38, 46))
            occupancy = bounded(float(line[54:60].strip() or "1"), "atom occupancy", 0, 1)
            if occupancy == 0:
                continue
            altloc = line[16].strip()
            choice = (key, altloc)
            if choice in alternatives:
                raise ValueError(f"Duplicate anchor alternative at line {n}")
            alternatives.add(choice)
            priority = (-occupancy, altloc != "", altloc)
            if key in records:
                current = records[key]
                if current["priority"] < priority:
                    continue
            identifier = f"{wanted}/{section}/{chain}:{residue}{insertion}"
            records[key] = dict(id=identifier, section=section, chain=chain, number=residue,
                                insertion=insertion, component=component, xyz=pos, altloc=altloc,
                                source_line=n, occupancy=occupancy, priority=priority)
    if explicit and active is not None:
        raise ValueError("Missing ENDMDL")
    if not records:
        raise ValueError("No selected anchors with observed positive occupancy")
    unavailable = config["chains"] - {r["chain"] for r in records.values()}
    if unavailable:
        raise ValueError(f"No selected anchors on chains {sorted(unavailable)}")
    for value in records.values():
        value.pop("priority")
    return list(records.values())


def project(xyz, config):
    return dot(xyz, config["right"]), dot(xyz, config["vertical"]), dot(xyz, config["toward"])


def color_of(node, config):
    for lo, hi, color in config["colors"][node["chain"]]:
        if lo <= node["number"] <= hi:
            return color
    return FALLBACK_COLOR


def follows(a, b, maximum):
    if a["section"] != b["section"] or a["chain"] != b["chain"]:
        return False
    n, m = a["number"], b["number"]
    previous, current = a["insertion"], b["insertion"]
    left = ord(previous) if len(previous) == 1 else ord("A") - 1
    right = ord(current) if len(current) == 1 else ord("A") - 1
    adjacent = (m == n + 1 and not current) or (n == m and right == left + 1)
    return adjacent and math.dist(a["xyz"], b["xyz"]) <= maximum


def geometry(anchors, config, input_digest):
    projected = [project(a["xyz"], config) for a in anchors]
    lowx, highx = min(v[0] for v in projected), max(v[0] for v in projected)
    lowy, highy = min(v[1] for v in projected), max(v[1] for v in projected)
    spanx, spany = max(highx - lowx, 1e-9), max(highy - lowy, 1e-9)
    w, h, pad = config["width"], config["height"], config["margin"]
    scale = min((w - 2 * pad) / spanx, (h - 2 * pad) / spany)
    # A single point or thin line should remain a schematic anchor,
    # even when a declared canvas is very large.
    scale = min(scale, max(w, h))

    center_x, center_y = (lowx + highx) * 0.5, (lowy + highy) * 0.5
    mid_w, mid_h = w * 0.5, h * 0.5

    points = []
    for a, (u, v, z) in zip(anchors, projected):
        screen = (mid_w + scale * (u - center_x), mid_h - scale * (v - center_y), z)
        points.append(dict(a, screen=screen, color=color_of(a, config)))
    edges = []
    breaks = []
    for ai, bi in zip(range(len(points)), range(1, len(points))):
        a, b = points[ai], points[bi]
        if not follows(a, b, config["max_gap"]):
            breaks.append([a["id"], b["id"]])
            continue
        edge = dict(source=a["id"], target=b["id"], start=a["screen"], end=b["screen"],
                    source_color=a["color"], target_color=b["color"])
        edges.append(edge)
    starts = {e["source"] for e in edges}
    for edge in edges:
        edge["terminal"] = edge["target"] not in starts
    edges.sort(key=lambda e: (e["start"][2] + e["end"][2]) * 0.5)
    return dict(schema_version=1, input_sha256=input_digest, model=config["model"],
                anchor=config["anchor"], width=w, height=h, stroke_width=config["stroke_width"], title=config["title"],
                camera=dict(toward=config["toward"], right=config["right"], up=config["vertical"], scale=scale),
                points=points, edges=edges, breaks=breaks)


def fmt(value):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError("Non-finite SVG coordinate")
    label = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if label == "-0" else label


def quoted(value):
    return quoteattr(safe_text(value))


def arrow(edge, width, number, color_text, attribute):
    p, q = edge["start"], edge["end"]
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy)
    if length < width * 2:
        return ""
    dx, dy = dx / length, dy / length
    x, y = q[:2]
    aj = [x - width * 2.7 * dx, y - width * 2.7 * dy]
    points = [(x, y), (aj[0] + width * dy, aj[1] - width * dx),
              (aj[0] - width * dy, aj[1] + width * dx)]
    triangle = " ".join(f"{number(x)},{number(y)}" for x, y in points)
    return (f'<polygon points="{triangle}" fill="{color_text(edge["target_color"])}"'
            f' data-direction={attribute(edge["target"])}/>')


def svg(scene):
    w, h, stroke = scene["width"], scene["height"], scene["stroke_width"]
    number = lru_cache(maxsize=8192)(fmt)
    color_text = lru_cache(maxsize=512)(paint)
    attribute = lru_cache(maxsize=4096)(quoted)
    width, height = number(w), number(h)
    radius = number(stroke * 0.62)

    def line(edge, p, q, color, part):
        return (f'<line x1="{number(p[0])}" y1="{number(p[1])}" x2="{number(q[0])}" y2="{number(q[1])}"'
                f' stroke="{color_text(color)}" data-source={attribute(edge["source"])}'
                f' data-target={attribute(edge["target"])} data-part="{part}"/>')

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"'
        f' viewBox="0 0 {width} {height}" role="img">',
        f'<title>{escape(safe_text(scene["title"]))}</title>',
        '<rect width="100%" height="100%" fill="#fbf8ee"/>',
        f'<g stroke-width="{number(stroke)}" stroke-linecap="round">',
    ]
    for edge in scene["edges"]:
        a, b = edge["start"], edge["end"]
        x, y = edge["source_color"], edge["target_color"]
        if x == y:
            parts.append(line(edge, a, b, x, 0))
        else:
            mid = tuple((p + q) / 2 for p, q in zip(a, b))
            parts.append(line(edge, a, mid, x, 1))
            parts.append(line(edge, mid, b, y, 2))
    parts.append("</g>")
    for point in scene["points"]:
        x, y, _ = point["screen"]
        parts.append(f'<circle cx="{number(x)}" cy="{number(y)}" r="{radius}"'
                     f' fill="{color_text(point["color"])}" data-residue={attribute(point["id"])}/>')
    for edge in scene["edges"]:
        if edge["terminal"]:
            marker = arrow(edge, stroke, number, color_text, attribute)
            if marker:
                parts.append(marker)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def scene_for(data, raw_config):
    config = settings(raw_config)
    return geometry(read_anchors(data.decode("ascii"), config), config, sha256(data).hexdigest())


def write(path, value):
    if path is None:
        print(value, end="")
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".drawna.", delete=False) as file:
        scratch = Path(file.name)
        try:
            file.write(value.encode("utf-8"))
            file.flush()
            os.link(scratch, path)
        finally:
            scratch.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("render", "scene"):
        sub = commands.add_parser(name)
        sub.add_argument("pdb", type=Path)
        sub.add_argument("camera", type=Path)
        sub.add_argument("--output", type=Path)
    export = commands.add_parser("export")
    export.add_argument("scene", type=Path)
    export.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            doc = json.loads(args.scene.read_text())
        else:
            doc = scene_for(args.pdb.read_bytes(), json.loads(args.camera.read_text()))
        value = json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n" if args.command == "scene" else svg(doc)
        write(args.output, value)
    except (ValueError, KeyError, TypeError, IndexError, OSError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
