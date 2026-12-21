"use strict";

const svg = document.querySelector("#viewport");
const fileInput = document.querySelector("#open");
const info = document.querySelector("#selection");
const detail = document.querySelector("#residue-detail");
const error = document.querySelector("#error");
const layerControls = [...document.querySelectorAll("[data-layer]")];
const layerIds = [...layerControls.map((control) => control.dataset.layer)];
const state = {graph: null, nodes: new Map(), scale: 1, x: 0, y: 0, selected: null};
let latestFile = 0;
let drag = null;
let skipClick = false;

function requireDrawing(value) {
  if (!value || !value.canvas || !Array.isArray(value.residues) || !Array.isArray(value.edges)) {
    throw new Error("Expected a layout with canvas, residues and edges.");
  }
  for (const key of ["width", "height", "font_size"]) {
    if (!Number.isFinite(value.canvas[key]) || value.canvas[key] <= 0) {
      throw new Error("Invalid canvas format.");
    }
  }
  const nodes = new Map();
  for (const node of value.residues) {
    if (!node || typeof node.id !== "string" || !node.id || nodes.has(node.id)
        || typeof node.label !== "string" || !node.label
        || !Number.isFinite(node.x) || !Number.isFinite(node.y)) {
      throw new Error("Invalid or repeated residue record.");
    }
    if (node.x < 0 || node.y < 0 || node.x > value.canvas.width || node.y > value.canvas.height) {
      throw new Error("Residue is outside the declared canvas.");
    }
    nodes.set(node.id, node);
  }
  if (!nodes.size) throw new Error("No positioned residues.");
  const edges = new Set();
  for (const edge of value.edges) {
    if (!edge || typeof edge.id !== "string" || !edge.id || edges.has(edge.id)
        || typeof edge.kind !== "string" || !edge.kind || edge.source === edge.target
        || !nodes.has(edge.source) || !nodes.has(edge.target)) {
      throw new Error("Invalid edge or unknown residue endpoint.");
    }
    edges.add(edge.id);
  }
  return nodes;
}

