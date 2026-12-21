"""Check printed identities and preservation of non-rendered records."""

import json
import tempfile
from pathlib import Path
import unittest

from render_bundle import write_bundle


class BundleTest(unittest.TestCase):
    def test_annotations_keep_order_and_raw_content(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = root / "pairs.out"
            stacks = root / "stacks.json"
            bundle = root / "bundle"
            text = (
                "BEGIN_base-pair\n"
                "   1_5, A:  1 G-C  5 A: +/+ cis XIX\n"
                "   2_4, A:  2 C-G  4A A: W/W cis XIX\n"
                "   2_3, A:  2 C-U  3 A: W/H tran XXIV\n"
                "   1_6, A:  1 G-U  1 B: W/W cis XXVIII\n"
                "   3_4, A:  3 U-G  4A A: S/W cis !1H\n"
                "   2_3, A:  7 C-U  3 A: W/W cis XIX\n"
                "   3_5, A:  3 U-C  5 A:      stacked\n"
                "END_base-pair\n"
            )
            report.write_text(text)
            residues = [
                {"index": index, "chain": chain, "resseq": number,
                 "insertion_code": insertion, "residue_name": component, "base": base}
                for index, chain, number, insertion, component, base in (
                    (1, "A", 1, None, "G", "G"),
                    (2, "A", 2, None, "C", "C"),
                    (3, "A", 3, None, "U", "U"),
                    (4, "A", 4, "A", "2MG", "g"),
                    (5, "A", 5, None, "C", "C"),
                    (6, "B", 1, None, "U", "U"),
                )
            ]
            stacks.write_text(json.dumps({"schema_version": 1, "model": 1, "residues": residues, "stacks": []}))
            write_bundle(report, stacks, bundle)
            self.assertEqual((bundle / "interactions.out").read_bytes(), report.read_bytes())
            self.assertEqual((bundle / "stacks.json").read_bytes(), stacks.read_bytes())
            output = json.loads((bundle / "annotation.json").read_bytes())
            self.assertEqual([row["raw"] for row in output["interactions"]], text.splitlines()[1:-1])
            self.assertEqual([row["drawn"] for row in output["interactions"]], [True, True, False, False, False, False, False])
            self.assertEqual((bundle / "input" / "chain-1.vienna").read_text(), ">chain-1\nGCUGC\n((.))\n")
            self.assertEqual(output["drawings"][0]["nodes"][3]["source"]["residue_name"], "2MG")
            self.assertEqual(output["interactions"][5]["reason"], "missing residue mapping")
            self.assertEqual(output["interactions"][3]["reason"], "interchain interaction")
            self.assertEqual(output["drawings"][1]["nodes"][0]["draw_position"], 1)


if __name__ == "__main__":
    unittest.main()
