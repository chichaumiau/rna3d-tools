import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {createRequire} from "node:module";
import {join, dirname} from "node:path";

const require = createRequire(import.meta.url);
const vendor = join(dirname(require.resolve("3dmol")), "3Dmol-min.js");
const assets = new Map([
  ["/", [new URL("../web/index.html", import.meta.url), "text/html"]],
  ["/style.css", [new URL("../web/style.css", import.meta.url), "text/css"]],
  ["/viewer.mjs", [new URL("../web/viewer.mjs", import.meta.url), "text/javascript"]],
  ["/selection.mjs", [new URL("./selection.mjs", import.meta.url), "text/javascript"]],
  ["/3Dmol.js", [vendor, "text/javascript"]],
]);

export async function serveDataset(dataset, port = 0) {
  if (dataset.schema !== "rna3d.bpviewer/v1" || !Array.isArray(dataset.residues) ||
      !Array.isArray(dataset.atoms) || !Array.isArray(dataset.pairs))
    throw new Error("Expected an rna3d.bpviewer/v1 dataset.");
  const files = new Map([["/dataset.json", [JSON.stringify(dataset), "application/json"]]]);
  for (const [path, [file, type]] of assets) files.set(path, [await readFile(file), type]);
  const server = createServer((request, response) => {
    response.setHeader("X-Content-Type-Options", "nosniff");
    response.setHeader("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; object-src 'none'");
    if (request.method !== "GET" && request.method !== "HEAD") {
      response.writeHead(405, {Allow: "GET, HEAD"});
      response.end();
      return;
    }
    const entry = files.get(request.url);
    if (!entry) {
      response.writeHead(404);
      response.end();
      return;
    }
    const [body, type] = entry;
    response.writeHead(200, {"Content-Type": type + "; charset=utf-8"});
    response.end(request.method === "HEAD" ? undefined : body);
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", resolve);
  });
  return {server, url: "http://127.0.0.1:" + server.address().port};
}
