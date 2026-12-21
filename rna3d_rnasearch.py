"""Improve the geometry of fixed 2D annotations without changing the graph."""

import argparse
from collections import defaultdict
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import tempfile


def number(value, name):
    if type(value) not in (int, float) or abs(value) > 100000 or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number with magnitude at most 100000")
    return float(value)


def identifiers(records, name):
    if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
        raise ValueError(f"{name} must be an array of objects")
    ids = []
    for row in records:
        key = row.get("id")
        if not isinstance(key, str) or not key:
            raise ValueError(f"{name} IDs must be nonempty strings")
        ids.append(key)
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate {name} ID")
    return ids


class Drawing:
    """Validated geometry, with original records available to the caller."""

    def __init__(self, document):
        self.canvas = document["canvas"]
        self.width = number(self.canvas["width"], "canvas width")
        self.height = number(self.canvas["height"], "canvas height")
        self.font = number(self.canvas["font_size"], "font size")
        self.margin = number(self.canvas.get("margin", 0), "margin")
        if self.font <= 0 or self.margin < 0 or 2 * self.margin >= min(self.width, self.height):
            raise ValueError("Canvas, margin and font size leave no valid drawing area")
        self.residues = document["residues"]
        self.ids = identifiers(self.residues, "residue")
        if not self.ids:
            raise ValueError("At least one residue is required")
        idx = {key: i for i, key in enumerate(self.ids)}
        self.half_sizes = []
        self.locked = []
        provided = []
        for row in self.residues:
            label = row.get("label")
            if not isinstance(label, str) or not label or any(c in label for c in "\r\n\t"):
                raise ValueError("Labels must be nonempty single-line text")
            self.half_sizes.append((len(label) * self.font * 0.3, self.font * 0.5))
            locked = row.get("locked", False)
            if type(locked) is not bool:
                raise ValueError("locked must be a boolean")
            self.locked.append(locked)
            if ("x" in row) != ("y" in row):
                raise ValueError("Supply both x and y for a residue")
            provided.append((number(row["x"], "x"), number(row["y"], "y")) if "x" in row else None)
        if any(p is None for p in provided):
            if any(p is not None for p in provided) or any(self.locked):
                raise ValueError("Supply all initial positions when any are given or locked")
            self.positions = self.initial_grid()
        else:
            self.positions = provided
        for i, point in enumerate(self.positions):
            if not self.inside(i, point):
                raise ValueError(f"Residue {self.ids[i]!r} falls outside the canvas")
        edges = document["edges"]
        identifiers(edges, "edge")
        self.edges = []
        self.incident = defaultdict(list)
        for edge in edges:
            if not isinstance(edge.get("kind"), str) or not edge["kind"]:
                raise ValueError("Each edge requires a kind")
            try:
                a, b = idx[edge["source"]], idx[edge["target"]]
            except (KeyError, TypeError) as exc:
                raise ValueError("An edge cites an unknown residue") from exc
            if a == b:
                raise ValueError("An edge must join distinct residues")
            n = len(self.edges)
            self.edges.append((a, b))
            self.incident[a].append(n)
            self.incident[b].append(n)

    def inside(self, index, point):
        x, y = point
        hw, hh = self.half_sizes[index]
        return (self.margin + hw <= x <= self.width - self.margin - hw
                and self.margin + hh <= y <= self.height - self.margin - hh)

    def initial_grid(self):
        w = max(2 * s[0] for s in self.half_sizes)
        stride = max(w, self.font) * 1.4
        width = self.width - 2 * self.margin
        cols = 1 + int((width - w) // stride)
        if cols <= 0:
            raise ValueError("Canvas is too narrow for the first label")
        points = []
        for i in range(len(self.ids)):
            y, x = divmod(i, cols)
            if y % 2:
                x = cols - 1 - x
            points.append((self.margin + w / 2 + stride * x,
                           self.margin + self.font / 2 + stride * y))
        return points


def labels_overlap(positions, sizes, a, b):
    p, q = positions[a], positions[b]
    x, y = sizes[a]
    u, v = sizes[b]
    return abs(p[0] - q[0]) < x + u and abs(p[1] - q[1]) < y + v


def count_overlaps(positions, sizes):
    order = sorted(range(len(positions)), key=lambda i: positions[i][0])
    widest = max((s[0] for s in sizes), default=0)
    count = 0
    for rank, a in enumerate(order):
        x = positions[a][0]
        # Conservative bound on horizontal distance, using the same center
        # differences as the exact overlap test at touching boundaries.
        cutoff = sizes[a][0] + widest
        for j in range(rank + 1, len(order)):
            b = order[j]
            if positions[b][0] - x >= cutoff:
                break
            count += labels_overlap(positions, sizes, a, b)
    return count


def area(p, q, r):
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def opposite(a, b):
    return a < 0 < b or b < 0 < a


def segments_cross(positions, first, second):
    a, b = first
    c, d = second
    if a == c or a == d or b == c or b == d:
        return False
    p, q, r, s = positions[a], positions[b], positions[c], positions[d]
    if any(max(p[k], q[k]) < min(r[k], s[k]) or max(r[k], s[k]) < min(p[k], q[k])
           for k in (0, 1)):
        return False
    return opposite(area(p, q, r), area(p, q, s)) and opposite(area(r, s, p), area(r, s, q))


def count_crossings(positions, edges):
    bounds = []
    for edge in edges:
        a, b = (positions[i] for i in edge)
        bounds.append((min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), edge))
    bounds.sort(key=lambda item: item[0])
    active = []
    count = 0
    for item in bounds:
        left, _, bottom, top, edge = item
        retained = []
        for previous in active:
            _, right, ylo, yhi, other = previous
            if right < left:
                continue
            retained.append(previous)
            if yhi >= bottom and ylo <= top:
                count += segments_cross(positions, edge, other)
        retained.append(item)
        active = retained
    return count


