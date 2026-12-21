import {createHash} from "node:crypto";
import {readFile} from "node:fs/promises";
import {createSelectionResolver, schema} from "../lib/selection.mjs";

const [input, countArg] = process.argv.slice(2);
const d = JSON.parse(await readFile(input, "utf8"));
const count = Number(countArg ?? 2000);
const resolve = createSelectionResolver(d);
const pairs = d.pairs.filter(pair => pair.residues.length === 2);
if (!pairs.length) throw new Error("The benchmark needs resolved pairs.");
const hash = createHash("sha256");
for (let i = 0; i < count; i++) {
  const {residues} = pairs[i % pairs.length];
  const selection = resolve({
    schema, structure: d.structure, origin: i % 2 ? "2d" : "3d",
    residues: i % 2 ? residues : [residues[0]],
  });
  hash.update(JSON.stringify(selection));
}
console.log("Resolved " + count + " requests from " + pairs.length + " real pair rows with " +
  d.atoms.length + " coordinate records.");
console.log("Selection SHA-256 " + hash.digest("hex"));
