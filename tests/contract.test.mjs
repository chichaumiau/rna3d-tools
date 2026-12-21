import {test} from "node:test";
import assert from "node:assert/strict";
import {buildDataset, parsePdb} from "../lib/dataset.mjs";
import {address, queryPairs, resolveSelection, schema} from "../lib/selection.mjs";
import {fixture, pdb, rnaview, mcannotate} from "./fixture.mjs";

test("separate models, same-number chains, insertion and altlocs", () => {
  const d = fixture();
  assert.deepEqual(d.modelOrder, [4, 8]);
  assert.deepEqual(d.residues.map(address), ["A:7A", "B:7A", "A:7A"]);
  assert.equal(d.atoms.length, 5);
  assert.deepEqual(d.atoms.map(atom => atom.altloc), ["", "A", "B", "", ""]);
  assert.deepEqual(d.residues.map(r => r.atomIds.length), [3, 1, 1]);
  assert.equal(d.atoms.filter(a => a.name === "P").length, 2);
});

test("annotation sources keep direction, classifications, flags and missing endpoints", () => {
  const d = fixture();
  const [pair, missing] = d.pairs;
  assert.equal(pair.state, "other_family");
  assert.deepEqual(pair.endpoints.map(address), ["A:7A", "B:7A"]);
  assert.deepEqual(pair.sources.map(source => source.family), ["tWH", "cSS"]);
  assert.deepEqual(pair.sources[1].endpoints.map(address), ["B:7A", "A:7A"]);
  assert.equal(pair.sources[0].raw, rnaview.split("\n")[1]);
  assert.equal(pair.sources[0].flagged, true);
  assert.equal(pair.sources[1].raw, mcannotate.split("\n")[2]);
  assert.equal(missing.state, "unresolved");
  assert.equal(queryPairs(d, "B:7A rnaview", "other_family").length, 1);
  assert.equal(queryPairs(d, "C:7A", "unresolved").length, 1);
});

test("the optional backend does not invent consensus", () => {
  const d = buildDataset({pdb, rnaview});
  assert.equal(d.pairs[0].state, "rnaview_only");
  assert.equal(d.backends.mcannotate, false);
  assert.equal(buildDataset({pdb, mcannotate}).pairs[0].state, "mcannotate_only");
  assert.throws(() => buildDataset({pdb, rnaview: "absent"}), /BEGIN_base-pair/);
  assert.throws(() => parsePdb(Buffer.from("ATOM      1")), /Truncated/);
});

test("selection round trips atom IDs and rejects foreign structures", () => {
  const d = fixture();
  const requested = [d.residues[1], d.residues[0], d.residues[1], {...d.residues[1], authChain: "Z"}];
  const selection = resolveSelection(d, {schema, structure: d.structure, origin: "3d", residues: requested});
  assert.deepEqual(selection.residues.map(address), ["B:7A", "A:7A"]);
  assert.deepEqual(selection.atoms, ["pdb:5", "pdb:2", "pdb:3", "pdb:4"]);
  assert.deepEqual(selection.unresolved.map(item => item.reason), ["residue_not_present"]);
  assert.throws(() => resolveSelection(d, {...selection, structure: "sha256:wrong"}), /does not match/);
});
