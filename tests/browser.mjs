import assert from "node:assert/strict";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import {join} from "node:path";
import {inflateSync} from "node:zlib";
import {diagram, editorURL, launch, upload} from "./support.mjs";

const xy = ({transform}) => transform.match(/^translate\((.+)\)$/u)[1].split(" ").map(Number);
const withoutSelection = (drawing) => ({...drawing, residues: drawing.residues.map(({selected, ...row}) => row)});

function edgesAreAttached(drawing) {
  const nodes = new Map(drawing.residues.map((row) => [row.residue, row]));
  for (const edge of drawing.edges) assert.deepEqual(edge.coordinates, [...xy(nodes.get(edge.from)), ...xy(nodes.get(edge.to))]);
}

async function download(page, id) {
  const [file] = await Promise.all([page.waitForEvent("download"), page.locator(`#${id}`).click()]);
  return readFile(await file.path());
}

function validatePDF(pdf) {
  const source = pdf.toString("latin1");
  assert.match(source, /^%PDF-1\.[4-7]/u);
  assert.equal((source.match(/\/Type \/Page\b/gu) || []).length, 1);
  assert.doesNotMatch(source, /\/Subtype \/Image\b/u);
  const [, width, height] = source.match(/\/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]/u) ?? [];
  assert.ok(Number(width) > Number(height));
  const content = [];
  for (const match of source.matchAll(/<<[^>]*\/FlateDecode[^>]*>>\s*stream\r?\n/gu)) {
    const start = match.index + match[0].length;
    const cap = source.indexOf("endstream", start);
    if (cap < start) continue;
    content.push(inflateSync(pdf.subarray(start, cap)).toString("latin1"));
  }
  assert.ok(content.some((stream) => /\bBT\b/u.test(stream) && /\b(?:Tj|TJ)\b/u.test(stream) && /\b[ml]\b/u.test(stream)),
    "PDF contains searchable vector text and paths");
}

