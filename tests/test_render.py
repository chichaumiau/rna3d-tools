import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from print2d.cli import main
from print2d.render import render

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples/small.json"
NS = {"s": "http://www.w3.org/2000/svg"}


class RendererTest(unittest.TestCase):
    def setUp(self):
        self.layout = json.loads(FIXTURE.read_text())

    def test_svg_coordinates_and_labels(self):
        doc = ET.fromstring(render(self.layout, "svg"))
        self.assertEqual(doc.attrib["viewBox"], "0 0 200 100")
        text = doc.findall(".//s:text", NS)
        self.assertEqual([t.text for t in text], ["A", "C", "U", "G"])
        self.assertEqual([t.attrib["data-residue"] for t in text], ["A:1", "A:2", "B:1", "B:2"])
        self.assertEqual((float(text[2].attrib["x"]), float(text[2].attrib["y"])), (30, 70))

    def test_all_edges_and_pseudoknot_survive(self):
        doc = ET.fromstring(render(self.layout, "svg"))
        lines = doc.findall(".//s:line", NS)
        self.assertEqual([line.attrib["data-edge"] for line in lines], ["A:1-2", "B:1-2", "p1", "p2"])
        self.assertEqual([line.attrib["data-source"] for line in lines], ["A:1", "B:1", "A:1", "A:2"])
        self.assertNotIn("stroke-dasharray", lines[2].attrib)
        self.assertEqual(lines[3].attrib["stroke-dasharray"], "4 3")

    def test_postscript_inverts_y_and_bounds_the_page(self):
        doc = render(self.layout, "ps")
        self.assertIn("%%BoundingBox: 0 0 200 100", doc)
        self.assertIn("<< /PageSize [200 100] >> setpagedevice", doc)
        self.assertIn("newpath 20.000000 75.000000 moveto 90.000000 30.000000 lineto stroke", doc)
        self.assertEqual(doc.count("lineto stroke"), 4)
        self.assertEqual(doc.count("rmoveto show"), 4)
        self.assertEqual(doc.count("[4 3] 0 setdash"), 1)
        self.assertTrue(doc.endswith("showpage\n%%EOF\n"))

    def test_markup_does_not_insert_drawing_instructions(self):
        self.layout["residues"][0]["label"] = "<C>&()\\"
        self.assertIn("&lt;C&gt;&amp;", render(self.layout, "svg"))
        self.assertIn(r"(<C>&\(\)\\)", render(self.layout, "ps"))

    def test_failures_preserve_prior_output(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "figure.svg"
            self.assertEqual(main([str(FIXTURE), str(destination)]), 0)
            last = destination.read_bytes()
            self.layout["edges"][0]["target"] = "missing"
            invalid = root / "bad.json"
            invalid.write_text(json.dumps(self.layout))
            self.assertEqual(main([str(invalid), str(destination)]), 1)
            self.assertEqual(destination.read_bytes(), last)
            self.assertEqual(main([str(invalid), str(invalid), "--format", "svg"]), 1)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["bad.json", "figure.svg"])

    def test_invalid_nodes_fail(self):
        self.layout["residues"][0]["x"] = float("nan")
        with self.assertRaisesRegex(ValueError, "must be finite"):
            render(self.layout, "svg")

    def test_repeated_reports_are_identical(self):
        expected = (render(self.layout, "ps"), render(self.layout, "svg"))
        for _ in range(100):
            self.assertEqual((render(self.layout, "ps"), render(self.layout, "svg")), expected)


if __name__ == "__main__":
    unittest.main()
