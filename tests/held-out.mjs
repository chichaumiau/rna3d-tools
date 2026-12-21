import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {diagram, editorURL, launch, upload} from "./support.mjs";

function location(position, molecule = "") {
  return `<base-id>${molecule ? `<molecule-id ref="${molecule}"/>` : ""}<position>${position}</position></base-id>`;
}

function model(name, xy) {
  return `<model id="${name}"><secondary-structure-display>${xy.map(([index, x, y]) =>
    `<ss-base-coord>${location(index)}<coordinates>${x} ${y}</coordinates></ss-base-coord>`).join("")}</secondary-structure-display></model>`;
}

const crossChain = `<?xml version="1.0"?><rnaml version="1.0" xmlns="urn:example:rnaml">
 <molecule id="1"><sequence><numbering-table>20 20 22</numbering-table><seq-data>ACG</seq-data></sequence><structure>
 ${model("query", [[3, 110, 80], [1, 40, 80], [2, 75, 80]])}</structure></molecule>
 <molecule id="2"><sequence><numbering-table>20 21</numbering-table><seq-data>UC</seq-data></sequence><structure>
 ${model("query", [[1, 40, 35]])}</structure></molecule>
 <interactions><str-annotation>
 <base-pair comment="asymmetric"><base-id-5p>${location(1, "2")}</base-id-5p><base-id-3p>${location(2, "1")}</base-id-3p>
 <edge-5p>H</edge-5p><edge-3p>S</edge-3p><bond-orientation>trans</bond-orientation></base-pair>
 <base-pair><base-id-5p>${location(3, "1")}</base-id-5p><base-id-3p>${location(2, "2")}</base-id-3p>
 <edge-5p>!</edge-5p><edge-3p>!</edge-3p><bond-orientation>!</bond-orientation></base-pair>
 </str-annotation></interactions>
 </rnaml>`;
const identity = {schema_version: 1, model: 19, residues: [
  ["AA", 20, "", "A"], ["AA", 20, "B", "C"], ["AA", 22, null, "G"],
  ["long-asym-id", 20, null, "U"], ["long-asym-id", 21, null, "C"],
].map(([chain, resseq, insertion_code, base], i) => ({index: i + 1, chain, resseq, insertion_code, base, residue_name: base}))};
const alternatives = `<rnaml><molecule id="stem" chain="X"><sequence><seq-data>AU</seq-data></sequence><structure>
 ${model("open", [[1, 20, 90], [2, 40, 20]])}${model("closed", [[1, 80, 20], [2, 70, 100]])}
 </structure></molecule></rnaml>`;
const browser = await launch();
try {
  const page = await browser.newPage({viewport: {width: 1060, height: 830}});
  await page.goto(editorURL);
  await upload(page, "open", crossChain, "same numbers.rnaml");
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("1 pairs outside"));
  await upload(page, "identity", JSON.stringify(identity), "source.json");
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("identities attached"));
  const drawing = await diagram(page);
  assert.deepEqual(drawing.residues.map(({chain, numberLabel, position}) => [chain, numberLabel, position]),
    [["AA", "20", "1"], ["AA", "20B", "2"], ["AA", "22", "3"], ["long-asym-id", "20", "1"]]);
  const pair = drawing.edges.find(({kind}) => kind === "pair");
  assert.deepEqual([pair.from, pair.to, pair.left, pair.right, pair.orientation, pair.comment],
    ['["2",0,1]', '["1",0,2]', "H", "S", "trans", "asymmetric"]);
  assert.deepEqual(pair.markers.map(([type, color]) => [type, color]), [["rect", "#fcfbf6"], ["path", "#fcfbf6"]]);
  assert.deepEqual(drawing.ends.map(([, transform]) => transform), [0, 2, 3, 3].map((i) => drawing.residues[i].transform));
  assert.equal(drawing.edges.filter(({kind}) => kind === "backbone").length, 2);
  await upload(page, "open", crossChain, "same numbers.rnaml");
  await page.waitForFunction(() => !document.querySelector("#status").textContent.includes("identities attached"));
  const wrong = {...identity, residues: identity.residues.map((row, i) => i === 1 ? {...row, resseq: 99} : row)};
  await upload(page, "identity", JSON.stringify(wrong), "source.json");
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("disagrees at sequence index 2"));
  assert.equal((await diagram(page)).residues[1].numberLabel, "20");
  const malformed = crossChain.replace("110 80", "1e309 80");
  await upload(page, "open", malformed, "same numbers.rnaml");
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("Out-of-range"));
  assert.equal((await diagram(page)).residues[0].transform, "translate(40 -80)");

  await upload(page, "open", alternatives, "alternatives.xml");
  await page.waitForFunction(() => document.querySelector("#view").options.length === 2);
  assert.equal((await diagram(page)).residues[0].transform, "translate(20 -90)");
  await page.locator("#view").selectOption("1");
  const closed = await diagram(page);
  assert.equal(closed.residues[0].transform, "translate(80 -20)");
  const at = await page.locator('[data-residue][data-position="1"] circle').boundingBox();
  const cx = at.x + at.width / 2;
  const cy = at.y + at.height / 2;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx + 8, cy + 9, {steps: 3});
  await page.keyboard.press("Escape");
  await page.mouse.up();
  assert.deepEqual((await diagram(page)).residues.map(({transform}) => transform), closed.residues.map(({transform}) => transform));
  assert.equal(await page.locator("#undo").isDisabled(), true);
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx - 10, cy + 9, {steps: 3});
  await page.mouse.up();
  assert.notEqual((await diagram(page)).residues[0].transform, closed.residues[0].transform);
  await page.locator("#view").selectOption("0");
  assert.equal((await diagram(page)).residues[0].transform, "translate(20 -90)");
  await page.locator("#view").selectOption("1");
  await page.locator("#undo").click();
  assert.deepEqual(await diagram(page), closed);

  const mobile = await browser.newPage({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true});
  await mobile.goto(editorURL);
  await mobile.getByRole("button", {name: "Open 1EHZ example"}).tap();
  assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  assert.equal((await diagram(mobile)).residues.length, 76);

  const fixtures = process.env.RNAMLVIEW_PUBLIC_FIXTURES;
  if (fixtures) {
    for (const [id, counts] of [["1GID", [316, 196, 25, 2, 4]], ["1X8W", [968, 577, 64, 4, 17]]]) {
      const input = await readFile(join(fixtures, id, `${id}.pdb.xml`), "utf8");
      const sidecar = await readFile(join(fixtures, id, "stacks.json"), "utf8");
      const result = await page.evaluate(([source, sidecar]) => {
        const proj = RNAML.parse(source, JSON.parse(sidecar));
        const {residues, edges, helices} = proj.displays[0];
        const pairs = edges.filter(({kind}) => kind === "pair");
        const expectedRoundtrip = RNAML.serialize(proj);
        for (let i = 0; i < 100; i++) {
          if (RNAML.serialize(RNAML.parse(expectedRoundtrip, proj.identity)) !== expectedRoundtrip) {
            throw new Error("Repeat import changed RNAML");
          }
        }
        return [residues.length, pairs.length, helices.length, new Set(residues.map(({chain}) => chain)).size,
          pairs.filter(({a, b}) => a.chain !== b.chain).length];
      }, [input, sidecar]);
      assert.deepEqual(result, counts);
      console.log(`${id}: ${result.join("/")} residues, pairs, helices, chains, interchain pairs; 100 exact read/write cycles`);
    }
  }
  console.log("RNAMLview held-out: duplicate chain numbering, insertion, missing coordinates, split models, errors, touch viewport passed");
} finally {
  await browser.close();
}
