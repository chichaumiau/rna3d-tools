import {existsSync} from "node:fs";
import {chromium} from "playwright-core";

export const editorURL = new URL("../index.html", import.meta.url).href;

export async function launch() {
  const chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  const executablePath = process.env.RNA3D_CHROMIUM || (process.platform === "darwin" && existsSync(chrome) ? chrome : undefined);
  return chromium.launch({executablePath, args: ["--disable-background-networking"]});
}

export async function upload(page, id, contents, filename) {
  await page.locator(`#${id}`).setInputFiles({name: filename, mimeType: "application/octet-stream", buffer: Buffer.from(contents)});
}

export async function diagram(page) {
  return page.locator("#drawing").evaluate((svg) => {
    const residues = [...svg.querySelectorAll("[data-residue]")].map((node) => ({
      ...node.dataset, base: node.querySelector("text").textContent, numberLabel: node.querySelector("[data-number-label]").textContent,
      transform: node.getAttribute("transform"),
    }));
    const edges = [...svg.querySelectorAll("[data-edge]")].map((node) => ({
      ...node.dataset, coordinates: ["x1", "y1", "x2", "y2"].map((a) => Number(node.querySelector("line").getAttribute(a))),
      markers: [...node.querySelectorAll("circle,rect,path")].map((marker) => [marker.tagName, marker.getAttribute("fill"), marker.getAttribute("transform")]),
    }));
    const ends = [...svg.querySelectorAll("[data-layer=direction] text")].map((node) => [node.textContent, node.getAttribute("transform")]);
    return {residues, edges, ends};
  });
}
