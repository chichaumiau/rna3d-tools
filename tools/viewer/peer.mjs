import {readFile} from "node:fs/promises";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createInterface} from "node:readline";
import {chromium} from "playwright-core";

function emit(type, fields = {}) {
  process.stdout.write(JSON.stringify({type, ...fields}) + "\n");
}

const [executable, datasetFile] = process.argv.slice(2);
let child, browser, queue, closing = false;

async function close(error) {
  if (closing) return;
  closing = true;
  queue?.close();
  if (error) emit("error", {message: error.message});
  try {
    await browser?.close();
  } finally {
    if (child && child.exitCode === null) child.kill("SIGTERM");
  }
  process.exitCode = error ? 1 : 0;
}

process.on("SIGTERM", () => { void close(); });
process.on("SIGINT", () => { void close(); });
try {
  const dataset = JSON.parse(await readFile(datasetFile, "utf8"));
  child = spawn(executable, ["serve", datasetFile], {stdio: ["ignore", "pipe", "inherit"]});
  const urls = createInterface({input: child.stdout});
  const [url] = await Promise.race([
    once(urls, "line"),
    once(child, "error").then(([error]) => { throw error; }),
    once(child, "exit").then(() => { throw new Error("BPViewer CLI exited during startup."); }),
  ]);
  urls.close();
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw new Error("Expected a loopback BPViewer URL.");
  browser = await chromium.launch({
    executablePath: process.env.BPVIEWER_BROWSER || undefined,
    headless: process.env.ASSEMBLE2_VIEWER_HEADLESS === "1",
    args: process.env.ASSEMBLE2_VIEWER_HEADLESS === "1"
      ? ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : [],
  });
  const page = await browser.newPage({viewport: {width: 1100, height: 800}});
  await page.route("**/*", route => route.request().url().startsWith(url + "/") ? route.continue() : route.abort());
  await page.exposeBinding("reportAssemble2Selection", (_, selection) => emit("selection", {selection}));
  await page.goto(url);
  await page.waitForFunction(expected => window.bpviewer?.structure === expected, dataset.structure);
  await page.evaluate(() => {
    window.addEventListener("rna3d:selection", event => window.reportAssemble2Selection(event.detail));
  });
  emit("ready", {structure: dataset.structure});
  page.on("close", () => { void close(); });
  browser.on("disconnected", () => { void close(); });
  child.on("exit", () => { void close(); });
  queue = createInterface({input: process.stdin, terminal: false});
  for await (const line of queue) {
    const message = JSON.parse(line);
    if (message.type === "select") {
      await page.evaluate(selection => window.bpviewer.setSelection(selection), message.selection);
    } else if (message.type === "test-pick" && process.env.ASSEMBLE2_VIEWER_TEST === "1") {
      const point = await page.evaluate(id => window.bpviewer.projectAtom(id), message.atom);
      if (!point) throw new Error("Requested test atom is absent from the displayed model.");
      await page.mouse.click(point.x, point.y);
    } else if (message.type === "close") {
      break;
    }
  }
  await close();
} catch (error) {
  await close(error);
}
