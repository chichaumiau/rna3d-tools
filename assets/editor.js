"use strict";

(() => {
  const byID = (id) => document.getElementById(id);
  const svg = byID("drawing");
  const chooseView = byID("view");
  const chooseHelix = byID("helix");
  const undo = byID("undo");
  const redo = byID("redo");
  const status = byID("status");
  let project = null;
  let renderer = null;
  let viewIndex = 0;
  let selected = new Set();
  let residueIDs = new Map();
  let groups = new Map();
  let histories = [];
  let drag = null;
  let inputGeneration = 0;
  let name = "drawing";
  let printFrame = null;

  const view = () => project.displays[viewIndex];
  const history = () => histories[viewIndex];

  function inform(message, error = false) {
    status.textContent = message;
    status.dataset.error = error;
  }

  function buttons() {
    undo.disabled = !project || !history().undo.length;
    redo.disabled = !project || !history().redo.length;
  }

  function select(helix, residue) {
    if (helix) {
      chooseHelix.value = String(view().helices.indexOf(helix));
      selected = new Set(helix.members);
      byID("selection").textContent = `${helix.name} · ${selected.size} residues`;
    } else {
      chooseHelix.value = "";
      selected = new Set(residue ? [residue] : []);
      byID("selection").textContent = residue ? RNAMLDraw.description(residue) : "";
    }
    renderer.markSelection(selected);
  }

  function show(index) {
    finishDrag(false);
    viewIndex = index;
    const current = view();
    chooseView.value = String(index);
    renderer = RNAMLDraw.create(svg, current);
    renderer.setNumbers(byID("numbers").checked);
    residueIDs = new Map(current.residues.map((residue) => [residue.id, residue]));
    groups = new Map();
    chooseHelix.replaceChildren(new Option("Select a helix", ""));
    current.helices.forEach((helix, index) => {
      chooseHelix.add(new Option(`${helix.name} (${helix.members.length})`, String(index)));
      for (const residue of helix.members) {
        if (!groups.has(residue)) groups.set(residue, helix);
      }
    });
    chooseHelix.disabled = !current.helices.length;
    select(null);
    buttons();
    const pairs = current.edges.filter(({kind}) => kind === "pair").length;
    const chainInfo = project.identity ? " · RNAView source identities attached" : "";
    const missing = current.missingInteractions ? ` · ${current.missingInteractions} pairs outside this display` : "";
    inform(`${current.residues.length} residues · ${pairs} pairs · ${current.helices.length} helices${chainInfo}${missing}`);
  }

  function load(source, title, identity = null, active = 0) {
    const next = RNAML.parse(source, identity);
    if (!Number.isSafeInteger(active) || !next.displays[active]) throw new Error("Invalid saved display selection");
    finishDrag(false);
    project = next;
    name = title.replace(/(?:\.rnamlview\.json|\.rnaml|\.xml)$/iu, "") || "drawing";
    histories = project.displays.map(() => ({undo: [], redo: []}));
    chooseView.replaceChildren(...project.displays.map(({label}, index) => new Option(label, String(index))));
    chooseView.parentElement.hidden = project.displays.length === 1;
    byID("empty").hidden = true;
    byID("workspace").hidden = false;
    byID("actions").disabled = false;
    byID("identity").disabled = Boolean(project.identity);
    byID("filename").textContent = name;
    show(active);
  }

  function output(content, filename, type) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function position(event, inverse) {
    return new DOMPoint(event.clientX, event.clientY).matrixTransform(inverse);
  }

  function apply(entries, which) {
    for (const entry of entries) [entry.residue.x, entry.residue.y] = entry[which];
    renderer.paint();
  }

  function move(event) {
    if (drag?.pointer !== event.pointerId) return;
    const p = position(event, drag.inverse);
    const dx = p.x - drag.start.x;
    const dy = p.y - drag.start.y;
    if (!Number.isFinite(dx + dy) || drag.entries.some(({before: [x, y]}) =>
      Math.abs(x + dx) > 1e9 || Math.abs(y + dy) > 1e9)) return;
    for (const entry of drag.entries) entry.after = [entry.before[0] + dx, entry.before[1] + dy];
    apply(drag.entries, "after");
  }

  function finishDrag(save) {
    if (!drag) return;
    if (save && drag.entries.some((entry) => entry.before[0] !== entry.after[0] || entry.before[1] !== entry.after[1])) {
      const {undo, redo} = history();
      undo.push(drag.entries);
      if (undo.length > 100) undo.shift();
      redo.length = 0;
    } else if (!save) {
      apply(drag.entries, "before");
    }
    drag = null;
    buttons();
  }

  svg.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || drag || !event.isPrimary) return;
    const node = event.target.closest("[data-residue]");
    const residue = residueIDs.get(node?.dataset.residue);
    if (!residue) return;
    const explicit = chooseHelix.value ? view().helices[Number(chooseHelix.value)] : null;
    const helix = explicit?.members.includes(residue) ? explicit : groups.get(residue);
    select(helix, residue);
    const inverse = svg.getScreenCTM().inverse();
    drag = {pointer: event.pointerId, inverse, start: position(event, inverse), entries: Array.from(selected, (residue) => {
      const xy = [residue.x, residue.y];
      return {residue, before: xy, after: xy};
    })};
    svg.setPointerCapture(event.pointerId);
  });
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerup", (event) => {
    if (drag?.pointer !== event.pointerId) return;
    move(event);
    finishDrag(true);
  });
  svg.addEventListener("pointercancel", (event) => {
    if (drag?.pointer === event.pointerId) finishDrag(false);
  });
  svg.addEventListener("lostpointercapture", (event) => {
    if (drag?.pointer === event.pointerId) finishDrag(false);
  });

  function replay(from, to, which) {
    if (!project) return;
    finishDrag(false);
    const entries = history()[from].pop();
    if (!entries) return;
    apply(entries, which);
    history()[to].push(entries);
    buttons();
  }

  undo.addEventListener("click", () => replay("undo", "redo", "before"));
  redo.addEventListener("click", () => replay("redo", "undo", "after"));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") finishDrag(false);
    if ((!event.ctrlKey && !event.metaKey) || event.key.toLowerCase() !== "z" || !project) return;
    event.preventDefault();
    if (event.shiftKey) replay("redo", "undo", "after");
    else replay("undo", "redo", "before");
  });
  byID("open").addEventListener("change", async (event) => {
    const input = event.currentTarget;
    const [file] = input.files;
    input.value = "";
    if (!file) return;
    const generation = ++inputGeneration;
    try {
      if (file.size > 40 * 1024 * 1024) throw new Error("The file exceeds 40 MiB");
      const source = await file.text();
      if (generation !== inputGeneration) return;
      if (!source.trimStart().startsWith("{")) return load(source, file.name);
      const data = JSON.parse(source);
      if (data.format !== "rnamlview" || data.version !== 1) throw new Error("Unknown RNAMLview project format");
      load(data.rnaml, file.name, data.identity ?? null, data.view);
    } catch (error) {
      if (generation === inputGeneration) inform(error.message, true);
    }
  });
  byID("identity").addEventListener("change", async (event) => {
    const input = event.currentTarget;
    const [file] = input.files;
    input.value = "";
    if (!file || !project) return;
    const generation = ++inputGeneration;
    try {
      if (file.size > 64 * 1024 * 1024) throw new Error("The identity file exceeds 64 MiB");
      const identity = JSON.parse(await file.text());
      if (generation !== inputGeneration) return;
      finishDrag(false);
      load(RNAML.serialize(project), name, identity, viewIndex);
    } catch (error) {
      if (generation === inputGeneration) inform(error.message, true);
    }
  });
  byID("demo").addEventListener("click", () => {
    inputGeneration++;
    load(window.RNAML_EXAMPLE, "1EHZ", window.RNAML_IDENTITY);
  });
  byID("save").addEventListener("click", () => {
    finishDrag(false);
    const content = JSON.stringify({format: "rnamlview", version: 1, rnaml: RNAML.serialize(project),
      identity: project.identity, view: viewIndex});
    output(content, `${name}.rnamlview.json`, "application/json");
  });
  byID("export-rnaml").addEventListener("click", () => {
    finishDrag(false);
    output(RNAML.serialize(project), `${name}.rnaml`, "application/xml");
  });
  byID("export-svg").addEventListener("click", () => {
    finishDrag(false);
    output(renderer.svgText(), `${name}.svg`, "image/svg+xml");
  });
  byID("print").addEventListener("click", () => window.print());
  window.addEventListener("beforeprint", () => {
    if (!renderer) return;
    finishDrag(false);
    printFrame = svg.getAttribute("viewBox");
    renderer.fit();
  });
  window.addEventListener("afterprint", () => {
    if (printFrame) svg.setAttribute("viewBox", printFrame);
    printFrame = null;
  });
  byID("fit").addEventListener("click", () => renderer.fit());
  byID("numbers").addEventListener("change", (event) => renderer.setNumbers(event.target.checked));
  chooseView.addEventListener("change", () => show(Number(chooseView.value)));
  chooseHelix.addEventListener("change", () => select(chooseHelix.value ? view().helices[Number(chooseHelix.value)] : null));
})();
