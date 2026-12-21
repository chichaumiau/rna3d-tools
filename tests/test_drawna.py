from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import math
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree

import rna3d_drawna as tool


def record(serial, number, x, y, z, *, chain="A", insertion=" ", atom="P", altloc=" ",
           component="A", occupancy=1, kind="ATOM"):
    return (f"{kind:6}{serial:5d} {atom:4s}{altloc}{component:>3} {chain}{number:4d}{insertion}   "
            f"{x:8.3f}{y:8.3f}{z:8.3f}{occupancy:6.2f} 10.00          P  ")


def fixture():
    return "\n".join((
        record(1, 1, 0, 0, 0),
        record(2, 2, 3, 0, 1),
        record(3, 2, 4, 3, 2, insertion="A"),
        record(4, 3, 8, 4, 3),
        "TER",
        record(5, 4, 9, 4, 4),
        record(6, 6, 10, 4, 4),
        record(7, 7, 20, 30, 40),
        record(8, 1, 10, 11, 15, chain="B"),
        "END",
    )).encode("ascii")


def camera(**overrides):
    return dict(chains=["A", "B"], toward=[0, 0, 1], up=[0, 1, 0], width=500, height=500,
                segments=[dict(chain="A", start=1, end=1, color="#345678"),
                          dict(chain="A", start=2, end=3, color="#925627")], **overrides)


