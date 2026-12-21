import {test} from "node:test";
import assert from "node:assert/strict";
import {existsSync} from "node:fs";
import {readFile} from "node:fs/promises";
import {chromium} from "playwright-core";
import {serveDataset} from "../lib/server.mjs";
import {fixture} from "./fixture.mjs";

async function open(t, dataset) {
  const systemChrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  const executablePath = process.env.BPVIEWER_BROWSER ||
    (existsSync(systemChrome) ? systemChrome : undefined);
  const browser = await chromium.launch({
    executablePath, headless: true,
    args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
  });
  t.after(() => browser.close());
  const {server, url} = await serveDataset(dataset);
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); }));
  const page = await browser.newPage({viewport: {width: 1200, height: 850}});
  const errors = [];
  const outside = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => {
    if (!route.request().url().startsWith(url + "/")) {
      outside.push(route.request().url());
      return route.abort();
    }
    return route.continue();
  });
  await page.goto(url);
  await page.waitForFunction(() => window.bpviewer?.schema === "rna3d.selection/v1");
  await page.evaluate(() => {
    window.received = [];
    window.addEventListener("rna3d:selection", event => window.received.push(event.detail));
  });
  return {page, errors, outside};
}

test("browser result selection and reverse click resolve the exact residue", {timeout: 30000}, async t => {
  const d = fixture();
  const {page, errors, outside} = await open(t, d);
  await page.getByRole("button", {name: "A:7A / B:7A Different family"}).click();
  const pair = await page.evaluate(() => window.received.at(-1));
  assert.equal(pair.origin, "2d");
  assert.deepEqual(pair.atoms, ["pdb:2", "pdb:3", "pdb:4", "pdb:5"]);
  const displayed = await page.locator("#annotation code").allTextContents();
  assert.deepEqual(displayed, d.pairs[0].sources.map(row => row.raw));
  const screen = await page.evaluate(() => window.bpviewer.projectAtom("pdb:5"));
  await page.mouse.click(screen.x, screen.y);
  await page.waitForFunction(() => window.received.at(-1).origin === "3d");
  const picked = await page.evaluate(() => window.received.at(-1));
  assert.deepEqual(picked.residues.map(r => [r.model, r.authChain, r.authSequence, r.insertion]),
    [[4, "B", "7", "A"]]);
  assert.deepEqual(picked.atoms, ["pdb:5"]);
  await page.getByRole("button", {name: "A:7A / C:7A Unresolved coordinates"}).click();
  assert.match(await page.locator("#selection").textContent(), /could not be resolved/);
  const reply = await page.evaluate(message => window.bpviewer.setSelection(message), {
    schema: "rna3d.selection/v1", structure: d.structure, origin: "2d", residues: [d.residues[2]],
  });
  assert.deepEqual(reply.atoms, ["pdb:8"]);
  assert.equal(await page.locator("#model-number").inputValue(), "8");
  assert.deepEqual(errors, []);
  assert.deepEqual(outside, []);
});

test("public annotated tRNA opens with raw rows and a noncanonical pair", {
  timeout: 30000, skip: !process.env.BPVIEWER_PUBLIC_JSON,
}, async t => {
  const d = JSON.parse(await readFile(process.env.BPVIEWER_PUBLIC_JSON, "utf8"));
  const {page, errors, outside} = await open(t, d);
  await page.locator("#query").fill("a:8 a:14 twh");
  await page.getByRole("button", {name: "A:14 / A:8 Same family"}).click();
  const selected = await page.evaluate(() => window.bpviewer.getSelection());
  assert.deepEqual(selected.residues.map(r => r.authSequence), ["14", "8"]);
  assert.equal(selected.atoms.length, 42);
  assert.deepEqual(await page.locator("#annotation code").allTextContents(),
    d.pairs.find(pair => pair.endpoints.map(r => r.authSequence).join(",") === "14,8").sources.map(row => row.raw));
  assert.deepEqual(errors, []);
  assert.deepEqual(outside, []);
});