const browser = await launch();
try {
  const page = await browser.newPage({viewport: {width: 1190, height: 920}, acceptDownloads: true});
  const errors = [];
  const remote = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => { if (/^https?:/u.test(request.url())) remote.push(request.url()); });
  await page.goto(editorURL);
  await page.locator("#demo").click();
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("76 residues"));
  const initial = withoutSelection(await diagram(page));
  const initialDirect = await page.evaluate(() => {
    const xml = new DOMParser().parseFromString(window.RNAML_EXAMPLE, "text/xml");
    const read = (element, selector) => element.querySelector(selector).textContent.trim();
    return {
      coordinates: Array.from(xml.querySelectorAll("ss-base-coord"), (row) => {
        const [x, y] = read(row, "coordinates").split(/\s+/u).map(Number);
        return [x, -y || 0];
      }),
      pairs: Array.from(xml.querySelectorAll("base-pair"), (row) => [
        read(row, "base-id-5p position"), read(row, "base-id-3p position"), read(row, "edge-5p"),
        read(row, "edge-3p"), read(row, "bond-orientation"), row.getAttribute("comment"),
      ]),
      sequence: read(xml, "seq-data").replace(/\s+/gu, ""),
      numbers: read(xml, "numbering-table").split(/\s+/u),
    };
  });
  assert.deepEqual(initial.residues.map(xy), initialDirect.coordinates);
  assert.equal(initial.residues.map((row) => row.base).join(""), initialDirect.sequence);
  assert.deepEqual(initial.residues.map((row) => row.number), initialDirect.numbers);
  assert.deepEqual(initial.edges.filter((row) => row.kind === "pair").map((row) => [
    String(JSON.parse(row.from)[2]), String(JSON.parse(row.to)[2]), row.left, row.right, row.orientation, row.comment,
  ]), initialDirect.pairs);
  assert.equal(initial.edges.filter((row) => row.orientation === "!").length, 10);
  assert.equal(initial.residues.filter((row) => row.glycosyl === "syn").length, 5);
  assert.deepEqual(initial.residues[38].base, "P");
  assert.deepEqual(initial.residues[38].component, "PSU");
  assert.deepEqual(initial.residues[38].modifiedType, "P");
  assert.deepEqual(initial.ends.map(([label]) => label), ["5′", "3′"]);
  assert.deepEqual(initial.ends.map(([, coordinate]) => coordinate), [initial.residues[0].transform, initial.residues.at(-1).transform]);
  edgesAreAttached(initial);

  const drawn = page.locator('[data-residue][data-position="1"] circle');
  const box = await drawn.boundingBox();
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 86, y - 51, {steps: 12});
  await page.mouse.up();
  assert.equal(await page.locator("#selection").textContent(), "H1 · 14 residues");
  const moved = withoutSelection(await diagram(page));
  const positions = moved.residues.filter((row, i) => row.transform !== initial.residues[i].transform).map((row) => Number(row.position));
  assert.deepEqual(positions, [1, 2, 3, 4, 5, 6, 7, 66, 67, 68, 69, 70, 71, 72]);
  for (const [index, row] of moved.residues.entries()) {
    assert.deepEqual({...row, transform: initial.residues[index].transform}, initial.residues[index]);
    if (!positions.includes(Number(row.position))) continue;
    assert.ok(Math.abs(xy(row)[0] - xy(initial.residues[index])[0] - (xy(moved.residues[0])[0] - xy(initial.residues[0])[0])) < 1e-10);
    assert.ok(Math.abs(xy(row)[1] - xy(initial.residues[index])[1] - (xy(moved.residues[0])[1] - xy(initial.residues[0])[1])) < 1e-10);
  }
  assert.deepEqual(moved.edges.map(({coordinates, markers, ...metadata}) => metadata), initial.edges.map(({coordinates, markers, ...metadata}) => metadata));
  edgesAreAttached(moved);
  const output = await download(page, "save");
  const rnaml = await download(page, "export-rnaml");
  assert.equal(JSON.parse(output).rnaml, rnaml.toString());
  const preserved = await page.evaluate((edited) => {
    function annotationOnly(input) {
      const doc = new DOMParser().parseFromString(input, "application/xml");
      for (const row of doc.querySelectorAll("ss-base-coord > coordinates")) row.textContent = "";
      return new XMLSerializer().serializeToString(doc);
    }
    return annotationOnly(edited) === annotationOnly(window.RNAML_EXAMPLE);
  }, rnaml.toString());
  assert.equal(preserved, true);

  await page.locator("#undo").click();
  assert.deepEqual(withoutSelection(await diagram(page)), initial);
  const undoneRNAML = (await download(page, "export-rnaml")).toString();
  const restored = await page.evaluate((text) => {
    const canonical = (source) => new XMLSerializer().serializeToString(new DOMParser().parseFromString(source, "application/xml"));
    return canonical(text) === canonical(window.RNAML_EXAMPLE);
  }, undoneRNAML);
  assert.equal(restored, true);
  await page.locator("#redo").click();
  assert.deepEqual(withoutSelection(await diagram(page)), moved);

  const svg = await download(page, "export-svg");
  const vector = await page.evaluate((source) => {
    const root = new DOMParser().parseFromString(source, "image/svg+xml").documentElement;
    return {root: root.localName, labels: root.querySelectorAll("[data-residue] text").length,
      lines: root.querySelectorAll("line").length, selected: root.querySelectorAll("[data-selected]").length,
      viewBox: root.getAttribute("viewBox")};
  }, svg.toString());
  assert.deepEqual({...vector, viewBox: null}, {root: "svg", labels: 152, lines: 115, selected: 0, viewBox: null});
  assert.ok(vector.viewBox.split(" ").map(Number).every(Number.isFinite));
  await page.evaluate(() => { window.print = () => { window.printCalled = true; }; });
  await page.locator("#print").click();
  assert.equal(await page.evaluate(() => window.printCalled), true);
  const pdf = await page.pdf({preferCSSPageSize: true, printBackground: true});
  validatePDF(pdf);

  const other = await browser.newPage({viewport: {width: 1190, height: 920}});
  other.on("pageerror", (error) => errors.push(error.message));
  await other.goto(editorURL);
  await upload(other, "open", output, "edited tRNA.rnamlview.json");
  await other.waitForFunction(() => document.querySelector("#status").textContent.includes("identities attached"));
  assert.deepEqual(await diagram(other), moved);
  await upload(other, "open", "<rnaml><molecule>", "truncated.xml");
  await other.waitForFunction(() => document.querySelector("#status").dataset.error === "true");
  assert.deepEqual(await diagram(other), moved);
  await upload(other, "open", rnaml, "edited tRNA.rnaml");
  await other.waitForFunction(() => document.querySelector("#status").dataset.error === "false");
  const standalone = await diagram(other);
  assert.deepEqual(standalone.residues.map(xy), moved.residues.map(xy));
  assert.equal(standalone.residues[0].chain, "");
  assert.equal(standalone.residues[38].component, "P");

  if (process.env.RNAMLVIEW_ARTIFACTS) {
    const out = process.env.RNAMLVIEW_ARTIFACTS;
    await mkdir(out, {recursive: true});
    await Promise.all([writeFile(join(out, "edited.rnamlview.json"), output), writeFile(join(out, "edited.rnaml"), rnaml),
      writeFile(join(out, "edited.svg"), svg), writeFile(join(out, "edited.pdf"), pdf)]);
    await page.screenshot({path: join(out, "editor.png"), fullPage: true});
  }
  assert.deepEqual(errors, []);
  assert.deepEqual(remote, []);
  console.log("RNAMLview browser: physical 1EHZ helix drag, overlay identity, exact undo/redo, offline project reopen and vector SVG/PDF passed");
} finally {
  await browser.close();
}
