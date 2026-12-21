import {address, createSelectionResolver, queryPairs, residueKey, schema} from "./selection.mjs";

const labels = {
  same_family: "Same family",
  other_family: "Different family",
  rnaview_only: "RNAView only",
  mcannotate_only: "MC-Annotate only",
  unclassified: "Family unspecified",
  unresolved: "Unresolved coordinates",
};
const byId = id => document.getElementById(id);
const baseStyle = {sphere: {radius: 0.27}};
const highlightStyle = {sphere: {radius: 0.39, color: 0xe9ba54}};

async function start() {
  const response = await fetch("/dataset.json");
  if (!response.ok) throw new Error("Cannot read the local dataset.");
  const data = await response.json();
  const viewer = window.$3Dmol.createViewer(byId("viewer"), {backgroundColor: "#151c18"});
  const atomsById = new Map(data.atoms.map(atom => [atom.id, atom]));
  const residuesByKey = new Map(data.residues.map(residue => [residueKey(residue), residue]));
  const resolveSelection = createSelectionResolver(data);
  let currentModel;
  let activePair;
  let selected = null;
  let renderedModel = null;
  let serialByAtom = new Map();

  byId("title").textContent = data.title;
  const sources = [data.backends.rnaview && "RNAView", data.backends.mcannotate && "MC-Annotate"].filter(Boolean);
  byId("source-count").textContent = sources.length ? sources.join(" / ") : "Coordinates only";
  for (const model of data.modelOrder) {
    const option = document.createElement("option");
    option.value = model;
    option.textContent = model;
    byId("model-number").append(option);
  }

  function dispatchSelection(message) {
    selected = resolveSelection(message);
    if (selected.residues.length && selected.residues.every(r => r.model === selected.residues[0].model) &&
        selected.residues[0].model !== currentModel) {
      loadModel(selected.residues[0].model);
    }
    paintSelection();
    const selectedAddresses = selected.residues.map(address).join(", ");
    const stats = selected.atoms.length + " atoms" +
      (selected.unresolved.length ? " / " + selected.unresolved.length + " unresolved" : "");
    byId("selection").textContent = selectedAddresses ? selectedAddresses + " / " + stats : stats;
    window.dispatchEvent(new CustomEvent("rna3d:selection", {detail: selected}));
    return selected;
  }

  function makeSelection(residues, origin) {
    return {schema, structure: data.structure, origin, residues};
  }

  function pick(atom) {
    const source = atomsById.get(atom.bpId);
    const residue = source && residuesByKey.get(source.residueKey);
    if (!residue) return;
    activePair = null;
    dispatchSelection(makeSelection([residue], "3d"));
    showRaw(data.pairs.filter(pair => pair.residues.some(r => residueKey(r) === source.residueKey)));
    renderPairs();
  }

  function loadModel(number) {
    currentModel = number;
    byId("model-number").value = number;
    viewer.removeAllModels();
    renderedModel = viewer.addModel();
    serialByAtom = new Map();
    const atoms = [];
    for (const atom of data.atoms) {
      const residue = residuesByKey.get(atom.residueKey);
      if (residue.model !== number) continue;
      const [x, y, z] = atom.xyz;
      const serial = atoms.length + 1;
      serialByAtom.set(atom.id, serial);
      atoms.push({
        x, y, z, elem: atom.element, atom: atom.name, chain: residue.authChain,
        resi: Number(residue.authSequence), serial, bpId: atom.id,
      });
    }
    renderedModel.addAtoms(atoms);
    renderedModel.setClickable({}, true, pick);
    paintSelection();
    viewer.zoomTo();
    viewer.render();
  }

  function paintSelection() {
    if (renderedModel === null) return;
    renderedModel.setStyle({}, baseStyle);
    const serials = (selected?.atoms ?? []).map(id => serialByAtom.get(id)).filter(Boolean);
    if (serials.length) renderedModel.setStyle({serial: serials}, highlightStyle);
    viewer.render();
  }

  function showRaw(pairs) {
    const box = byId("annotation");
    box.replaceChildren();
    for (const pair of pairs) {
      for (const row of pair.sources) {
        const line = document.createElement("div");
        line.className = "source-row";
        const tag = document.createElement("span");
        tag.textContent = row.backend + " / line " + row.line;
        const raw = document.createElement("code");
        raw.textContent = row.raw;
        line.append(tag, raw);
        box.append(line);
      }
    }
  }

  function renderPairs() {
    const query = byId("query").value;
    const list = queryPairs(data, query, byId("filter").value);
    byId("pair-count").textContent = list.length + " rows";
    const elements = document.createDocumentFragment();
    for (const pair of list) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("aria-pressed", String(activePair === pair.id));
      const name = document.createElement("span");
      name.className = "pair-address";
      name.textContent = pair.endpoints.map(address).join(" / ") || "Unmapped row";
      const status = document.createElement("span");
      status.className = "pair-state";
      status.textContent = labels[pair.state];
      button.append(name, status);
      button.addEventListener("click", () => {
        activePair = pair.id;
        dispatchSelection(makeSelection(pair.residues, "2d"));
        if (!pair.residues.length) byId("selection").textContent = "Pair endpoints could not be resolved";
        showRaw([pair]);
        for (const control of byId("pairs").querySelectorAll("button"))
          control.setAttribute("aria-pressed", String(control === button));
      });
      item.append(button);
      elements.append(item);
    }
    byId("pairs").replaceChildren(elements);
  }

  byId("query").addEventListener("input", renderPairs);
  byId("filter").addEventListener("change", renderPairs);
  byId("model-number").addEventListener("change", event => loadModel(Number(event.target.value)));
  byId("fit").addEventListener("click", () => { viewer.zoomTo(); viewer.render(); });
  byId("clear").addEventListener("click", () => {
    activePair = null;
    dispatchSelection(makeSelection([], "2d"));
    showRaw([]);
    renderPairs();
  });
  loadModel(data.modelOrder[0]);
  renderPairs();
  window.bpviewer = Object.freeze({
    schema,
    structure: data.structure,
    setSelection: dispatchSelection,
    getSelection: () => selected,
    projectAtom(id) {
      if (!serialByAtom.has(id)) return null;
      const [x, y, z] = atomsById.get(id).xyz;
      return viewer.modelToScreen({x, y, z});
    },
  });
}

start().catch(error => {
  byId("source-count").textContent = "Unable to show structure";
  byId("render-note").textContent = error.message;
  console.error(error);
});