class DrawnaTest(unittest.TestCase):
    def test_provenance_chain_breaks_and_direction(self):
        data = fixture()
        scene = tool.scene_for(data, camera())
        self.assertEqual(scene["input_sha256"], sha256(data).hexdigest())
        self.assertEqual(len(scene["points"]), 8)
        self.assertEqual([a["source_line"] for a in scene["points"]], [1, 2, 3, 4, 6, 7, 8, 9])
        self.assertEqual([(a["source"], a["target"], a["terminal"]) for a in scene["edges"]],
                         [("1/0/A:1", "1/0/A:2", False), ("1/0/A:2", "1/0/A:2A", False),
                          ("1/0/A:2A", "1/0/A:3", True)])
        self.assertEqual(len(scene["breaks"]), 4)
        self.assertIn(["1/0/A:3", "1/1/A:4"], scene["breaks"])
        self.assertIn(["1/1/A:7", "1/1/B:1"], scene["breaks"])

    def test_screen_right_up_and_depth(self):
        config = camera()
        actual = tool.scene_for(fixture(), config)
        reverse = deepcopy(config)
        reverse["toward"] = [0, 0, -1]
        opposite = tool.scene_for(fixture(), reverse)
        basis = actual["camera"]
        self.assertEqual(basis["right"], (1., 0., 0.))
        self.assertEqual(basis["up"], (0., 1., 0.))
        # Independent analytical projection for each deposited coordinate.
        for old, new in zip(actual["points"], opposite["points"]):
            x, y, z = old["xyz"]
            expected = (250 + basis["scale"] * (x - 10), 250 - basis["scale"] * (y - 15), z)
            self.assertEqual(old["screen"], expected)
            self.assertEqual(opposite["width"] - old["screen"][0], new["screen"][0])
            self.assertEqual(old["screen"][1], new["screen"][1])
            self.assertEqual(old["screen"][2], -new["screen"][2])

    def test_arbitrary_camera_basis(self):
        config = camera()
        config["toward"] = [2, 3, 5]
        b = tool.scene_for(fixture(), config)["camera"]
        for name in ("right", "up", "toward"):
            self.assertTrue(math.isclose(math.hypot(*b[name]), 1, abs_tol=1e-12))
        for i, j in (("right", "up"), ("right", "toward"), ("up", "toward")):
            self.assertTrue(math.isclose(sum(x*y for x, y in zip(b[i], b[j])), 0, abs_tol=1e-12))

    def test_rigid_transform_preserves_projection(self):
        data = fixture()
        config = camera()
        original = tool.scene_for(data, config)
        rows = data.decode().splitlines()
        for index, row in enumerate(rows):
            if row.startswith("ATOM"):
                x, y, z = [float(row[k:k + 8]) for k in (30, 38, 46)]
                coords = (-y + 5, x - 7, z + 3)
                rows[index] = row[:30] + "".join(f"{value:8.3f}" for value in coords) + row[54:]
        config["up"] = [-1, 0, 0]
        transformed = tool.scene_for("\n".join(rows).encode(), config)
        self.assertEqual(original["breaks"], transformed["breaks"])
        self.assertEqual(tool.svg(original), tool.svg(transformed))

    def test_altloc_occupancy_modification_and_models(self):
        cfg = camera(model=9, anchor="C4'")
        cfg["chains"] = ["A"]
        lines = ("MODEL        2", record(1, 1, 1, 1, 1, atom="C4'"), "ENDMDL",
                 "MODEL        9", record(2, 1, 10, 0, 0, altloc="B", occupancy=0.5, atom="C4*", component="PSU"),
                 record(3, 1, 20, 0, 0, altloc="A", occupancy=0.5, atom="C4'", component="PSU"),
                 record(4, 2, 22, 0, 0, atom="C4'", occupancy=0),
                 record(5, 3, 23, 0, 0, atom="C4'", component="HOH"), "ENDMDL")
        result = tool.scene_for("\n".join(lines).encode(), cfg)
        self.assertEqual(len(result["points"]), 1)
        point = result["points"][0]
        self.assertEqual((point["altloc"], point["component"], point["xyz"]), ("A", "PSU", (20, 0, 0)))
        self.assertEqual(result["edges"], [])
        self.assertEqual(result["model"], 9)

    def test_vector_colors_xml_and_direction(self):
        scene = tool.scene_for(fixture(), camera(title='A < B & "RNA"'))
        document = ElementTree.fromstring(tool.svg(scene))
        ns = "{http://www.w3.org/2000/svg}"
        self.assertEqual(document.find(ns + "title").text, 'A < B & "RNA"')
        self.assertEqual(len(document.findall(ns + "circle")), 8)
        components = document.findall(".//" + ns + "line")
        self.assertEqual(len(components), 4)
        self.assertEqual([p.get("data-part") for p in components[:2]], ["1", "2"])
        self.assertEqual([p.get("stroke") for p in components[:2]], ["#345678", "#925627"])
        self.assertEqual(components[0].get("x2"), components[1].get("x1"))
        self.assertEqual(len(document.findall(ns + "polygon")), 1)
        self.assertEqual(document.find(ns + "polygon").get("data-direction"), "1/0/A:3")

    def test_malformed_configuration_and_input(self):
        invalid = camera()
        invalid["toward"] = [0, 1, 0]
        with self.assertRaisesRegex(ValueError, "Degenerate"):
            tool.scene_for(fixture(), invalid)
        invalid = camera()
        invalid["segments"].append(dict(chain="A", start=2, end=4, color="#ffffff"))
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            tool.scene_for(fixture(), invalid)
        cfg = camera(model=8)
        with self.assertRaisesRegex(ValueError, "No selected"):
            tool.scene_for(fixture(), cfg)
        with self.assertRaisesRegex(ValueError, "outside a model"):
            tool.scene_for(b"MODEL        1\nENDMDL\n" + fixture(), camera())
        with self.assertRaisesRegex(ValueError, "Truncated"):
            tool.scene_for(b"ATOM      1", camera())
        rows = [record(1, 1, 0, 0, 0, altloc="A", occupancy=0.2), record(2, 1, 1, 1, 0),
                record(3, 1, 0, 0, 0, altloc="A", occupancy=0.2)]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            tool.scene_for("\n".join(rows).encode(), camera())

    def test_fresh_cli_scene_export_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            pdb, cfg, output = [work / name for name in ("source structure.pdb", "fixed.json", "drawing.svg")]
            pdb.write_bytes(fixture())
            cfg.write_text(json.dumps(camera()))
            cli = [sys.executable, "-B", tool.__file__]
            scene = subprocess.run([*cli, "scene", pdb, cfg], check=True, capture_output=True, timeout=30).stdout
            frozen = work / "scene.json"
            frozen.write_bytes(scene)
            direct = subprocess.run([*cli, "render", pdb, cfg], check=True, capture_output=True, timeout=30).stdout
            subprocess.run([*cli, "export", frozen, "--output", output], check=True, timeout=30)
            self.assertEqual(direct, output.read_bytes())
            blocked = subprocess.run([*cli, "render", pdb, cfg, "--output", output],
                                     capture_output=True, timeout=30)
            self.assertEqual(blocked.returncode, 1)
            self.assertEqual(output.read_bytes(), direct)
            self.assertEqual(pdb.read_bytes(), fixture())
            self.assertFalse(list(work.glob(".drawna.*")))

    def test_cli_failure_retry_and_concurrent_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            pdb, cfg, output = [work / name for name in ("same.pdb", "fixed.json", "out.svg")]
            pdb.write_bytes(b"ATOM      1")
            cfg.write_text(json.dumps(camera()))
            cli = [sys.executable, "-B", tool.__file__, "render", pdb, cfg, "--output", output]

            def run(_):
                return subprocess.run(cli, capture_output=True, timeout=30).returncode

            self.assertEqual(run(0), 1)
            self.assertFalse(output.exists())
            pdb.write_bytes(fixture())
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sorted(pool.map(run, range(2))), [0, 1])
            self.assertEqual(output.read_text(), tool.svg(tool.scene_for(fixture(), camera())))
            self.assertFalse(list(work.glob(".drawna.*")))


if __name__ == "__main__":
    unittest.main()
