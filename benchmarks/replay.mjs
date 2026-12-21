import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";
import { inspected, launch, loadGraph, longGraph, paint, url } from "../tests/browser-support.mjs";

const browser = await launch();
const printTimings = process.argv.includes("--timings");
try {
  const page = await browser.newPage({viewport: {width: 1280, height: 900}, reducedMotion: "reduce"});
  const session = process.env.RNA3D_PROFILER ? await page.context().newCDPSession(page) : null;
  if (session) {
    await session.send("Profiler.enable");
    await session.send("Profiler.start");
  }
  const start = performance.now();
  await page.goto(url);
  await page.locator('#viewport[data-ready="true"]').waitFor();
  await paint(page);
  const firstFrameMs = performance.now() - start;
  const publicDrawing = await inspected(page);
  assert.equal(publicDrawing.nodes.length, 76);
  assert.equal(publicDrawing.edges.length, 172);
  await page.locator('[data-residue="A:3"] circle').click();
  assert.equal((await inspected(page)).selected, "A:3");

  const long = longGraph();
  const loadBegin = performance.now();
  await loadGraph(page, long, "benchmark");
  await page.getByText("1140 residues / " + long.edges.length + " edges").waitFor();
  await paint(page);
  const loadFrameMs = performance.now() - loadBegin;
  await page.locator('[data-residue="L:3"] circle').click();
  const source = await inspected(page);
  assert.equal(source.selected, "L:3");

  const begin = performance.now();
  await page.locator("#viewport").focus();
  // Playwright dispatches native browser keyboard input to the real viewport.
  // Each cycle ends at the original camera. The animation frames present
  // the changed drawing to the browser between batches of actions.
  for (let cycle = 0; cycle < 10; cycle += 1) {
    await page.keyboard.press("=");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowDown");
    await paint(page);
    await page.keyboard.press("ArrowUp");
    await page.keyboard.press("ArrowLeft");
    await page.keyboard.press("0");
  }
  await page.locator("#refresh").click();
  await paint(page);
  const interactionsMs = performance.now() - begin;
  const replay = await inspected(page);
  assert.deepEqual(replay, source);
  if (session) {
    const result = await session.send("Profiler.stop");
    await writeFile(process.env.RNA3D_PROFILER, JSON.stringify(result.profile));
  }

  const digest = createHash("sha256").update(JSON.stringify([publicDrawing, replay])).digest("hex");
  const outcome = {digest, publicResidues: 76, longResidues: long.residues.length, longEdges: long.edges.length,
    retainedSelection: replay.selected, actions: 61};
  if (printTimings) {
    console.log(JSON.stringify({...outcome, firstFrameMs, loadFrameMs, interactionsMs, browserVersion: browser.version()}));
  } else {
    console.log(JSON.stringify(outcome));
  }
} finally {
  await browser.close();
}