function svgElement(tag, attributes = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

function render() {
  if (!state.graph) return;
  const {graph, selected} = state;
  const group = svgElement("g", {id: "camera", transform: cameraTransform()});
  const layers = new Map();
  for (const key of layerIds) {
    const control = layerControls.find((entry) => entry.dataset.layer === key);
    const layer = svgElement("g", {"data-drawing-layer": key, display: control.checked ? "inline" : "none"});
    layers.set(key, layer);
    group.append(layer);
  }
  for (const edge of graph.edges) {
    const source = state.nodes.get(edge.source);
    const target = state.nodes.get(edge.target);
    const key = ["backbone", "pair", "stacking"].includes(edge.kind) ? edge.kind : "other";
    const line = svgElement("line", {
      class: "edge " + key,
      "data-edge": edge.id,
      "data-source": edge.source,
      "data-target": edge.target,
      "data-kind": edge.kind,
      "data-pseudoknot": edge.pseudoknot === true,
      x1: source.x, y1: source.y, x2: target.x, y2: target.y,
    });
    layers.get(key).append(line);
  }
  for (const node of graph.residues) {
    const chosen = selected === node.id;
    const mark = svgElement("g", {
      class: "node", "data-residue": node.id, "data-x": node.x, "data-y": node.y,
      "data-selected": chosen, role: "button", tabindex: "0",
      "aria-label": node.id + " " + node.label, "aria-pressed": chosen,
    });
    const radius = graph.canvas.font_size * 0.52;
    mark.append(svgElement("circle", {cx: node.x, cy: node.y, r: radius}));
    const label = svgElement("text", {
      x: node.x, y: node.y, "font-size": graph.canvas.font_size,
      "text-anchor": "middle", "dominant-baseline": "central",
    });
    label.textContent = node.label;
    mark.append(label);
    layers.get("residue").append(mark);
  }
  svg.replaceChildren(group);
  document.querySelector("#zoom-value").textContent = Math.round(state.scale * 100) + "%";
  syncSelection();
}

function cameraTransform() {
  return "translate(" + state.x + " " + state.y + ") scale(" + state.scale + ")";
}

function syncSelection() {
  const chosen = state.nodes.get(state.selected);
  info.textContent = chosen ? chosen.id : "Select a residue";
  detail.hidden = !chosen;
  document.querySelector("#clear").disabled = !chosen;
  if (chosen) {
    document.querySelector("#label-value").textContent = chosen.label;
    document.querySelector("#chain-value").textContent = chosen.chain ?? "Unspecified";
    const position = document.querySelector("#position-value");
    position.textContent = [chosen.x, chosen.y].map((value) => Number(value.toFixed(6))).join(", ");
    position.title = chosen.x + ", " + chosen.y;
  }
}

function install(graph, title, hint = "") {
  const nodes = requireDrawing(graph);
  state.graph = graph;
  state.nodes = nodes;
  state.x = 0;
  state.y = 0;
  state.scale = 1;
  state.selected = null;
  svg.setAttribute("viewBox", "0 0 " + graph.canvas.width + " " + graph.canvas.height);
  const titleNode = document.querySelector("#dataset");
  const caption = document.createElement("span");
  caption.textContent = hint;
  titleNode.replaceChildren(document.createTextNode(title), caption);
  document.querySelector("#counts").textContent = nodes.size + " residues / " + graph.edges.length + " edges";
  error.hidden = true;
  render();
  svg.dataset.ready = "true";
}

function fileError(message) {
  error.hidden = false;
  error.textContent = message;
}

fileInput.addEventListener("change", async () => {
  const file = fileInput.files[0];
  if (!file) return;
  const req = ++latestFile;
  try {
    const graph = JSON.parse(await file.text());
    if (latestFile === req) install(graph, graph.annotation_source?.pdb_id ?? file.name);
  } catch (failure) {
    if (latestFile === req) fileError(failure.message);
  } finally {
    if (latestFile === req) fileInput.value = "";
  }
});

function cameraChanged() {
  const camera = svg.firstElementChild;
  if (!camera) return;
  // Navigation changes the camera only. Leave the actual residue and edge
  // elements in place, including keyboard focus and layer visibility.
  camera.setAttribute("transform", cameraTransform());
  const zoomValue = document.querySelector("#zoom-value");
  const text = Math.round(state.scale * 100) + "%";
  if (zoomValue.textContent !== text) zoomValue.textContent = text;
}

function viewportPoint(x, y) {
  return new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
}

function zoom(factor, anchor = null) {
  if (!state.graph) return;
  const {width, height} = state.graph.canvas;
  const point = anchor ?? {x: width / 2, y: height / 2};
  const scale = Math.min(8, Math.max(0.25, state.scale * factor));
  const ratio = scale / state.scale;
  state.x = point.x - (point.x - state.x) * ratio;
  state.y = point.y - (point.y - state.y) * ratio;
  state.scale = scale;
  cameraChanged();
}

function pan(x, y) {
  state.x += x;
  state.y += y;
  cameraChanged();
}

function fit() {
  state.x = 0;
  state.y = 0;
  state.scale = 1;
  cameraChanged();
}

function select(id, focus = false) {
  if (id !== null && !state.nodes.has(id)) return;
  state.selected = id;
  render();
  if (focus) svg.querySelector('[data-residue="' + CSS.escape(id) + '"]')?.focus();
}

document.querySelector("#zoom-in").addEventListener("click", () => zoom(1.25));
document.querySelector("#zoom-out").addEventListener("click", () => zoom(0.8));
document.querySelector("#fit").addEventListener("click", fit);
document.querySelector("#refresh").addEventListener("click", render);
document.querySelector("#clear").addEventListener("click", () => select(null));
for (const control of layerControls) control.addEventListener("change", render);

svg.addEventListener("wheel", (event) => {
  if (!state.graph) return;
  event.preventDefault();
  zoom(event.deltaY < 0 ? 1.125 : 1 / 1.125, viewportPoint(event.clientX, event.clientY));
}, {passive: false});
svg.addEventListener("pointerdown", (event) => {
  if (!state.graph || event.button !== 0 || drag) return;
  skipClick = false;
  drag = {id: event.pointerId, start: {x: event.clientX, y: event.clientY},
    point: viewportPoint(event.clientX, event.clientY), moved: false};
});
svg.addEventListener("pointermove", (event) => {
  if (!drag || drag.id !== event.pointerId) return;
  if (!drag.moved) {
    if (Math.hypot(event.clientX - drag.start.x, event.clientY - drag.start.y) < 4) return;
    drag.moved = true;
    svg.setPointerCapture(event.pointerId);
  }
  const next = viewportPoint(event.clientX, event.clientY);
  pan(next.x - drag.point.x, next.y - drag.point.y);
  drag.point = next;
});
function endDrag(event) {
  if (!drag || drag.id !== event.pointerId) return;
  skipClick = drag.moved;
  drag = null;
}
for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) svg.addEventListener(type, endDrag);
svg.addEventListener("click", (event) => {
  if (skipClick) {
    skipClick = false;
    return;
  }
  const hit = event.target.closest("[data-residue]");
  if (hit && svg.contains(hit)) select(hit.dataset.residue);
});
svg.addEventListener("keydown", (event) => {
  const hit = event.target.closest("[data-residue]");
  const offsets = {ArrowLeft: [20, 0], ArrowRight: [-20, 0], ArrowUp: [0, 20], ArrowDown: [0, -20]};
  if (hit && (event.key === "Enter" || event.key === " ")) select(hit.dataset.residue, true);
  else if (Object.hasOwn(offsets, event.key)) pan(...offsets[event.key]);
  else if (event.key === "+" || event.key === "=") zoom(1.25);
  else if (event.key === "-") zoom(0.8);
  else if (event.key === "0") fit();
  else return;
  event.preventDefault();
});

try {
  install(globalThis.demoDrawing, "1EHZ", "Yeast tRNA");
} catch (failure) {
  fileError(failure.message);
}
