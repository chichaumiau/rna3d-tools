import {createHash} from "node:crypto";
import {endpointKey, residueKey} from "./selection.mjs";

function field(line, start, end) {
  return line.slice(start, end).trim();
}

export function parsePdb(bytes) {
  const structure = "sha256:" + createHash("sha256").update(bytes).digest("hex");
  const residues = new Map();
  const atoms = [];
  const modelOrder = [];
  let model = 1;
  for (const [offset, raw] of bytes.toString("utf8").split(/\r?\n/).entries()) {
    const tag = field(raw, 0, 6);
    if (tag === "MODEL") {
      model = Number(field(raw, 10, 14));
      if (!Number.isSafeInteger(model) || model <= 0) throw new Error("Invalid PDB MODEL at line " + (offset + 1));
    }
    if (tag !== "ATOM" && tag !== "HETATM") continue;
    if (raw.length < 54) throw new Error("Truncated coordinate row at line " + (offset + 1));
    const residue = {
      model, authChain: field(raw, 21, 22), authSequence: field(raw, 22, 26),
      insertion: field(raw, 26, 27), component: field(raw, 17, 20),
      labelChain: null, labelSequence: null, assemblyOperator: null,
    };
    const name = field(raw, 12, 16);
    const xyzFields = [field(raw, 30, 38), field(raw, 38, 46), field(raw, 46, 54)];
    const [x, y, z] = xyzFields.map(Number);
    if (!/^[+-]?\d+$/.test(residue.authSequence) || !residue.component || !name ||
        xyzFields.some(value => !value) || ![x, y, z].every(Number.isFinite))
      throw new Error("Invalid PDB atom identity or coordinate at line " + (offset + 1));
    if (!modelOrder.includes(model)) modelOrder.push(model);
    const key = residueKey(residue);
    if (!residues.has(key)) residues.set(key, {...residue, atomIds: []});
    const id = "pdb:" + (offset + 1);
    atoms.push({
      id, residueKey: key, name, altloc: field(raw, 16, 17), serial: field(raw, 6, 11),
      element: field(raw, 76, 78) || name.replace(/^\d+/, "").slice(0, 1),
      xyz: [x, y, z], line: offset + 1,
    });
    residues.get(key).atomIds.push(id);
  }
  if (!atoms.length) throw new Error("The input contains no PDB coordinates.");
  return {structure, modelOrder, residues: Array.from(residues.values()), atoms};
}

function endpoint(chain, position, model) {
  const match = /^([+-]?\d+)(?:\.?([A-Za-z]))?$/.exec(position);
  return match ? {
    model, authChain: chain ?? "", authSequence: match[1], insertion: match[2] ?? "",
  } : null;
}

function family(edges, orientation) {
  if (!edges || !orientation) return null;
  const sides = edges.split("/").map(side => /^[WHS][whs]?$/i.test(side) ? side[0].toUpperCase() : null);
  if (sides.length !== 2 || !sides.every(side => ["W", "H", "S"].includes(side))) return null;
  return (orientation === "cis" ? "c" : "t") + sides.join("");
}

function parseRnaview(body, model) {
  const row = /^\s*\d+_\d+,\s*([^:\s]?):\s*([+-]?\d+\.?[A-Za-z]?)\s+(\S+)\s+([+-]?\d+\.?[A-Za-z]?)\s*([^:\s]?):\s*(.*?)\s*$/;
  let section = false;
  let recognized = false;
  const results = [];
  for (const [index, raw] of body.split(/\r?\n/).entries()) {
    if (raw.trim() === "BEGIN_base-pair") {
      section = recognized = true;
      continue;
    }
    if (raw.trim() === "END_base-pair") {
      section = false;
      continue;
    }
    if (!section || !raw.trim()) continue;
    const match = row.exec(raw);
    if (!match) {
      results.push({backend: "RNAView", line: index + 1, raw, family: null, endpoints: null});
      continue;
    }
    const [, left, a, bases, b, right, label] = match;
    if (label === "stacked") continue;
    const category = /^(\S+\/\S+)\s+(cis|tran|trans)\b/.exec(label);
    const edges = category?.[1].replaceAll("+", "W").replaceAll("-", "W");
    results.push({
      backend: "RNAView", raw, line: index + 1, family: family(edges, category?.[2]),
      bases, flagged: label.includes("!"),
      endpoints: [endpoint(left, a, model), endpoint(right, b, model)],
    });
  }
  if (!recognized) throw new Error("RNAView report is missing BEGIN_base-pair.");
  return results;
}

