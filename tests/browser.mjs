import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import { join } from "node:path";
import { devices } from "playwright";
import { inspected, launch, loadGraph, localDemo, longGraph, paint, url } from "./browser-support.mjs";

const browser = await launch();
const faults = [];
const remotes = [];
let passed = 0;
const compareGeometry = (actual, source) => {
  const byID = new Map(source.residues.map((node) => [node.id, node]));
  assert.deepEqual(actual.nodes, source.residues.map(({id, label, x, y}) => ({id, label, x, y})));
  assert.equal(actual.viewBox, "0 0 " + source.canvas.width + " " + source.canvas.height);
  const sorted = (rows) => rows.sort((a, b) => a.id.localeCompare(b.id));
  const expected = source.edges.map((edge) => {
    const a = byID.get(edge.source);
    const b = byID.get(edge.target);
    return {id: edge.id, source: edge.source, target: edge.target, kind: edge.kind,
      pseudoknot: edge.pseudoknot === true, coordinates: [a.x, a.y, b.x, b.y]};
  });
  assert.deepEqual(sorted(actual.edges), sorted(expected));
};
const monitor = (page) => {
  page.on("pageerror", (error) => faults.push(error.message));
  page.on("request", (req) => {
    if (req.url().startsWith("http://") || req.url().startsWith("https://")) remotes.push(req.url());
  });
};
const report = process.env.RNA3D_SCREENSHOTS;
if (report) await mkdir(report, {recursive: true});
try {
  const raw = await readFile(localDemo, "utf8");
  const demo = JSON.parse(raw.slice("globalThis.demoDrawing = ".length, raw.lastIndexOf(";")));
  const page = await browser.newPage({viewport: {width: 1280, height: 900}, reducedMotion: "reduce"});
  monitor(page);
  await page.goto(url);
  await page.locator('#viewport[data-ready="true"]').waitFor();
  await paint(page);
  const initial = await inspected(page);
  compareGeometry(initial, demo);
  assert.equal(await page.locator("[data-residue]").evaluateAll((items) => items.every((node) =>
    ["x", "y"].every((axis) =>
      node.dataset[axis] === node.querySelector("circle").getAttribute("c" + axis)
      && node.dataset[axis] === node.querySelector("text").getAttribute(axis)))), true);
  assert.equal(initial.nodes.length, 76);
  assert.equal(initial.edges.length, 172);
  passed += 1;

  await page.locator('[data-residue="A:3"] circle').click();
  assert.equal((await inspected(page)).selected, "A:3");
  const label = initial.nodes.find((node) => node.id === "A:3");
  assert.equal(await page.locator("#selection").textContent(), "A:3");
  assert.equal(await page.locator("#label-value").textContent(), label.label);
  assert.equal(await page.locator("#position-value").getAttribute("title"), label.x + ", " + label.y);
  passed += 1;

  await page.locator("#zoom-in").click();
  const zoomed = await inspected(page);
  assert.notEqual(zoomed.transform, initial.transform);
  const viewport = await page.locator("#viewport").boundingBox();
  await page.mouse.move(viewport.x + viewport.width * 0.65, viewport.y + viewport.height * 0.63);
  await page.mouse.down();
  await page.mouse.move(viewport.x + viewport.width * 0.65 + 42, viewport.y + viewport.height * 0.63 + 23,
    {steps: 5});
  await page.mouse.up();
  const panned = await inspected(page);
  assert.notEqual(panned.transform, zoomed.transform);
  assert.equal(panned.selected, "A:3");
  compareGeometry(panned, demo);
  await page.mouse.wheel(0, -100);
  await page.waitForFunction((transform) => document.querySelector("#camera").getAttribute("transform") !== transform,
    panned.transform);
  passed += 1;

  await page.locator('[data-layer="stacking"]').check();
  const layers = await inspected(page);
  await page.locator("#refresh").click();
  const refreshed = await inspected(page);
  assert.deepEqual(refreshed, layers);
  assert.deepEqual(layers.layers.find(([id]) => id === "stacking"), ["stacking", "inline"]);
  passed += 1;
  await page.locator("#fit").click();
  await page.locator('[data-residue="A:2"]').focus();
  await page.keyboard.press("Enter");
  assert.equal((await inspected(page)).selected, "A:2");
  assert.equal(await page.locator('[data-residue="A:2"]').evaluate((node) => node === document.activeElement), true);
  passed += 1;
  if (report) await page.screenshot({path: join(report, "desktop.png"), fullPage: true});

  await loadGraph(page, "{", "bad");
  await page.locator("#error").waitFor({state: "visible"});
  assert.equal((await inspected(page)).selected, "A:2");
  const long = longGraph();
  await loadGraph(page, long, "long");
  await page.getByText("1140 residues / " + long.edges.length + " edges").waitFor();
  compareGeometry(await inspected(page), long);
  assert.equal((await inspected(page)).selected, null);
  assert.equal(await page.locator("#error").isVisible(), false);
  passed += 1;
  await page.close();

  const mobile = await browser.newPage({...devices["iPhone 13"], reducedMotion: "reduce"});
  monitor(mobile);
  await mobile.goto(url);
  await mobile.locator('#viewport[data-ready="true"]').waitFor();
  assert.equal(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await mobile.locator('[data-residue="A:3"] circle').tap();
  await mobile.locator("#zoom-in").tap();
  await mobile.locator("#refresh").tap();
  const small = await inspected(mobile);
  assert.equal(small.selected, "A:3");
  assert.notEqual(small.transform, initial.transform);
  compareGeometry(small, demo);
  const cdp = await mobile.context().newCDPSession(mobile);
  const mobileViewport = await mobile.locator("#viewport").boundingBox();
  const x = Math.round(mobileViewport.x + mobileViewport.width * 0.62);
  const y = Math.round(mobileViewport.y + mobileViewport.height * 0.7);
  await cdp.send("Input.dispatchTouchEvent", {type: "touchStart", touchPoints: [{x, y}]});
  await cdp.send("Input.dispatchTouchEvent", {type: "touchMove", touchPoints: [{x: x + 35, y: y + 16}]});
  await cdp.send("Input.dispatchTouchEvent", {type: "touchEnd", touchPoints: []});
  const moved = await inspected(mobile);
  assert.notEqual(moved.transform, small.transform);
  assert.equal(moved.selected, "A:3");
  passed += 1;
  if (report) await mobile.screenshot({path: join(report, "mobile.png"), fullPage: true});
  assert.deepEqual(faults, []);
  assert.deepEqual(remotes, []);
  console.log(JSON.stringify({passed, failed: 0, desktop: true, mobile: true, networkRequests: remotes.length}));
} finally {
  await browser.close();
}
