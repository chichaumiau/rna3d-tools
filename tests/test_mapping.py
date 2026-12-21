from copy import deepcopy
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import rna3d_s2s as s2s


def fixture():
    return """data_fixture
_entity_poly.entity_id 1
_entity_poly.type polyribonucleotide
_entity_poly.pdbx_seq_one_letter_code_can ACGU
loop_
_pdbx_poly_seq_scheme.asym_id
_pdbx_poly_seq_scheme.entity_id
_pdbx_poly_seq_scheme.seq_id
_pdbx_poly_seq_scheme.mon_id
_pdbx_poly_seq_scheme.pdb_strand_id
_pdbx_poly_seq_scheme.auth_seq_num
_pdbx_poly_seq_scheme.pdb_ins_code
L 1 1 A LONG 5 .
L 1 2 C LONG 5 B
L 1 3 G LONG ? .
L 1 4 PSU LONG 7 .
loop_
_atom_site.pdbx_PDB_model_num
_atom_site.label_asym_id
_atom_site.label_seq_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.label_comp_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.occupancy
1 L 1 LONG 5 . A 1 2 3 1
1 L 2 LONG 5 B C 1 2 3 1
1 L 3 LONG 6 . G 1 2 3 0
1 L 4 LONG 7 . PSU 1 2 3 1
2 L 1 LONG 5 . A 1 2 3 1
2 L 3 LONG 6 . G 1 2 3 1
2 L 4 LONG 7 . PSU 1 2 3 0
"""


class MappingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cif = self.root / "deposited structure.cif"
        self.cif.write_text(fixture())
        self.msa = self.root / "aligned fasta.fa"
        self.msa.write_text(">target/13-16 source annotation\nA-CG.U\n>relative\nAGCG-U\n")

    def test_gaps_observation_and_round_trip(self):
        report = s2s.map_report(self.msa, self.cif, "fasta", "target/13-16", "LONG")
        rows = report["columns"]
        self.assertEqual([row["status"] for row in rows],
                         ["observed", "gap", "observed", "unresolved", "gap", "observed"])
        self.assertEqual([row["target_index"] for row in rows], [13, None, 14, 15, None, 16])
        self.assertEqual(rows[2]["residue"]["insertion"], "B")
        self.assertEqual(rows[5]["residue"]["observed_components"], ["PSU"])
        self.assertEqual(rows[3]["residue"]["label_seq_id"], 3)
        self.assertIsNone(rows[3]["residue"]["auth_seq_id"])
        index = s2s.MappingIndex(report)
        self.assertIsNone(index.reverse(1, "LONG", 6))
        self.assertIsNone(index.reverse(1, "L", 5))
        for expected in (1, 3, 6):
            residue = index.column(expected)["residue"]
            self.assertEqual(index.reverse(1, "LONG", residue["auth_seq_id"], residue["insertion"]), expected)
        with self.assertRaises(ValueError):
            index.column(-1)
        report["columns"][0]["residue"]["auth_seq_id"] = "100"
        self.assertEqual(index.reverse(1, "LONG", 5), 1)
        self.assertEqual(index.column(1)["residue"]["auth_seq_id"], "5")

    def test_model_and_author_chain_identity(self):
        residues = s2s.structure_read(fixture(), "LONG", 2)[1]
        self.assertEqual([r["observed"] for r in residues], [True, False, True, False])
        self.assertEqual(residues[2]["auth_seq_id"], "6")
        with self.assertRaisesRegex(ValueError, "Expected one polymer"):
            s2s.structure_read(fixture(), "MISSING", 1)
        with self.assertRaisesRegex(ValueError, "does not exist"):
            s2s.structure_read(fixture(), "LONG", 123)

    def test_stockholm_reverse_coordinates(self):
        stock = "# STOCKHOLM 1.0\nseq/10-7 A.CGU\nother AUCGU\n//\n"
        self.msa.write_text(stock)
        report = s2s.map_report(self.msa, self.cif, "stockholm", "seq/10-7", "LONG")
        self.assertEqual(report["target_step"], -1)
        self.assertEqual([row["target_index"] for row in report["columns"]], [10, None, 9, 8, 7])
        partial = s2s.map_report(self.msa, self.cif, "stockholm", "seq/10-7", "LONG", explicit={
            "pairs": [{"target_index": 9, "label_seq_id": 2}, {"target_index": 8, "label_seq_id": 3}]})
        self.assertEqual(partial["columns"][0]["status"], "unmapped")
        self.assertEqual(partial["columns"][2]["status"], "observed")
        self.assertEqual(partial["columns"][3]["status"], "unresolved")
        self.assertIsNotNone(partial["explicit_mapping_sha256"])

    def test_ambiguity_evidence_and_explicit_selection(self):
        with self.assertRaises(s2s.AmbiguousMapping) as err:
            s2s.pairs_for("ACA", "ACAA", 42)
        self.assertEqual(err.exception.first[-1], {"target_index": 44, "label_seq_id": 3})
        self.assertEqual(err.exception.last[-1], {"target_index": 44, "label_seq_id": 4})
        explicit = {"pairs": [{"target_index": 44, "label_seq_id": 4}]}
        self.assertEqual(s2s.pairs_for("ACA", "ACAA", 42, explicit), ([(2, 3)], "explicit"))
        with self.assertRaisesRegex(ValueError, "known RNA base"):
            s2s.pairs_for("ACA", "ACAA", 42, {"pairs": [{"target_index": 43, "label_seq_id": 4}]})
        with self.assertRaisesRegex(ValueError, "increasing"):
            s2s.pairs_for("ACA", "ACAA", 42, {"pairs": explicit["pairs"] * 2})

    def test_earliest_latest_against_exhaustive_embedding(self):
        for n in range(1, 6):
            for longer in map("".join, product("AC", repeat=n)):
                for m in range(1, n + 1):
                    for shorter in map("".join, product("AC", repeat=m)):
                        valid = [indices for indices in combinations(range(n), m)
                                 if "".join(longer[i] for i in indices) == shorter]
                        if not valid:
                            with self.assertRaises(ValueError):
                                s2s.embedding(shorter, longer)
                        else:
                            early, late = s2s.embedding(shorter, longer)
                            self.assertEqual((tuple(early), tuple(late)), (valid[0], valid[-1]))

    def test_cli_determinism_and_malformed_input(self):
        cli = [sys.executable, "-B", s2s.__file__]
        build = [*cli, "map", self.msa, self.cif, "--format", "fasta", "--target", "target/13-16",
                 "--chain", "LONG"]
        a = subprocess.run(build, capture_output=True, timeout=30, check=True).stdout
        b = subprocess.run(build, capture_output=True, timeout=30, check=True).stdout
        self.assertEqual(a, b)
        report = self.root / "report.json"
        report.write_bytes(a)
        lookup = [*cli, "residue", report, "--chain", "LONG", "--number", "5", "--insertion", "B"]
        result = subprocess.run(lookup, capture_output=True, timeout=30, check=True)
        self.assertEqual(json.loads(result.stdout), {"column": 3})
        self.cif.write_text("data_truncated\n")
        bad = subprocess.run(build, capture_output=True, timeout=30)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(bad.stdout, b"")

    def test_duplicate_author_key_rejected(self):
        seq = fixture()
        bad = seq.replace("1 L 2 LONG 5 B C", "1 L 2 LONG 5 . C")
        with self.assertRaisesRegex(ValueError, "not unique"):
            s2s.structure_read(bad, "LONG", 1)


if __name__ == "__main__":
    unittest.main()
