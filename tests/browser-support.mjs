import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

export const url = new URL("../index.html", import.meta.url).href;
export const localDemo = fileURLToPath(new URL("../demo-data.js", import.meta.url));

export async function launch() {
  const localMac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  const executablePath = process.env.RNA3D_CHROMIUM
    || (process.platform === "darwin" && existsSync(localMac) ? localMac : undefined);
  return chromium.launch({executablePath, args: ["--disable-background-networking"]});
}

export function longGraph(n = 1140) {
  const residues = [];
  const edges = [];
  for (let i = 0; i < n; i += 1) {
    const id = "L:" + (i + 1);
    residues.push({id, label: "ACGU"[i % 4], chain: "L",
      x: 20 + (i % 36) * 19, y: 20 + Math.floor(i / 36) * 19});
    if (i > 0) edges.push({id: "backbone:" + i, source: "L:" + i, target: id, kind: "backbone"});
    if (i > 38 && i % 7 === 0) edges.push({id: "pair:" + i, source: "L:" + (i - 37),
      target: id, kind: "pair", pseudoknot: i % 3 === 0});
    if (i > 36 && i % 9 === 0) edges.push({id: "stack:" + i, source: "L:" + (i - 36),
      target: id, kind: "stacking"});
  }
  return {annotation_source: {pdb_id: "Long drawing"},
    canvas: {width: 715, height: 40 + 19 * Math.ceil(n / 36), font_size: 10}, residues, edges};
}

export async function loadGraph(page, doc, title) {
  const input = typeof doc === "string" ? doc : JSON.stringify(doc);
  await page.locator("#open").setInputFiles({name: title + ".json", mimeType: "application/json",
    buffer: Buffer.from(input)});
}

export async function paint(page) {
  await page.evaluate(() => new Promise((resolve) =>
    requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

export async function inspected(page) {
  return page.evaluate(() => {
    const camera = document.querySelector("#camera");
    return {
      nodes: [...camera.querySelectorAll("[data-residue]")].map((node) => ({
        id: node.dataset.residue, label: node.querySelector("text").textContent,
        x: Number(node.dataset.x), y: Number(node.dataset.y),
      })),
      edges: [...camera.querySelectorAll("[data-edge]")].map((edge) => ({
        id: edge.dataset.edge, source: edge.dataset.source, target: edge.dataset.target,
        kind: edge.dataset.kind, pseudoknot: edge.dataset.pseudoknot === "true",
        coordinates: ["x1", "y1", "x2", "y2"].map((name) => Number(edge.getAttribute(name))),
      })),
      layers: [...camera.querySelectorAll("[data-drawing-layer]")]
        .map((layer) => [layer.dataset.drawingLayer, layer.style.display || layer.getAttribute("display")]),
      transform: camera.getAttribute("transform"),
      selected: camera.querySelector('[data-selected="true"]')?.dataset.residue ?? null,
      viewBox: document.querySelector("#viewport").getAttribute("viewBox"),
    };
  });
}