def quality(drawing):
    return dict(overlaps=count_overlaps(drawing.positions, drawing.half_sizes),
                crossings=count_crossings(drawing.positions, drawing.edges))


def overlap_at(drawing, i):
    return sum(labels_overlap(drawing.positions, drawing.half_sizes, i, j)
               for j in range(len(drawing.positions)) if i != j)


def crossings_at(drawing, i):
    changed = drawing.incident.get(i, ())
    # Edges incident to this same center are excluded by segments_cross.
    return sum(segments_cross(drawing.positions, drawing.edges[k], edge)
               for k in changed for edge in drawing.edges)


def reduce_collisions(drawing, passes, max_moves):
    moves = []
    directions = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))
    step = drawing.font * 1.15
    for _ in range(passes):
        previous_count = len(moves)
        for i, old in enumerate(drawing.positions):
            if len(moves) >= max_moves:
                return moves
            if drawing.locked[i]:
                continue
            overlap = overlap_at(drawing, i)
            # The search rearranges crowded labels. The crossing gate only
            # accepts a move if the count of properly crossing edges is preserved or lower.
            if not overlap:
                continue
            crossing = crossings_at(drawing, i)
            for ring in (1, 2, 3):
                for dx, dy in directions:
                    point = old[0] + step * ring * dx, old[1] + step * ring * dy
                    if not drawing.inside(i, point):
                        continue
                    drawing.positions[i] = point
                    new_overlap = overlap_at(drawing, i)
                    if new_overlap < overlap and crossings_at(drawing, i) <= crossing:
                        moves.append(dict(id=drawing.ids[i], before=old, after=point))
                        break
                    drawing.positions[i] = old
                else:
                    continue
                break
        if len(moves) == previous_count:
            break
    return moves


def layout(document, passes=3, max_moves=1000):
    if type(passes) is not int or not 0 <= passes <= 20:
        raise ValueError("passes must be an integer from 0 to 20")
    if type(max_moves) is not int or not 0 <= max_moves <= 10000:
        raise ValueError("max_moves must be an integer from 0 to 10000")
    drawing = Drawing(document)
    initial = {key: point for key, point in zip(drawing.ids, drawing.positions)}
    before = quality(drawing)
    moves = reduce_collisions(drawing, passes, max_moves)
    after = quality(drawing)
    if after["crossings"] > before["crossings"] or after["overlaps"] > before["overlaps"]:
        raise RuntimeError("Collision search failed the quality gate")
    output = deepcopy(document)
    for row, (x, y) in zip(output["residues"], drawing.positions):
        row["x"], row["y"] = x, y
    previous = output.get("rnasearch_layout", {})
    if not isinstance(previous, dict):
        raise ValueError("Previous layout must be an object")
    tree = previous.get("history", [])
    if not isinstance(tree, list):
        raise ValueError("Layout history must be a list")
    if previous:
        tree.append({k: v for k, v in previous.items() if k != "history"})
    output["rnasearch_layout"] = dict(initial_positions=initial, before=before, after=after,
                                      moves=moves, history=tree)
    return output


def publish(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".rnasearch.", delete=False) as f:
        stage = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.link(stage, path)
        finally:
            stage.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--passes", type=int, default=3)
    parser.add_argument("--max-moves", type=int, default=1000)
    parser.add_argument("--metrics", action="store_true")
    args = parser.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text())
        result = quality(Drawing(doc)) if args.metrics else layout(doc, args.passes, args.max_moves)
        payload = json.dumps(result, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            publish(args.output, payload.encode("utf-8"))
        else:
            print(payload, end="")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
