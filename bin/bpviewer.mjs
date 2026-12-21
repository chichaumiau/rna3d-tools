#!/usr/bin/env node
import {readFile, writeFile, rename, unlink} from "node:fs/promises";
import {randomUUID} from "node:crypto";
import {parseArgs} from "node:util";
import {buildDataset} from "../lib/dataset.mjs";
import {serveDataset} from "../lib/server.mjs";

const usage = [
  "Usage:",
  "  bpviewer build INPUT.pdb DATASET.json [--rnaview report.out] [--mcannotate report.mcout]",
  "                 [--model N] [--title NAME]",
  "  bpviewer serve DATASET.json [--port N]",
].join("\n");

function integer(text, limit) {
  if (!/^\d+$/.test(text) || !Number.isSafeInteger(Number(text)) || Number(text) > limit)
    throw new Error("Invalid numeric argument: " + text);
  return Number(text);
}

async function main(command, args) {
  if (!command || command === "--help") {
    console.log(usage);
    return;
  }
  if (command === "build") {
    const {positionals, values} = parseArgs({
      args, allowPositionals: true,
      options: {rnaview: {type: "string"}, mcannotate: {type: "string"}, model: {type: "string"}, title: {type: "string"}},
    });
    if (positionals.length !== 2) throw new Error(usage);
    const [input, output] = positionals;
    const data = buildDataset({
      pdb: await readFile(input),
      rnaview: values.rnaview ? await readFile(values.rnaview, "utf8") : undefined,
      mcannotate: values.mcannotate ? await readFile(values.mcannotate, "utf8") : undefined,
      annotationModel: values.model ? integer(values.model, Number.MAX_SAFE_INTEGER) : undefined,
      title: values.title,
    });
    const temp = output + "." + randomUUID() + ".tmp";
    try {
      await writeFile(temp, JSON.stringify(data) + "\n", {flag: "wx"});
      await rename(temp, output);
    } finally {
      await unlink(temp).catch(error => { if (error.code !== "ENOENT") throw error; });
    }
    console.log("Wrote " + data.residues.length + " residues and " + data.pairs.length + " pair rows to " + output);
    return;
  }
  if (command === "serve") {
    const {positionals, values} = parseArgs({
      args, allowPositionals: true, options: {port: {type: "string"}},
    });
    if (positionals.length !== 1) throw new Error(usage);
    const data = JSON.parse(await readFile(positionals[0], "utf8"));
    const {url} = await serveDataset(data, values.port ? integer(values.port, 65535) : 0);
    console.log(url);
    return;
  }
  throw new Error(usage);
}

main(process.argv[2], process.argv.slice(3)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