function parseMcAnnotate(body, initialModel, modelOrder) {
  const row = /^\s*((?:'[0-9]'|[A-Za-z])?[+-]?\d+(?:\.[A-Za-z])?)-((?:'[0-9]'|[A-Za-z])?[+-]?\d+(?:\.[A-Za-z])?)\s*:\s*(.*)$/;
  const results = [];
  let section = false;
  let modelIndex = Math.max(0, modelOrder.indexOf(initialModel)) - 1;
  let seenSection = false;
  const decode = (token, model) => {
    const match = /^('[0-9]'|[A-Za-z])?(.*)$/.exec(token);
    return endpoint(match[1]?.replaceAll("'", ""), match[2], model);
  };
  for (const [index, raw] of body.split(/\r?\n/).entries()) {
    if (raw.startsWith("Residue conformations")) {
      modelIndex += 1;
      section = false;
    }
    if (raw.startsWith("Base-pairs ")) {
      seenSection = section = true;
      continue;
    }
    if (!section || !raw.trim()) continue;
    const match = row.exec(raw);
    if (!match) {
      results.push({backend: "MC-Annotate", line: index + 1, raw, family: null, endpoints: null});
      continue;
    }
    const [, a, b, detail] = match;
    const [bases, edges] = detail.trim().split(/\s+/);
    const orientation = /\b(cis|trans)\b/.exec(detail);
    const model = modelOrder[Math.max(0, modelIndex)] ?? null;
    results.push({
      backend: "MC-Annotate", raw, line: index + 1, family: family(edges, orientation?.[1]),
      bases, flagged: /\bbhbond\b/.test(detail),
      endpoints: [decode(a, model), decode(b, model)],
    });
  }
  if (!seenSection) throw new Error("MC-Annotate report is missing its Base-pairs section.");
  return results;
}

function classify(sources) {
  const left = sources.filter(source => source.backend === "RNAView");
  const right = sources.filter(source => source.backend === "MC-Annotate");
  if (!left.length) return "mcannotate_only";
  if (!right.length) return "rnaview_only";
  const families = records => [...new Set(records.map(record => record.orientedFamily))].sort().join(",");
  if (sources.some(source => source.orientedFamily === null)) return "unclassified";
  return families(left) === families(right) ? "same_family" : "other_family";
}

export function buildDataset({pdb, rnaview, mcannotate, title = "Structure", annotationModel}) {
  const coordinates = parsePdb(pdb);
  const {modelOrder} = coordinates;
  const model = annotationModel ?? modelOrder[0];
  if (!modelOrder.includes(model)) throw new Error("Annotation model is absent from the PDB.");
  const rows = [
    ...(rnaview === undefined ? [] : parseRnaview(rnaview, model)),
    ...(mcannotate === undefined ? [] : parseMcAnnotate(mcannotate, model, modelOrder)),
  ];
  const byEndpoint = new Map();
  for (const residue of coordinates.residues) {
    const key = endpointKey(residue);
    if (!byEndpoint.has(key)) byEndpoint.set(key, []);
    byEndpoint.get(key).push(residue);
  }
  const pairs = new Map();
  for (const row of rows) {
    const endpointMatches = row.endpoints?.map(pos => pos && byEndpoint.get(endpointKey(pos))) ?? [];
    const endpoints = row.endpoints?.filter(Boolean) ?? [];
    if (endpointMatches.length !== 2 || endpointMatches.some(matches => matches?.length !== 1)) {
      pairs.set("unresolved:" + row.backend + ":" + row.line, {
        id: "unresolved:" + row.backend + ":" + row.line,
        state: "unresolved", endpoints, residues: [], sources: [row],
      });
      continue;
    }
    const [a, b] = endpointMatches.map(([r]) => r);
    const aKey = residueKey(a);
    const bKey = residueKey(b);
    const reverse = aKey > bKey;
    const id = JSON.stringify(reverse ? [bKey, aKey] : [aKey, bKey]);
    if (!pairs.has(id)) pairs.set(id, {id, endpoints: reverse ? [b, a] : [a, b], residues: reverse ? [b, a] : [a, b], sources: []});
    const orientedFamily = reverse && row.family ? row.family[0] + row.family[2] + row.family[1] : row.family;
    pairs.get(id).sources.push({...row, orientedFamily});
  }
  for (const pair of pairs.values()) {
    if (!pair.state) pair.state = classify(pair.sources);
  }
  return {
    schema: "rna3d.bpviewer/v1", title, ...coordinates, pairs: Array.from(pairs.values()),
    backends: {rnaview: rnaview !== undefined, mcannotate: mcannotate !== undefined},
  };
}
