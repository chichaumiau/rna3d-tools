from hashlib import sha256
from pathlib import Path
import unittest

from rna3d_manip import (FragmentCollection, Residue, compare_fragments,
                         contact_distances, load, observations, read_pdb, replay, trace_assembly)


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "1EHZ-excerpt.pdb"


def atom(serial, atom_name, base_name, chain, number, point, alt="", occupancy=1, ins=""):
    x, y, z = point
    return (f"ATOM  {serial:5d} {atom_name:>4s}{alt:1s}{base_name:>3s} {chain:1s}{number:4d}{ins:1s}"
            f"   {x:8.3f}{y:8.3f}{z:8.3f}{occupancy:6.2f}{20:6.2f}\n")


class ManipTests(unittest.TestCase):
    def test_public_fragment_geometry_and_input_unchanged(self):
        data_hash = sha256(EXAMPLE.read_bytes()).hexdigest()
        collection = load(EXAMPLE, 1)
        fragment, = collection.find("GCG")
        info = observations(fragment)
        self.assertEqual(info["residues"], [("A", 1, ""), ("A", 2, ""), ("A", 3, "")])
        self.assertEqual([item["angstrom"] for item in info["joins"]], [1.605468, 1.619748])
        self.assertEqual(info["signed_sugar_volume_angstrom3"], [-0.170778, -0.170388, -0.173433])
        self.assertEqual(sha256(EXAMPLE.read_bytes()).hexdigest(), data_hash)

    def test_verified_pair_contact_distances(self):
        collection = load(EXAMPLE, 1)
        result = contact_distances(collection, ("A", 1, ""), ("A", 72, ""),
                                   [("N1", "N3"), ("N2", "O2"), ("O6", "N4"), ("N4", "O6")])
        self.assertEqual([item["angstrom"] for item in result["distances"]],
                         [2.879140, 2.838476, 2.831754, None])
        self.assertEqual(result["distances"][-1]["status"], "anchor_missing")

    def test_public_assembly_trace_preserves_observed_overlap_and_join(self):
        collection = load(EXAMPLE, 1)
        starts = [("A", i, "") for i in (1, 2, 3)]
        result = trace_assembly(collection, list(zip(starts, ("GC", "CG", "GG"))))
        self.assertEqual(result["trace"]["sequence"], "GCGG")
        self.assertEqual([item["overlap"] for item in result["overlap_checks"]], [[starts[1]], [starts[2]]])
        for i, check in enumerate(result["overlap_checks"], start=1):
            self.assertEqual(check["alignment"]["rmsd_angstrom"], 0)
            self.assertEqual(check["junction"], result["trace"]["joins"][i])
        with self.assertRaisesRegex(ValueError, "must start inside"):
            trace_assembly(collection, [(starts[0], "GC"), (starts[2], "GG")])

    def test_alignment_recovers_proper_rotation(self):
        residue = Residue("A", 1, "", "G", 0,
                          {"C1'": (0, 0, 0), "C3'": (1, 0, 0), "C4'": (0, 1, 0)})
        moved = Residue("B", 1, "", "G", 0,
                        {name: (7 - y, -3 + x, 10 + z) for name, (x, y, z) in residue.atoms.items()})
        alignment = compare_fragments([residue], [moved])
        self.assertEqual(alignment["matched_atoms"], 3)
        self.assertEqual(alignment["rmsd_angstrom"], 0)
        self.assertEqual(alignment["rotation_determinant"], 1)

    def test_out_of_plane_reflection_retains_a_residual(self):
        residues = [Residue("A", 1, "", "G", 0,
                            {"C1'": (0, 0, 0), "C3'": (1, 0, 0), "C4'": (0, 1, 0)}),
                    Residue("A", 2, "", "C", 0, {"C1'": (0, 0, 2)})]
        reflected = [Residue(r.chain, r.number, r.insertion, r.name, r.segment,
                             {n: (-x, y, z) for n, (x, y, z) in r.atoms.items()}) for r in residues]
        alignment = compare_fragments(residues, reflected)
        self.assertGreater(alignment["rmsd_angstrom"], 0.2)
        self.assertEqual(alignment["rotation_determinant"], 1)

    def test_missing_and_degenerate_anchors(self):
        a = Residue("A", 1, "", "G", 0, {"C1'": (0, 0, 0), "C3'": (1, 0, 0)})
        self.assertEqual(compare_fragments([a], [a])["status"], "insufficient_anchors")
        a.atoms["C4'"] = (2, 0, 0)
        result = compare_fragments([a], [a])
        self.assertEqual(result["status"], "degenerate_anchors")
        self.assertIsNone(result["rmsd_angstrom"])

    def test_overlaps_are_returned_in_source_order(self):
        collection = FragmentCollection([Residue("A", i, "", "G", 0) for i in range(1, 5)])
        self.assertEqual([f[0].number for f in collection.find("GG")], [1, 2, 3])
        self.assertEqual(list(collection.find("G" * 5)), [])

    def test_no_lookup_crosses_insertion_gap_chain_or_ter(self):
        rows = [atom(1, "C1'", "G", "A", 7, (0, 0, 0)),
                atom(2, "C1'", "C", "A", 7, (0, 0, 0), ins="A"),
                atom(3, "C1'", "A", "A", 8, (0, 0, 0)), "TER\n",
                atom(4, "C1'", "G", "A", 9, (0, 0, 0)),
                atom(5, "C1'", "C", "A", 11, (0, 0, 0)),
                atom(6, "C1'", "U", "B", 12, (0, 0, 0))]
        collection = FragmentCollection(read_pdb(rows))
        self.assertEqual(len(list(collection.find("GCA"))), 1)
        for sequence in ("AG", "GCG", "CU"):
            self.assertEqual(list(collection.find(sequence)), [])

    def test_one_alternate_group_and_explicit_model_ordinal(self):
        rows = ["MODEL        1\n", atom(1, "C1'", "G", "A", 1, (0, 0, 0)), "ENDMDL\n",
                "MODEL        2\n", atom(1, "C1'", "G", "A", 1, (1, 1, 1), "A", 0.75),
                atom(2, "C3'", "G", "A", 1, (2, 2, 2), "B", 0.25), "ENDMDL\n"]
        self.assertEqual(read_pdb(rows)[0].atoms["C1'"], (0, 0, 0))
        self.assertEqual(read_pdb(rows, model=2)[0].atoms, {"C1'": (1, 1, 1)})
        with self.assertRaisesRegex(ValueError, "No coordinate records"):
            read_pdb(rows, model=3)

    def test_missing_selection_and_invalid_sequence(self):
        collection = load(EXAMPLE, 1)
        with self.assertRaisesRegex(ValueError, "Missing contiguous fragment"):
            replay(collection, collection, "GCG", ("A", 1, ""), ("B", 1, ""))
        with self.assertRaisesRegex(ValueError, "Sequence must"):
            list(collection.find("ACX"))


if __name__ == "__main__":
    unittest.main()
