from copy import deepcopy
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import rna3d_rnasearch as layout


def example():
    return json.loads((Path(__file__).parents[1] / "examples/crowded-pseudoknot.json").read_text())


def intersect(points, edge, other):
    # Independent parametrization uses exact rational intersections.
    (x1, y1), (x2, y2) = (points[i] for i in edge)
    (x3, y3), (x4, y4) = (points[i] for i in other)
    a, b, c, d = x2 - x1, y2 - y1, x4 - x3, y4 - y3
    den = a * d - b * c
    if not den:
        return False
    u = Fraction((x3 - x1) * d - (y3 - y1) * c, den)
    v = Fraction((x3 - x1) * b - (y3 - y1) * a, den)
    return 0 < u < 1 and 0 < v < 1


class LayoutTest(unittest.TestCase):
    def test_local_move_resolves_overlap_and_crossing(self):
        doc = example()
        saved = deepcopy(doc)
        result = layout.layout(doc)
        self.assertEqual(saved, doc)
        self.assertEqual(result["edges"], doc["edges"])
        self.assertEqual(result["canvas"], doc["canvas"])
        self.assertEqual(result["rnasearch_layout"]["before"], {"overlaps": 1, "crossings": 1})
        self.assertEqual(result["rnasearch_layout"]["after"], {"overlaps": 0, "crossings": 0})
        self.assertEqual(result["residues"][1:], doc["residues"][1:])
        self.assertEqual(len(result["rnasearch_layout"]["moves"]), 1)
        self.assertEqual(layout.layout(doc), result)
        replay = layout.layout(result)
        self.assertEqual(replay["residues"], result["residues"])
        self.assertEqual(replay["rnasearch_layout"]["history"],
                         [{k: v for k, v in result["rnasearch_layout"].items() if k != "history"}])

    def test_empty_edges_and_position_generation(self):
        doc = example()
        doc["edges"] = []
        doc["canvas"].update(width=42, height=100)
        for node in doc["residues"]:
            for field in ("locked", "x", "y"):
                node.pop(field, None)
        result = layout.layout(doc)
        self.assertEqual(result["rnasearch_layout"]["before"], {"crossings": 0, "overlaps": 0})
        self.assertEqual(result["edges"], [])
        self.assertTrue(all(layout.Drawing(result).inside(i, p) for i, p in enumerate(layout.Drawing(result).positions)))
        self.assertGreater(result["residues"][4]["y"], result["residues"][0]["y"])

    def test_zero_search_budget_and_locked_positions(self):
        doc = example()
        a = layout.layout(doc, passes=0)
        b = layout.layout(doc, max_moves=0)
        for result in (a, b):
            self.assertEqual(result["residues"], doc["residues"])
            self.assertEqual(result["rnasearch_layout"]["before"], result["rnasearch_layout"]["after"])
        for node in doc["residues"]:
            node["locked"] = True
        self.assertEqual(layout.layout(doc)["residues"], doc["residues"])

    def test_crossing_counts_against_independent_rational_oracle(self):
        rng = random.Random(191)
        for _ in range(35):
            points = [(rng.randrange(12), rng.randrange(12)) for _ in range(20)]
            edges = rng.sample(list(combinations(range(len(points)), 2)), 25)
            expected = sum(intersect(points, a, b) for a, b in combinations(edges, 2))
            self.assertEqual(layout.count_crossings(points, edges), expected)
        self.assertEqual(layout.count_crossings([(0, 0), (4, 0), (2, 0), (5, 0)], [(0, 1), (2, 3)]), 0)

    def test_overlap_touching_and_layout_gate(self):
        self.assertEqual(layout.count_overlaps([(0, 0), (3, 0), (3, 0)], [(1.5, 1)] * 3), 1)
        doc = example()
        doc["edges"].append({"id": "parallel-record", "kind": "pair", "source": "A:2", "target": "A:4"})
        result = layout.layout(doc)
        self.assertEqual(result["edges"], doc["edges"])
        self.assertEqual(result["rnasearch_layout"]["before"]["crossings"], 2)
        self.assertEqual(result["rnasearch_layout"]["after"]["crossings"], 0)

    def test_overlap_counts_against_independent_box_intersection(self):
        rng = random.Random(41)
        for _ in range(40):
            positions = [(rng.randrange(20), rng.randrange(20)) for _ in range(34)]
            sizes = [(rng.randrange(1, 5) / 2, rng.randrange(1, 5) / 2) for _ in positions]
            boxes = [(x-w, x+w, y-h, y+h) for (x, y), (w, h) in zip(positions, sizes)]
            intersections = sum(
                min(a[1], b[1]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[2], b[2])
                for a, b in combinations(boxes, 2)
            )
            self.assertEqual(layout.count_overlaps(positions, sizes), intersections)

    def test_invalid_metadata_and_bounds(self):
        for updates in ({"width": 5}, {"height": float("inf")}, {"font_size": 0}):
            doc = example()
            doc["canvas"].update(updates)
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                layout.layout(doc)
        doc = example()
        doc["edges"][0]["target"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown residue"):
            layout.layout(doc)
        doc = example()
        doc["residues"][0]["id"] = doc["residues"][1]["id"]
        with self.assertRaisesRegex(ValueError, "Duplicate residue"):
            layout.layout(doc)

    def test_cli_atomic_output_retry(self):
        cli = [sys.executable, "-B", layout.__file__]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_path, result_path = root / "draw input.json", root / "draw output.json"
            input_path.write_text("{")
            args = [*cli, input_path, "--output", result_path]
            bad = subprocess.run(args, capture_output=True, timeout=30)
            self.assertEqual(bad.returncode, 1)
            self.assertFalse(result_path.exists())
            content = json.dumps(example())
            input_path.write_text(content)
            subprocess.run(args, capture_output=True, timeout=30, check=True)
            saved = result_path.read_bytes()
            denied = subprocess.run(args, capture_output=True, timeout=30)
            self.assertEqual(denied.returncode, 1)
            self.assertEqual(saved, result_path.read_bytes())
            self.assertEqual(content, input_path.read_text())
            self.assertFalse(list(root.glob(".rnasearch.*")))


if __name__ == "__main__":
    unittest.main()
