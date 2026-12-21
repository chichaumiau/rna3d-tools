from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from prepare_exports import grouped_helices, prepare, read_secondary


def atom(serial, name, residue, position, *, insertion=" ", alt=" "):
    return (f"ATOM  {serial:5d} {name:^4s}{alt}{residue:>3s} A{position:4d}{insertion}   "
            f"{1.25:8.3f}{2.50:8.3f}{3.75:8.3f}  1.00 10.00\n")


class PrepareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bpseq = self.root / "example.bpseq"
        self.bpseq.write_text("# previously observed pair\n1 A 2\n2 U 1\n")
        self.pdb = self.root / "example.pdb"
        self.pdb.write_text(atom(1, "OP1", "A", 7) + atom(2, "P", "U", 7, insertion="A"))
        self.output = self.root / "prepared"

    def test_keeps_insertion_code_atom_alias_and_exact_pair(self):
        before = self.pdb.read_bytes()
        record = prepare(self.bpseq, "bpseq", self.pdb, "A", None, self.output)
        self.assertEqual(self.pdb.read_bytes(), before)
        self.assertEqual(record["pairs"], [(1, 2)])
        self.assertEqual(record["source_residue_labels"], ["7", "7A"])
        self.assertFalse(record["native_project"])
        self.assertEqual(record["source_sha256"]["coordinates"]["sha256"], sha256(before).hexdigest())
        [tertiary] = (self.output / "TertiaryStructures").glob("*.rnaml")
        bases = ET.parse(tertiary).findall(".//base")
        self.assertEqual([base.get("base-id") for base in bases], ["7", "7A"])
        self.assertEqual(bases[0].find("atom").get("type"), "O1P")
        self.assertEqual(bases[0].find("atom").get("x"), "1.250")
        with self.assertRaisesRegex(ValueError, "Output already exists"):
            prepare(self.bpseq, "bpseq", self.pdb, "A", None, self.output)

    def test_ct_and_bpseq_equivalence(self):
        ct = self.root / "example.ct"
        ct.write_text("2 previously observed pair\n1 A 0 2 2 1\n2 U 1 0 1 2\n")
        self.assertEqual(read_secondary(ct, "ct"), read_secondary(self.bpseq, "bpseq"))

    def test_rejects_non_reciprocal_pair(self):
        self.bpseq.write_text("1 A 2\n2 U 0\n")
        with self.assertRaisesRegex(ValueError, "non-reciprocal"):
            prepare(self.bpseq, "bpseq", self.pdb, "A", None, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_sequence_mismatch(self):
        self.bpseq.write_text("1 A 2\n2 G 1\n")
        with self.assertRaisesRegex(ValueError, "selected deposited chain differ"):
            prepare(self.bpseq, "bpseq", self.pdb, "A", None, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_ambiguous_alternate_or_unrepresentable_atom(self):
        for candidate, error in [(atom(1, "P", "A", 7, alt="B"), "Alternate location"),
                                 (atom(1, "H9", "A", 7), "cannot represent atom")]:
            self.pdb.write_text(candidate + atom(2, "P", "U", 8))
            with self.assertRaisesRegex(ValueError, error):
                prepare(self.bpseq, "bpseq", self.pdb, "A", None, self.output)
            self.assertFalse(self.output.exists())

    def test_marks_crossing_pair_and_retains_both(self):
        self.assertEqual(grouped_helices([(1, 6), (2, 5), (3, 7)]),
                         [(1, 6, 2, False), (3, 7, 1, True)])

    def test_duplicate_filenames_have_separate_provenance_roles(self):
        secondary = self.root / "secondary" / "coordinates.pdb"
        secondary.parent.mkdir()
        secondary.write_bytes(self.bpseq.read_bytes())
        pdb = self.root / "coordinates.pdb"
        pdb.write_bytes(self.pdb.read_bytes())
        record = prepare(secondary, "bpseq", pdb, "A", None, self.output)
        self.assertEqual(record["schema"], "rna3d.assemble-migration/1.0.0")
        for key, path in (("secondary", secondary), ("coordinates", pdb)):
            self.assertEqual(record["source_sha256"][key], {
                "filename": "coordinates.pdb", "sha256": sha256(path.read_bytes()).hexdigest(),
            })

    def test_pseudoknot_detection_matches_pairwise_comparison(self):
        from random import Random

        random = Random(4213)
        for count in range(2, 32):
            indices = list(range(1, 2 * count + 1))
            random.shuffle(indices)
            pairs = sorted(tuple(sorted(indices[i:i + 2])) for i in range(0, len(indices), 2))
            previous = []
            for first, last, _, crossing in grouped_helices(pairs):
                self.assertEqual(crossing, any(a < first < b < last for a, b in previous))
                previous.append((first, last))


if __name__ == "__main__":
    unittest.main()
