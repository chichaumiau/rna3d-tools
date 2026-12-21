import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import os from "node:os";
import { join, resolve } from "node:path";
import { performance } from "node:perf_hooks";

const roots = process.argv.slice(2, 4).map((value) => resolve(value));
const rounds = Number(process.argv[4] ?? "13");
if (roots.length !== 2 || !Number.isInteger(rounds) || rounds < 3) {
  throw new Error("Usage: node benchmarks/compare.mjs BASELINE CANDIDATE [ROUNDS]");
}

const phases = ["wallMs", "firstFrameMs", "loadFrameMs", "interactionsMs", "runnerPeakRSS"];
const script = "benchmarks/replay.mjs";
assert.deepEqual(readFileSync(join(roots[0], script)), readFileSync(join(roots[1], script)));
let expected;

function run(cwd) {
  const start = performance.now();
  const mac = process.platform === "darwin";
  const timeArgs = mac ? ["-l"] : ["-f", "%M"];
  // Use spawn output rather than including OS resource statistics in the deterministic viewer digest.
  const out = execFileSync("sh", ["-c", 'exec /usr/bin/time "$@" 2>&1', "time",
    ...timeArgs, process.execPath, script, "--timings"], {
    cwd, timeout: 120000, encoding: "utf8", maxBuffer: 65536,
  });
  const wallMs = performance.now() - start;
  const lines = out.trim().split("\n");
  const json = JSON.parse(lines.find((line) => line.startsWith("{")));
  const rss = mac ? out.match(/(\d+)\s+maximum resident set size/)?.[1]
    : lines.findLast((line) => /^\d+$/.test(line));
  assert.ok(rss);
  const {firstFrameMs, loadFrameMs, interactionsMs, ...proof} = json;
  if (expected === undefined) expected = proof;
  assert.deepEqual(proof, expected);
  return {firstFrameMs, loadFrameMs, interactionsMs, wallMs, runnerPeakRSS: Number(rss) * (mac ? 1 : 1024)};
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const half = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[half] : (sorted[half] + sorted[half - 1]) / 2;
}

function ratioRange(old, next) {
  let seed = 60987;
  const out = [];
  for (let i = 0; i < 10000; i += 1) {
    const indices = old.map(() => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return Math.floor((seed / 2 ** 32) * old.length);
    });
    out.push(median(indices.map((j) => old[j])) / median(indices.map((j) => next[j])));
  }
  out.sort((a, b) => a - b);
  return [out[249], out[9749]];
}

run(roots[0]);
run(roots[1]);
const samples = [[], []];
for (let i = 0; i < rounds; i += 1) {
  for (const j of (i % 2 ? [1, 0] : [0, 1])) samples[j].push(run(roots[j]));
}
const metrics = {};
for (const phase of phases) {
  const [a, b] = samples.map((rows) => rows.map((row) => row[phase]));
  metrics[phase] = {before: median(a), after: median(b)};
  if (phase !== "runnerPeakRSS") {
    metrics[phase].speedup = median(a) / median(b);
    metrics[phase].interval95 = ratioRange(a, b);
  }
}
const modules = roots.map((root) => createHash("sha256").update(readFileSync(join(root, "viewer.js"))).digest("hex"));
console.log(JSON.stringify({platform: process.platform, hardware: os.cpus()[0].model,
  nodeVersion: process.version, rounds, expected, modules, metrics, samples}, null, 2));
