from io import StringIO
import json
from math import pi, sqrt
from pathlib import Path
import unittest

from idi import (Base, ReferenceMatrix, compare_observed, compare_pairs, isodiscrepancy,
                 lookup_references, pair_geometry, read_bases, table3_class)


EXAMPLES = Path(__file__).resolve().parent / "examples"


class IsodiscrepancyTests(unittest.TestCase):
    def test_identical_geometry(self):
        self.assertEqual(isodiscrepancy(0, (0, 0), (0, 0)), 0)

    def test_direction_and_quadratic_terms(self):
        expected = sqrt(9 + (16 + 36) / 2 + 2 * (1 + 4))
        self.assertAlmostEqual(isodiscrepancy(3, (4, 6), (1, -2)), expected)
        self.assertAlmostEqual(isodiscrepancy(-3, (6, 4), (2, -1)), expected)

    def test_flipped_bases(self):
        self.assertAlmostEqual(isodiscrepancy(0, (0, 0), flipped=True), 3 * pi)

    def test_invalid_geometry_fails(self):
        with self.assertRaisesRegex(ValueError, "Projected shifts"):
            isodiscrepancy(0, (float('nan'), 3), (0, 0))
        with self.assertRaisesRegex(ValueError, "principal rotations"):
            isodiscrepancy(0, (0, 0), (180, 0))
        with self.assertRaisesRegex(ValueError, "angles are required"):
            isodiscrepancy(0, (0, 0))

    def test_table_three_probes(self):
        table = ReferenceMatrix(StringIO(
            "family\tfirst_exemplar\tsecond_exemplar\tidi_angstrom\n"
            "cWW\tAU/cWW\tGC/cWW\t0.21\n"
            "cWW\tCC/cWw\tUU/cwW\t2.37\n"
            "cWW\tCC/cWw\tCC/cwW\t3.02\n"
        ))
        self.assertEqual(table.lookup("cWW", "GC/cWW", "AU/cWW"), 0.21)
        self.assertEqual(table.lookup("cWW", "CC/cWw", "UU/cwW"), 2.37)
        self.assertEqual(table.lookup("cWW", "CC/cwW", "CC/cWw"), 3.02)
        self.assertIsNone(table.lookup("cWW", "CC/cWw", "UU/cWw"))

    def test_coordinate_geometry_is_invariant_under_common_rigid_transform(self):
        a = Base((1, 0, 0), (0, 0, 0), (0, 1, 0))
        b = Base((4, 3, 0), (4, 2, 0), (3, 2, 0))

        def transform(point):
            x, y, z = point
            return (2 - y, x + 11, z - 5)

        def move(base):
            return Base(transform(base.sugar), transform(base.nitrogen), transform(base.wc_landmark))

        self.assertAlmostEqual(compare_pairs(pair_geometry(a, b), pair_geometry(move(a), move(b))), 0)

    def test_coordinate_normal_flip_uses_paper_penalty(self):
        a = Base((1, 0, 0), (0, 0, 0), (0, 1, 0))
        b = Base((4, 3, 0), (4, 2, 0), (3, 2, 0))
        b_flipped = Base(b.sugar, b.nitrogen, (5, 2, 0))
        matched = pair_geometry(a, b)
        flipped = pair_geometry(a, b_flipped)
        self.assertGreaterEqual(compare_pairs(matched, flipped), 3 * pi)
        self.assertAlmostEqual(compare_pairs(matched, flipped), compare_pairs(flipped, matched))

    def test_observed_1ehz_pairs_preserve_order_and_orientation(self):
        requests = json.loads((EXAMPLES / "1ehz-requests.json").read_text())
        with (EXAMPLES / "1ehz-selected.pdb").open() as stream:
            residues = read_bases(stream)
        result = compare_observed(residues, requests)
        self.assertEqual(len(result), 4)
        self.assertAlmostEqual(result[0], 0.6030655395341306, places=11)
        self.assertAlmostEqual(result[1], 1.3083470866178037, places=11)
        self.assertAlmostEqual(result[2], 9.64998736687269, places=11)
        self.assertAlmostEqual(result[0], result[3], places=11)
        with self.assertRaisesRegex(ValueError, "Canonical RNA residue unavailable"):
            compare_observed(residues, [("A:1", "A:72", "B:3", "A:70")])

    def test_reference_files_keep_unobserved_pairs_missing(self):
        requests = json.loads((EXAMPLES / "table3-requests.json").read_text())
        with (EXAMPLES / "stombaugh2009-table3-cww.tsv").open() as stream:
            self.assertEqual(lookup_references(stream, requests), [0.21, 2.37, 3.02, 4.31])
        with (EXAMPLES / "stombaugh2009-table3-cww.tsv").open() as stream:
            matrix = ReferenceMatrix(stream)
        self.assertEqual(matrix.lookup("cWW", "AA/cWw", "AA/cwW"), 4.52)
        self.assertEqual(matrix.lookup("cWW", "AA/cwW", "AA/cWw"), 4.52)
        self.assertEqual(matrix.lookup("cWW", "AG/cWW", "GA/cWW"), 0.33)
        self.assertIsNone(matrix.lookup("tWW", "GC/cWW", "AU/cWW"))

    def test_table_thresholds_include_exact_boundaries(self):
        values = [None, 0, 2.0, 2.00001, 3.3, 3.30001, 5.0, 5.00001]
        self.assertEqual([table3_class(x) for x in values],
                         [None, "isosteric", "isosteric", "near-isosteric", "near-isosteric",
                          "non-isosteric", "non-isosteric", "very-different"])


if __name__ == "__main__":
    unittest.main()
