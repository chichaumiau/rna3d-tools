import hashlib
from itertools import combinations
from pathlib import Path
import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "tests/fixtures/1ehz-a1-9"
DIST = Path(os.environ.get("NUCLIN_DIST", ROOT / "build"))
JAVA = str(Path(os.environ["JAVA_HOME"]) / "bin/java") if "JAVA_HOME" in os.environ else "java"
BASELINE = {
    "LSQ.DAT": "f7e1b5892964c679200b204b578944cf379b7fc171bcc2bc76d365abc20c93f2",
    "LSQ.INP": "073311b2bbf7828ba35fda833f61e4910e5cf57093c547602d6907139a3fe06b",
    "NUCLIN.OUT": "db650e5700efeea250bfa6b4e64e426609cf1a57a5bcf5055f54f11f4500abb5",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NuclinTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="nuclin test ")
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)
        self.output = self.scratch / "completed"

    def run_nuclin(self, deck, output=None):
        return subprocess.run(
            [JAVA, "-jar", DIST / "nuclin.jar", DIST / "dictionaries", deck, output or self.output],
            cwd=self.scratch, capture_output=True, text=True, timeout=15,
        )

    def prepared_deck(self):
        deck = self.scratch / "input"
        shutil.copytree(DECK, deck)
        return deck

    def assert_input_error(self, deck, message):
        process = self.run_nuclin(deck)
        self.assertNotEqual(process.returncode, 0)
        self.assertIn(message, process.stderr)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.scratch.glob(".nuclin-*")), [])

    def test_legacy_parity_and_read_only_input(self):
        deck = self.prepared_deck()
        before = {f.name: sha256(f) for f in deck.iterdir()}
        process = self.run_nuclin(deck)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual({f.name: sha256(f) for f in self.output.iterdir()}, BASELINE)
        self.assertEqual({f.name: sha256(f) for f in deck.iterdir()}, before)
        self.assertEqual(list(self.scratch.glob(".nuclin-*")), [])

    def test_deposited_geometry_and_restraint_sections(self):
        process = self.run_nuclin(DECK)
        self.assertEqual(process.returncode, 0, process.stderr)
        settings = (self.output / "LSQ.DAT").read_text().splitlines()
        atoms, distances, planes, chirals, contacts, *extras = map(int, settings[2].split())
        self.assertEqual((atoms, distances, planes, chirals, contacts), (194, 680, 9, 36, 527))
        self.assertEqual(extras, [0] * 8)
        self.assertEqual(list(map(float, settings[4].split())), [1, 1, 1, 90, 90, 90])
        self.assertEqual(list(map(float, settings[8].split())), [2, .03, 2, .1, 1, 7.5, 7.5, 7.5, 7.5, 100])
        rows = (self.output / "LSQ.INP").read_text().splitlines()
        source = (DECK / "ATOMS.DAT").read_text().splitlines()
        self.assertEqual(rows[:atoms], source)
        self.assertEqual(len(rows), atoms + distances + planes + chirals + contacts)
        distance_rows = rows[atoms:atoms + distances]
        self.assertEqual(distance_rows[0].split(), ["1", "1", "2", "1.611", "3"])
        pairs = {}
        for position, row in enumerate(distance_rows, 1):
            index, first, second, ideal, category = row.split()
            self.assertEqual(int(index), position)
            self.assertTrue(1 <= int(first) < int(second) <= atoms)
            self.assertIn(int(category), {0, 1, 2, 3, 4, 5})
            self.assertGreater(float(ideal), 0)
            pairs[position] = (int(first), int(second))
        for row in rows[atoms + distances + planes:atoms + distances + planes + chirals]:
            fields = row.split()
            corners = list(map(int, fields[1:5]))
            for pair, signed_index in zip(combinations(corners, 2), map(int, fields[5:11])):
                self.assertNotEqual(signed_index, 0)
                lookup = pairs[abs(signed_index)]
                self.assertEqual(pair, lookup if signed_index > 0 else lookup[::-1])

    def test_missing_atom_table(self):
        deck = self.prepared_deck()
        (deck / "ATOMS.DAT").unlink()
        self.assert_input_error(deck, "Missing ATOMS.DAT")

    def test_nonfinite_coordinate(self):
        deck = self.prepared_deck()
        atoms = deck / "ATOMS.DAT"
        text = atoms.read_text()
        atoms.write_text(text[:18] + "       NaN" + text[28:])
        self.assert_input_error(deck, "Non-finite ATOMS.DAT value")
        shutil.copyfile(DECK / "ATOMS.DAT", atoms)
        process = self.run_nuclin(deck)
        self.assertEqual(process.returncode, 0, process.stderr)

    def test_refuses_to_overwrite_existing_output(self):
        self.output.mkdir()
        marker = self.output / "prior"
        marker.write_text("keep this output")
        process = self.run_nuclin(DECK)
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("Output already exists", process.stderr)
        self.assertEqual(marker.read_text(), "keep this output")


if __name__ == "__main__":
    unittest.main()
