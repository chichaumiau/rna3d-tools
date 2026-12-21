from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import rna3d_pdb_batch as batch


def atom(serial, chain, residue, *, insertion=" ", altloc=" ", name="C1'", base="A",
         xyz=(11.234, -7.111, 0.001), occ=0.5):
    coords = "".join(f"{c:8.3f}" for c in xyz)
    return (f"ATOM  {serial:5} {name:4}{altloc}{base:>3} {chain}{residue:4}"
            f"{insertion}   {coords}{occ:6.2f} 20.00           C  ")


class BatchTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "sample with spaces.pdb"
        self.dest = self.root / "result"
        self.records = [atom(1, "A", 1), atom(2, "A", 1, insertion="B", altloc="A", base="PSU"),
                        "TER", atom(3, "B", 1, xyz=(1, 2, 3)), "TER", "END"]
        self.source.write_text("\n".join(self.records) + "\n")

    def test_order_and_coordinates(self):
        plan = {"both": {"chains": ["B", "A"]}, "only_b": {"chains": ["B"]}}
        digest = sha256(self.source.read_bytes()).hexdigest()
        result = batch.process(self.source, plan, self.dest)
        self.assertEqual(result["source_sha256"], digest)
        self.assertEqual(sha256(self.source.read_bytes()).hexdigest(), digest)
        self.assertEqual((self.dest / "both.pdb").read_text().splitlines(), self.records)
        self.assertEqual((self.dest / "only_b.pdb").read_text().splitlines(), self.records[3:])
        mapping = json.loads((self.dest / "both.json").read_text())
        self.assertEqual(mapping[1]["before"]["component"], "PSU")
        self.assertEqual(mapping[1]["after"]["insertion"], "B")
        self.assertEqual(mapping[1]["after"]["altloc"], "A")
        self.assertEqual(mapping[2]["source_row"], 4)
        self.assertEqual((mapping[2]["before"]["chain"], mapping[2]["before"]["residue"]), ("B", "1"))
        self.assertEqual(sha256((self.dest / "both.pdb").read_bytes()).hexdigest(),
                         result["outputs"]["both"]["sha256"])

    def test_explicit_model_position(self):
        self.source.write_text("MODEL        2\n" + atom(1, "A", 1) + "\nENDMDL\n"
                               "MODEL       99\n" + atom(1, "A", 2) + "\nENDMDL\nEND\n")
        with self.assertRaisesRegex(ValueError, "explicit MODEL"):
            batch.process(self.source, {"out": {"chains": ["A"]}}, self.dest)
        self.assertFalse(self.dest.exists())
        result = batch.process(self.source, {"out": {"model": 2, "chains": ["A"]}}, self.dest)
        self.assertEqual(result["outputs"]["out"]["model_serial"], 99)
        self.assertEqual((self.dest / "out.pdb").read_text().splitlines()[0][22:26], "   2")

    def test_failure_cleans_partial_outputs_and_retry_passes(self):
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [self.source.name])
        with self.assertRaisesRegex(ValueError, "missing chains"):
            batch.process(self.source, {"good": {"chains": ["A"]}, "bad": {"chains": ["X"]}}, self.dest)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [self.source.name])
        batch.process(self.source, {"good": {"chains": ["A"]}}, self.dest)
        payload = (self.dest / "good.pdb").read_bytes()
        with self.assertRaises(FileExistsError):
            batch.process(self.source, {"good": {"chains": ["B"]}}, self.dest)
        self.assertEqual((self.dest / "good.pdb").read_bytes(), payload)

    def test_bad_input_and_plan(self):
        plan = {"out": {"chains": ["A"]}}
        for plan_json in (["A"], {"../escape": {"chains": ["A"]}},
                          {"out": {"chains": ["A", "A"]}},
                          {"out": {"chains": ["A"]}, "OUT": {"chains": ["A"]}}):
            with self.subTest(plan=plan_json), self.assertRaises(ValueError):
                batch.process(self.source, plan_json, self.dest)
        for source in ("ATOM      1\n", "MODEL        1\n" + atom(1, "A", 1) + "\n",
                       atom(1, "A", 1, xyz=(float("nan"), 2, 3)) + "\n", "END\n"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.source.write_text(source)
                batch.process(self.source, plan, self.dest)
        self.assertFalse(self.dest.exists())

    def test_cli_race_only_one_writes(self):
        plan = self.root / "plan.json"
        plan.write_text('{"out":{"chains":["A"]}}')
        argv = [sys.executable, "-B", str(Path(batch.__file__)), str(self.source), str(plan), str(self.dest)]
        with (subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as a,
              subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as b):
            a.communicate(timeout=30)
            b.communicate(timeout=30)
            self.assertEqual(sorted((a.returncode, b.returncode)), [0, 1])
        self.assertEqual(json.loads((self.dest / "manifest.json").read_text())["outputs"]["out"]["atoms_written"], 2)
        self.assertFalse((self.root / ".result.lock").exists())

    def test_terminated_cli_releases_destination(self):
        stalled = self.root / "stalled.pdb"
        os.mkfifo(stalled)
        plan = self.root / "plan.json"
        plan.write_text('{"out":{"chains":["A"]}}')
        path = str(Path(batch.__file__))
        lock = self.root / ".result.lock"
        argv = [sys.executable, "-B", path, str(stalled), str(plan), str(self.dest)]
        with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as active:
            try:
                deadline = time.monotonic() + 10
                while not lock.is_dir() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(lock.is_dir())
                active.terminate()
                _, stderr = active.communicate(timeout=10)
                self.assertEqual(active.returncode, 1)
                self.assertIn(b"Interrupted before publishing", stderr)
            finally:
                if active.poll() is None:
                    active.kill()
        self.assertFalse(lock.exists())
        self.assertFalse(self.dest.exists())
        batch.process(self.source, {"out": {"chains": ["A"]}}, self.dest)
        self.assertTrue((self.dest / "out.pdb").is_file())

    def test_multi_character_mmcif_chain(self):
        try:
            from Bio.PDB.MMCIF2Dict import MMCIF2Dict
        except ImportError:
            self.skipTest("Optional Biopython mmCIF support")
        cif = self.root / "multichain.cif"
        cif.write_text("""data_fixture
loop_
_atom_site.id
_atom_site.auth_asym_id
_atom_site.label_asym_id
_atom_site.auth_seq_id
_atom_site.label_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.label_comp_id
_atom_site.label_atom_id
_atom_site.label_alt_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
1 CHAIN_LONG X1 10 1 ? G "C1'" . 10.000234 1.200 3.400
2 CHAIN_LOP X2 10 1 A PSU "C1'" B 2.345670 4.500 6.789
""")
        old = MMCIF2Dict(str(cif))
        result = batch.process(cif, {"long_chain": {"chains": ["CHAIN_LOP"]}}, self.dest)
        new = MMCIF2Dict(str(self.dest / "long_chain.cif"))
        for key in new:
            if key.startswith("_atom_site."):
                self.assertEqual(new[key], [old[key][1]])
        mapping = json.loads((self.dest / "long_chain.json").read_text())
        self.assertEqual(mapping[0]["after"]["auth_asym_id"], "CHAIN_LOP")
        self.assertEqual(mapping[0]["after"]["label_asym_id"], "X2")
        self.assertEqual(mapping[0]["after"]["pdbx_PDB_ins_code"], "A")
        self.assertEqual(result["outputs"]["long_chain"]["atoms_written"], 1)


if __name__ == "__main__":
    unittest.main()
