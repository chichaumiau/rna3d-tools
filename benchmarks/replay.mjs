import {createHash} from "node:crypto";
import {readFile} from "node:fs/promises";
import {diagram, editorURL, launch, upload} from "../tests/support.mjs";

const browser = await launch();
try {
  const page = await browser.newPage({viewport: {width: 1190, height: 920}});
  await page.goto(editorURL);
  if (process.env.RNAMLVIEW_BENCH_RNAML) {
    await upload(page, "open", await readFile(process.env.RNAMLVIEW_BENCH_RNAML), "benchmark.rnaml");
  } else {
    await page.locator("#demo").click();
  }
  await page.locator("[data-residue] circle").first().waitFor();
  await page.locator("#helix").selectOption("0");
  const origin = await page.locator("[data-selected] circle").first().boundingBox();
  const center = [origin.x + origin.width / 2, origin.y + origin.height / 2];
  await page.evaluate(() => {
    document.querySelector("#drawing").addEventListener("gotpointercapture", (event) => { window.replayPointer = event.pointerId; });
  });
  await page.mouse.move(...center);
  await page.mouse.down();
  await page.mouse.move(center[0] + 1, center[1]);
  const steps = process.env.RNAMLVIEW_BENCH_RNAML ? 480 : 4800;
  const {elapsed, frames} = await page.evaluate(([x, y, steps]) => {
    const svg = document.querySelector("#drawing");
    const pointerId = window.replayPointer;
    if (!pointerId) throw new Error("The renderer failed to capture a physical drag");
    const frames = [];
    const first = svg.querySelector("[data-selected]");
    const started = performance.now();
    for (let i = 1; i <= steps; i++) {
      const clientX = x + 0.15 * (i % 511);
      const clientY = y - 0.1 * (i % 367);
      svg.dispatchEvent(new PointerEvent("pointermove", {pointerId, clientX, clientY, isPrimary: true, buttons: 1}));
      if (i % (steps / 12) === 0) frames.push(first.getAttribute("transform"));
    }
    svg.querySelector("[data-selected]").getBBox();
    return {elapsed: performance.now() - started, frames};
  }, [...center, steps]);
  const latest = await diagram(page);
  if (!latest.residues.some(({selected}) => selected)) throw new Error("No residues were moved");
  await page.mouse.move(center[0] + 83, center[1] - 45);
  await page.mouse.up();
  const final = await diagram(page);
  const selected = latest.residues.filter((row) => row.selected).length;
  const result = {events: steps, residues: latest.residues.length, edges: latest.edges.length,
    selected, render_digest: createHash("sha256").update(JSON.stringify({frames, latest, final})).digest("hex")};
  if (process.argv.includes("--timings")) console.error(JSON.stringify({elapsed_ms: elapsed}));
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
