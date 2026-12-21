import io
import json
from concurrent.futures import ThreadPoolExecutor
import tempfile
import unittest
from pathlib import Path

import numpy as np
from Bio.SVDSuperimposer import SVDSuperimposer

from rna3d_dp.cli import main, write_profile
from rna3d_dp.coordinates import coordinate_pairs
from rna3d_dp.profile import AtomPairs, rows


def independent_row(anchor, pairs):
    """BioPython's independent rotation and explicit scalar distances."""
    fit = SVDSuperimposer()
    fit.set(anchor.reference, anchor.model)
    fit.run()
    rotation, shift = fit.get_rotran()
    answer = []
    for pair in pairs:
        values = [float(np.linalg.norm(x @ rotation + shift - y))
                  for x, y in zip(pair.model, pair.reference)]
        answer.append(sum(values) / len(values) if values else None)
    return answer, float(fit.get_rms())


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tetrahedron = np.array([[0, 0, 0], [1, .2, 0], [0, 2, .1], [.1, 0, 3]])
        self.rotate = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])

    def test_hand_calculated_direction(self):
        a = self.tetrahedron
        b = a + [6, 0, 0]
        c = [[0, 0, 1]]
        pairs = [AtomPairs(a, a), AtomPairs(b + [3, 0, 0], b), AtomPairs(c, c), AtomPairs([], [])]
        actual = list(rows(pairs))
        np.testing.assert_allclose(actual[0][0][:3], [0, 3, 0], atol=1e-12)
        np.testing.assert_allclose(actual[1][0][:3], [3, 0, 3], atol=1e-12)
        self.assertIsNone(actual[0][0][3])
        self.assertEqual(actual[2:], [([None] * 4, None)] * 2)

    def test_kabsch_matches_independent_biopython(self):
        rng = np.random.default_rng(129)
        model = [rng.normal(size=(n, 3)) for n in [13, 5, 0, 4, 4, 7, 10]]
        ref = [v @ self.rotate + [20, -10, 3] + rng.normal(scale=.2, size=v.shape) for v in model]
        pairs = [AtomPairs(a, b) for a, b in zip(model, ref)]
        values = list(rows(pairs))
        for (observed, rms), anchor in zip(values, pairs):
            if not len(anchor.model):
                self.assertTrue(all(value is None for value in observed))
                continue
            expected, expected_rms = independent_row(anchor, pairs)
            for actual, want in zip(observed, expected):
                if want is None:
                    self.assertIsNone(actual)
                else:
                    self.assertAlmostEqual(actual, want, places=11)
            self.assertAlmostEqual(rms, expected_rms, places=11)
        self.assertNotAlmostEqual(values[0][0][1], values[1][0][0], places=5)

    def test_rigid_transform_and_degenerate_anchor(self):
        points = self.tetrahedron
        moved = points @ self.rotate + [10, 22, -3]
        line = [[0, 0, 0], [1, 0, 0], [2, 0, 0]]
        pairs = [AtomPairs(points, moved), AtomPairs(line, line)]
        (first, _), (second, rms) = rows(pairs)
        self.assertAlmostEqual(first[0], 0, places=12)
        self.assertEqual(second, [None, None])
        self.assertIsNone(rms)

    def test_summary_counts_and_missing(self):
        pairs = [AtomPairs(self.tetrahedron, self.tetrahedron), AtomPairs([], [])]
        results = []
        for full in [True, False]:
            stream = io.StringIO()
            write_profile(stream, pairs, {}, full=full)
            results.append(json.loads(stream.getvalue()))
        full, summary = results
        self.assertEqual(full["matrix"][1], [None, None])
        self.assertIsNone(full["matrix"][0][1])
        self.assertEqual(summary, {**full, "matrix": None})
        self.assertEqual(summary["atom_count"], [4, 0])
        self.assertEqual(summary["valid_anchor"], [True, False])

    def test_cli_keeps_existing_output_on_bad_input(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(__file__).resolve().parents[1] / "examples" / "anchors.pdb"
            result = Path(folder) / "result.json"
            self.assertEqual(main([str(fixture), str(fixture), "-o", str(result)]), 0)
            before = result.read_bytes()
            self.assertEqual(main([str(fixture), str(fixture), "--model-model", "2", "-o", str(result)]), 1)
            self.assertEqual(result.read_bytes(), before)
            self.assertEqual(sorted(Path(folder).iterdir()), [result])
            self.assertEqual(main([str(fixture), str(fixture), "-o", str(fixture)]), 1)

    def test_modified_nucleotide_and_insertion_are_preserved(self):
        fixture = Path(__file__).resolve().parents[1] / "examples" / "anchors.pdb"
        with tempfile.TemporaryDirectory() as folder:
            modified = Path(folder) / "modified.pdb"
            text = []
            for line in fixture.read_text().splitlines():
                if line.startswith("ATOM") and line[22:26].strip() == "2":
                    line = "HETATM" + line[6:17] + "2MG" + line[20:26] + "A" + line[27:]
                text.append(line)
            modified.write_text("\n".join(text) + "\n")
            paired, ids = coordinate_pairs(modified, modified)
            self.assertEqual(len(paired), 2)
            self.assertEqual(ids[1]["reference_base"], "2MG")
            self.assertEqual(ids[1]["reference"], ("A", 2, "A"))

    def test_repeated_parallel_reports_do_not_change(self):
        a = self.tetrahedron
        pairs = [AtomPairs(a, a), AtomPairs(a + [2, 0, 0], a)]

        def evaluate(_):
            stream = io.StringIO()
            write_profile(stream, pairs, {}, full=True)
            return stream.getvalue()

        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(evaluate, range(100)))
        self.assertEqual(len(set(reports)), 1)


if __name__ == "__main__":
    unittest.main()
