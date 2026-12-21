"use strict";

window.RNAMLDraw = (() => {
  const ns = "http://www.w3.org/2000/svg";
  function element(tag, attrs = {}, text = "") {
    const node = document.createElementNS(ns, tag);
    for (const [attribute, value] of Object.entries(attrs)) node.setAttribute(attribute, value);
    if (text) node.textContent = text;
    return node;
  }

  function size(residues) {
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const {x, y} of residues) {
      minX = Math.min(x, minX);
      minY = Math.min(y, minY);
      maxX = Math.max(x, maxX);
      maxY = Math.max(y, maxY);
    }
    const padding = Math.max(28, (maxX - minX) * 0.04, (maxY - minY) * 0.04);
    return [minX - padding, minY - padding, maxX - minX + 2 * padding, maxY - minY + 2 * padding];
  }

  const radius = 8;
  const number = (residue) => residue.original + (residue.insertion || "");
  const description = (residue) => `${residue.chain === null ? `Molecule ${residue.molecule}` : `Chain ${residue.chain || "(blank)"}`}, ${number(residue)} ${residue.component || residue.base}${residue.glycosyl ? `, ${residue.glycosyl}` : ""}`;

  function residueElement(residue) {
    const group = element("g", {"data-residue": residue.id, "data-molecule": residue.molecule,
      "data-position": residue.position, "data-number": residue.original,
      "data-insertion": residue.insertion || "", "data-chain": residue.chain ?? "",
      "data-component": residue.component ?? "", "data-modified-type": residue.modifiedType ?? "",
      "data-glycosyl": residue.glycosyl ?? ""});
    group.append(element("title", {}, description(residue)));
    group.append(element("circle", {r: radius, fill: "#fcfbf6", stroke: "#c8d4c8", "stroke-width": 0.8}));
    group.append(element("text", {"text-anchor": "middle", y: 3.8, "font-size": 11.2, "font-weight": 650,
      "font-family": "monospace", fill: residue.glycosyl === "syn" ? "#ad4037" : "#182c2a"}, residue.base));
    group.append(element("text", {"data-number-label": "", "text-anchor": "middle", y: 16,
      "font-size": 7.4, "font-family": "monospace", fill: "#405b55", stroke: "#fcfbf6", "stroke-width": 2,
      "paint-order": "stroke"}, number(residue)));
    return group;
  }

  function marker(edge, fill) {
    const attrs = {fill, stroke: "#315982", "stroke-width": 1.2};
    if (edge === "W") return element("circle", {...attrs, r: 3.7});
    if (edge === "H") return element("rect", {...attrs, x: -3.4, y: -3.4, width: 6.8, height: 6.8});
    if (edge === "S") return element("path", {...attrs, d: "M -3.8 3.5 L 0 -4 L 3.8 3.5 Z"});
    return null;
  }

  function edgeElement(edge) {
    const {kind, id, a, b, left, right, orientation, comment} = edge;
    const group = element("g", {"data-edge": id, "data-kind": kind, "data-from": a.id, "data-to": b.id});
    let line;
    let marks = [];
    if (kind === "backbone") {
      line = element("line", {stroke: "#517867", "stroke-width": 1.25});
    } else {
      for (const [name, value] of Object.entries({left, right, orientation, comment})) group.setAttribute(`data-${name}`, value);
      group.append(element("title", {}, `${description(a)} to ${description(b)} · ${left}/${right}/${orientation}${comment && comment !== "?" ? ` · ${comment}` : ""}`));
      const dashed = left === "!" || right === "!" || orientation === "!";
      line = element("line", {stroke: dashed ? "#ad4037" : "#315982", "stroke-width": dashed ? 1.2 : 1.5});
      if (dashed) line.setAttribute("stroke-dasharray", "3 3");
      const cis = ["c", "cis"].includes(orientation.toLowerCase());
      const trans = ["t", "trans"].includes(orientation.toLowerCase());
      if (cis || trans) {
        const fill = cis ? "#315982" : "#fcfbf6";
        marks = left === right ? [[0.5, marker(left, fill)]] : [[0.4, marker(left, fill)], [0.6, marker(right, fill)]];
        marks = marks.filter(([, node]) => node !== null);
      }
    }
    group.append(line, ...marks.map(([, node]) => node));
    return {edge, group, line, marks};
  }

  function paintResidue(residue, node) {
    node.setAttribute("transform", `translate(${residue.x} ${residue.y})`);
  }

  function paintEdge({edge: {a, b}, line, marks}) {
    line.setAttribute("x1", a.x);
    line.setAttribute("y1", a.y);
    line.setAttribute("x2", b.x);
    line.setAttribute("y2", b.y);
    if (marks.length) {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const angle = Math.atan2(dy, dx) * 180 / Math.PI;
      for (const [fraction, mark] of marks) {
        mark.setAttribute("transform", `translate(${a.x + dx * fraction} ${a.y + dy * fraction}) rotate(${angle})`);
      }
    }
  }

  function create(svg, view) {
    svg.replaceChildren();
    const layer = (name) => element("g", {"data-layer": name});
    const layers = {backbone: layer("backbone"), pair: layer("pair"), residue: layer("residue"), direction: layer("direction")};
    const residues = new Map();
    const ends = new Map();
    for (const residue of view.residues) {
      const node = residueElement(residue);
      residues.set(residue, {node, x: NaN, y: NaN, edges: [], labels: []});
      layers.residue.append(node);
      const pair = ends.get(residue.molecule) ?? [residue, residue];
      pair[1] = residue;
      ends.set(residue.molecule, pair);
    }
    for (const edge of view.edges) {
      const nodes = edgeElement(edge);
      residues.get(edge.a).edges.push(nodes);
      if (edge.b !== edge.a) residues.get(edge.b).edges.push(nodes);
      layers[edge.kind].append(nodes.group);
    }
    function directionLabel(residue, y, prime) {
      const node = element("text", {x: 12, y, "font-size": 10, "font-family": "monospace", "font-weight": 700,
        fill: "#245c50", stroke: "#fcfbf6", "stroke-width": 2, "paint-order": "stroke"}, prime);
      layers.direction.append(node);
      residues.get(residue).labels.push(node);
    }
    for (const [first, last] of ends.values()) {
      directionLabel(first, -6, "5′");
      directionLabel(last, 1, "3′");
    }
    const title = element("title", {}, "RNAML secondary structure");
    svg.append(title, layers.backbone, layers.pair, layers.residue, layers.direction);

    function paint() {
      const touched = new Set();
      for (const [residue, graphics] of residues) {
        if (graphics.x === residue.x && graphics.y === residue.y) continue;
        graphics.x = residue.x;
        graphics.y = residue.y;
        paintResidue(residue, graphics.node);
        for (const label of graphics.labels) paintResidue(residue, label);
        for (const edge of graphics.edges) touched.add(edge);
      }
      for (const edge of touched) paintEdge(edge);
    }

    function fit() {
      svg.setAttribute("viewBox", size(view.residues).join(" "));
    }

    function setNumbers(visible) {
      for (const node of layers.residue.querySelectorAll("[data-number-label]")) {
        node.setAttribute("visibility", visible ? "visible" : "hidden");
      }
    }

    function markSelection(selected) {
      for (const [residue, {node}] of residues) {
        if (selected.has(residue)) node.setAttribute("data-selected", "true");
        else node.removeAttribute("data-selected");
      }
    }

    function svgText() {
      const copy = svg.cloneNode(true);
      const [, , width, height] = size(view.residues);
      copy.setAttribute("viewBox", size(view.residues).join(" "));
      copy.setAttribute("width", width);
      copy.setAttribute("height", height);
      for (const attr of ["class", "id", "tabindex"]) copy.removeAttribute(attr);
      for (const node of copy.querySelectorAll("[data-selected]")) node.removeAttribute("data-selected");
      return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(copy);
    }

    paint();
    fit();
    return {paint, fit, markSelection, setNumbers, svgText};
  }

  return {create, description};
})();
