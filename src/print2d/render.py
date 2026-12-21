"""Render one saved layout without changing its nodes or connections."""

from html import escape
import math


def number(value, field):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{field} must be finite")
    return value


def resolve(layout):
    spec = layout["canvas"]
    width = number(spec["width"], "width")
    height = number(spec["height"], "height")
    font = number(spec["font_size"], "font size")
    if not (0 < width <= 100_000 and 0 < height <= 100_000 and 0 < font <= 500):
        raise ValueError("Invalid canvas or font size")

    nodes = []
    ids = set()
    for item in layout["residues"]:
        ident, label = item["id"], item["label"]
        if not isinstance(ident, str) or not ident or ident in ids:
            raise ValueError("Residue IDs must be unique nonempty strings")
        if not isinstance(label, str) or len(label) > 128 or any(not c.isprintable() for c in label):
            raise ValueError(f"Invalid label for {ident!r}")
        ids.add(ident)
        x, y = number(item["x"], "x"), number(item["y"], "y")
        if not (0 <= x <= width and 0 <= y <= height):
            raise ValueError(f"Point outside the canvas at {ident!r}")
        nodes.append((ident, label, x, y))

    connections = []
    seen_edges = set()
    for edge in layout["edges"]:
        ident, kind = edge["id"], edge["kind"]
        if not isinstance(ident, str) or not ident or ident in seen_edges:
            raise ValueError("Edge IDs must be unique nonempty strings")
        if not isinstance(kind, str) or not kind:
            raise ValueError(f"Invalid kind for {ident!r}")
        seen_edges.add(ident)
        left, right = edge["source"], edge["target"]
        if left not in ids or right not in ids:
            raise ValueError(f"Missing endpoint for {ident!r}")
        a = next(node for node in nodes if node[0] == left)
        b = next(node for node in nodes if node[0] == right)
        connections.append((ident, kind, bool(edge.get("pseudoknot", False)), a, b))
    return width, height, font, nodes, connections


def coordinates(item):
    return f"{item[2]:.6f}", f"{item[3]:.6f}"


def svg(width, height, font, nodes, edges):
    yield (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}pt" height="{height}pt" '
           f'viewBox="0 0 {width} {height}" role="img">')
    yield "<title>RNA layout</title>"
    yield '<g fill="none" stroke-width="1">'
    for ident, kind, knot, a, b in edges:
        ax, ay = coordinates(a)
        bx, by = coordinates(b)
        style = 'stroke="#42576b"' if kind == "backbone" else 'stroke="#15596a"'
        if knot:
            style += ' stroke-dasharray="4 3"'
        yield (f'<line data-edge="{escape(ident, quote=True)}" data-kind="{escape(kind, quote=True)}" '
               f'data-source="{escape(a[0], quote=True)}" data-target="{escape(b[0], quote=True)}" '
               f'x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" {style}/>')
    yield "</g>"
    yield f'<g fill="#112431" font-size="{font}" font-family="Helvetica, sans-serif" text-anchor="middle">'
    for ident, label, x, y in nodes:
        yield (f'<text data-residue="{escape(ident, quote=True)}" x="{x:.6f}" y="{y:.6f}" '
               f'dominant-baseline="central">{escape(label)}</text>')
    yield "</g></svg>"


def ps_string(text):
    encoded = text.encode("ascii", errors="strict")
    return "".join("\\" + chr(c) if c in (40, 41, 92) else chr(c) for c in encoded)


def postscript(width, height, font, nodes, edges):
    labels = [ps_string(label) for _, label, _, _ in nodes]
    yield "%!PS-Adobe-3.0"
    yield f"%%BoundingBox: 0 0 {math.ceil(width)} {math.ceil(height)}"
    yield f"%%HiResBoundingBox: 0 0 {width} {height}"
    yield "%%Pages: 1"
    yield "%%EndComments"
    yield "%%Page: 1 1"
    yield f"<< /PageSize [{width} {height}] >> setpagedevice"
    yield f"newpath 0 0 moveto {width} 0 rlineto 0 {height} rlineto {-width} 0 rlineto closepath clip"
    yield "newpath 1 setlinewidth"
    for _, kind, knot, a, b in edges:
        yield "0.26 0.34 0.42 setrgbcolor" if kind == "backbone" else "0.08 0.35 0.42 setrgbcolor"
        yield "[4 3] 0 setdash" if knot else "[] 0 setdash"
        yield (f"newpath {a[2]:.6f} {height - a[3]:.6f} moveto "
               f"{b[2]:.6f} {height - b[3]:.6f} lineto stroke")
    yield f"/Helvetica findfont {font} scalefont setfont"
    yield "0.06 0.12 0.2 setrgbcolor"
    for (_, _, x, y), label in zip(nodes, labels):
        yield (f"{x:.6f} {height - y - font * 0.34:.6f} moveto ({label}) "
               "dup stringwidth pop -2 div 0 rmoveto show")
    yield "showpage"
    yield "%%EOF"


def render(layout, format_name):
    writer = {"svg": svg, "ps": postscript}[format_name]
    return "\n".join(writer(*resolve(layout))) + "\n"
