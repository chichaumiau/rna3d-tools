"use strict";

window.RNAML = (() => {
  const children = (node, name) => [...(node?.children ?? [])].filter((child) => child.localName === name);
  const child = (node, name) => children(node, name)[0];
  const text = (node, name) => child(node, name)?.textContent.trim() ?? "";
  const words = (value) => value.trim().split(/\s+/u).filter(Boolean);
  const key = (...parts) => JSON.stringify(parts);

  function check(condition, message) {
    if (!condition) throw new Error(message);
  }

  function integer(value, label) {
    check(/^-?\d+$/u.test(value) && Number.isSafeInteger(Number(value)), `Invalid ${label}: ${value}`);
    return Number(value);
  }

  function point(value) {
    const parts = words(value);
    check(parts.length === 2 && parts.every((part) => /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/iu.test(part)),
      `Invalid two-dimensional coordinates: ${value}`);
    const xy = parts.map(Number);
    check(xy.every((coordinate) => Number.isFinite(coordinate) && Math.abs(coordinate) <= 1e9),
      `Out-of-range display coordinates: ${value}`);
    return [xy[0], -xy[1]];
  }

  function locate(node, defaultMolecule, endpoint) {
    const base = endpoint ? child(child(node, endpoint), "base-id") : child(node, "base-id");
    const molecule = child(base, "molecule-id")?.getAttribute("ref") || defaultMolecule;
    check(molecule, "A cross-molecule annotation is missing a molecule reference");
    const model = child(base, "model-id")?.getAttribute("ref") || null;
    return {molecule, model, position: integer(text(base, "position"), "RNAML position")};
  }

  function sequence(molecule) {
    const id = molecule.getAttribute("id");
    check(id, "A molecule is missing its ID");
    const seq = child(molecule, "sequence");
    const codes = Array.from(text(seq, "seq-data").replace(/\s+/gu, ""));
    check(codes.length > 0, `Molecule ${id} has no sequence`);
    const numbering = child(seq, "numbering-system");
    const range = child(numbering, "numbering-range");
    const start = range ? integer(text(range, "start"), "numbering start") : 1;
    if (range) {
      check(integer(text(range, "end"), "numbering end") - start + 1 === codes.length,
        `Molecule ${id} has an inconsistent numbering range`);
    }
    const tableNode = child(seq, "numbering-table");
    const table = tableNode ? words(tableNode.textContent) : null;
    check(!table || table.length === codes.length, `Molecule ${id} has an inconsistent numbering table`);
    const directNumbering = table && numbering?.getAttribute("used-in-file") === "true";
    const declaredChain = molecule.getAttribute("chain");
    const residues = codes.map((base, index) => {
      const original = table?.[index] ?? String(start + index);
      const position = directNumbering ? integer(original, "used-in-file numbering") : start + index;
      return {base, original, position, chain: declaredChain, insertion: null, component: null, modifiedType: null};
    });
    const byPosition = new Map(residues.map((residue) => [residue.position, residue]));
    check(byPosition.size === residues.length, `Molecule ${id} has duplicate RNAML positions`);
    const annotations = child(seq, "seq-annotation");
    for (const modification of children(annotations, "modification")) {
      const ref = locate(modification, id);
      const residue = byPosition.get(ref.position);
      check(ref.molecule === id && residue, `Invalid modification in molecule ${id}`);
      residue.modifiedType = text(modification, "modified-type");
      residue.component = residue.modifiedType;
    }
    return {id, residues, byPosition, declaredChain, models: children(child(molecule, "structure"), "model")};
  }

  function applyIdentity(molecules, sidecar) {
    check(sidecar.schema_version === 1 && Number.isSafeInteger(sidecar.model) && Array.isArray(sidecar.residues),
      "Expected an RNAView 3.0 residue identity JSON file");
    check(molecules.every((molecule, index) => molecule.id === String(index + 1) && molecule.models.length === 1),
      "This RNAView identity format requires numbered molecules and one model per molecule");
    const identity = [...sidecar.residues].sort((a, b) => a?.index - b?.index);
    check(identity.length === molecules.reduce((sum, molecule) => sum + molecule.residues.length, 0),
      "RNAView identities and RNAML residue counts differ");
    let offset = 0;
    const identities = new Set();
    const chains = new Set();
    for (const molecule of molecules) {
      const chain = identity[offset]?.chain;
      check(typeof chain === "string" && !chains.has(chain), "RNAView molecule order and chain boundaries disagree");
      chains.add(chain);
      for (const residue of molecule.residues) {
        const entry = identity[offset++];
        const component = typeof entry?.residue_name === "string" ? entry.residue_name.trim() : "";
        const rnamlComponent = component === "PSU" && entry.base === "P" ? "P" : component;
        check(entry?.index === offset && entry.chain === chain && Number.isSafeInteger(entry.resseq)
          && String(entry.resseq) === residue.original && entry.base === residue.base
          && (entry.insertion_code === null || typeof entry.insertion_code === "string")
          && component && (!residue.component || component === residue.component || rnamlComponent === residue.component),
        `RNAView identity disagrees at sequence index ${offset}`);
        const id = key(chain, entry.resseq, entry.insertion_code);
        check(!identities.has(id), `Duplicate RNAView source residue at sequence index ${offset}`);
        identities.add(id);
        residue.chain = chain;
        residue.insertion = entry.insertion_code;
        residue.component = component;
      }
    }
    return {schema_version: 1, model: sidecar.model, residues: identity.map((entry) => ({
      index: entry.index, chain: entry.chain, resseq: entry.resseq, insertion_code: entry.insertion_code,
      residue_name: entry.residue_name, base: entry.base,
    }))};
  }

  function positioned(model, molecule, modelIndex) {
    const modelId = model.getAttribute("id") || String(modelIndex + 1);
    const records = new Map();
    const displays = children(model, "secondary-structure-display");
    check(displays.length <= 1, `Multiple coordinate displays in model ${modelId}`);
    for (const record of children(displays[0], "ss-base-coord")) {
      const ref = locate(record, molecule.id);
      const residue = molecule.byPosition.get(ref.position);
      check(ref.molecule === molecule.id && (!ref.model || ref.model === modelId) && residue,
        `Display coordinates reference an unknown residue in molecule ${molecule.id}`);
      const coordinates = child(record, "coordinates");
      const [x, y] = point(coordinates?.textContent ?? "");
      const id = key(molecule.id, modelIndex, ref.position);
      check(!records.has(ref.position), `Duplicate display coordinates for ${id}`);
      records.set(ref.position, {...residue, id, molecule: molecule.id, model: modelId, x, y,
        initialX: x, initialY: y, initialText: coordinates.textContent, coordinates, glycosyl: null});
    }
    for (const annotation of children(child(model, "str-annotation"), "base-conformation")) {
      const ref = locate(annotation, molecule.id);
      const residue = records.get(ref.position);
      if (ref.molecule === molecule.id && residue) residue.glycosyl = text(annotation, "glycosyl");
    }
    return {model, modelId, molecule, records};
  }

  function diagram(root, models, molecules, index) {
    const byMolecule = new Map(models.map((model) => [model.molecule.id, model]));
    const knownMolecules = new Map(molecules.map((molecule) => [molecule.id, molecule]));
    const residues = models.flatMap(({records, molecule}) => molecule.residues
      .map(({position}) => records.get(position)).filter(Boolean));
    const edges = [];
    const helices = [];
    let missingInteractions = 0;
    function find(ref, annotation) {
      check(knownMolecules.get(ref.molecule)?.byPosition.has(ref.position),
        `Unknown ${annotation} endpoint in molecule ${ref.molecule} at position ${ref.position}`);
      const model = byMolecule.get(ref.molecule);
      return model && (!ref.model || model.modelId === ref.model) ? model.records.get(ref.position) : undefined;
    }
    for (const {molecule, records} of models) {
      let previous = null;
      for (const residue of molecule.residues) {
        const current = records.get(residue.position);
        if (previous && current) edges.push({id: `backbone-${edges.length}`, kind: "backbone", a: previous, b: current});
        previous = current;
      }
    }
    function readAnnotations(container, molecule) {
      for (const pair of children(container, "base-pair")) {
        const left = locate(pair, molecule, "base-id-5p");
        const right = locate(pair, molecule, "base-id-3p");
        const a = find(left, "pair");
        const b = find(right, "pair");
        if (!a || !b) {
          missingInteractions++;
          continue;
        }
        edges.push({id: `pair-${edges.length}`, kind: "pair", a, b, left: text(pair, "edge-5p"),
          right: text(pair, "edge-3p"), orientation: text(pair, "bond-orientation"),
          comment: pair.getAttribute("comment") || ""});
      }
      for (const helix of children(container, "helix")) {
        const left = locate(helix, molecule, "base-id-5p");
        const right = locate(helix, molecule, "base-id-3p");
        find(left, "helix");
        find(right, "helix");
        const length = integer(text(helix, "length"), "helix length");
        const first = knownMolecules.get(left.molecule).residues;
        const second = knownMolecules.get(right.molecule).residues;
        const a = first.findIndex((residue) => residue.position === left.position);
        const b = second.findIndex((residue) => residue.position === right.position);
        check(length > 0 && a + length <= first.length && b - length + 1 >= 0, "Helix endpoints exceed the sequence");
        const members = new Set();
        for (let step = 0; step < length; step++) {
          const x = find({...left, position: first[a + step].position}, "helix");
          const y = find({...right, position: second[b - step].position}, "helix");
          if (x) members.add(x);
          if (y) members.add(y);
        }
        if (members.size) helices.push({name: helix.getAttribute("id") || "Helix", members: [...members]});
      }
    }
    for (const model of models) readAnnotations(child(model.model, "str-annotation"), model.molecule.id);
    for (const interactions of children(root, "interactions")) readAnnotations(child(interactions, "str-annotation"), null);
    const label = models.length === 1 ? `Molecule ${models[0].molecule.id} · model ${models[0].modelId}` : `View ${index + 1}`;
    return {label, residues, edges, helices, missingInteractions};
  }

  function parse(source, sidecar = null) {
    check(typeof source === "string" && source.length <= 32 * 1024 * 1024, "RNAML exceeds the 32 MiB text limit");
    const doc = new DOMParser().parseFromString(source, "application/xml");
    check(doc.documentElement.localName === "rnaml" && !doc.getElementsByTagName("parsererror").length,
      "Invalid RNAML XML");
    check(!doc.doctype?.internalSubset && !/<!DOCTYPE[^>]*\[/iu.test(source), "RNAML internal DTD subsets are unsupported");
    const root = doc.documentElement;
    const molecules = children(root, "molecule").map(sequence);
    check(molecules.length && new Set(molecules.map(({id}) => id)).size === molecules.length,
      "RNAML must contain uniquely identified molecules");
    const identity = sidecar ? applyIdentity(molecules, sidecar) : null;
    const modelGroups = molecules.map((molecule) => molecule.models.map((model, index) => positioned(model, molecule, index)));
    const displays = [];
    for (let i = 0; i < Math.max(...modelGroups.map((group) => group.length)); i++) {
      const models = modelGroups.map((group) => group[i] ?? (group.length === 1 ? group[0] : null)).filter(Boolean);
      if (models.some(({records}) => records.size)) displays.push(diagram(root, models, molecules, i));
    }
    check(displays.length > 0, "No existing RNAML two-dimensional display coordinates were found");
    return {doc, displays, identity};
  }

  function serialize(project) {
    for (const view of project.displays) {
      for (const residue of view.residues) {
        const {coordinates, x, y, initialX, initialY, initialText} = residue;
        const value = x === initialX && y === initialY ? initialText : `${x} ${-y}`;
        if (coordinates.textContent !== value) coordinates.textContent = value;
      }
    }
    return new XMLSerializer().serializeToString(project.doc);
  }

  return {parse, serialize};
})();
