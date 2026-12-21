# RNA3D DRAWNA

DRAWNA creates fixed-camera RNA backbone schematics from deposited PDB coordinates. It exports an SVG and a versioned JSON scene with source-line provenance. This Python 3 reconstruction follows the schematic backbone and segment-coloring use case of [Massire, Gaspin and Westhof (1994)](https://pubmed.ncbi.nlm.nih.gov/7529557/).

## Install

Use Python 3.10 or later. The command uses only the Python standard library at runtime.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
rna3d-drawna --help
```

## Draw a yeast tRNA

Run from the repository root. The bundled camera selects chain A and colors three inclusive residue intervals.

```bash
work=$(mktemp -d)
curl -fLsS https://files.rcsb.org/download/1EHZ.pdb -o "$work/1EHZ.pdb"
rna3d-drawna render "$work/1EHZ.pdb" examples/1ehz-camera.json --output "$work/1EHZ.svg"
rna3d-drawna scene "$work/1EHZ.pdb" examples/1ehz-camera.json --output "$work/scene.json"
rna3d-drawna export "$work/scene.json" --output "$work/reexport.svg"
cmp "$work/1EHZ.svg" "$work/reexport.svg"
```

Open `1EHZ.svg` in a browser or vector editor. The scene has 76 anchors and 75 edges on the supplied camera. Each point carries the deposited coordinate, model, chain, residue number, insertion code, selected alternate location and input line. The scene records each discontinuity between adjacent selected anchors. The SVG carries the same residue and edge identifiers in `data-*` attributes. [Public structure 1EHZ](https://www.rcsb.org/structure/1EHZ)

## Camera and backbone

- `chains` selects one or more PDB chain IDs. Use `""` for a blank chain ID. `model` defaults to 1.
- `anchor` selects `P` or `C4'`. The renderer accepts PDB `C4*` as the historical spelling of `C4'`. `modified_residues` adds PDB component names to the built-in set.
- `toward` is a world-space direction pointing toward the viewer. `up` defines the vertical orientation. The camera is orthographic and preserves the deposited geometry through a rigid projection and uniform scale.
- `width`, `height`, `margin` and `stroke_width` are in SVG user units. `segments` assign six-digit hex colors to inclusive residue ranges within a selected chain. Color changes split the edge at its midpoint.
- Anchors are drawn in input order, with breaks at `TER`, chain changes, nonconsecutive residue IDs and anchor distances above `max_anchor_distance` (12 Å by default). The highest positive-occupancy alternate location wins. Ties prefer blank, then lexical order. A projected terminal edge long enough for an arrow is marked toward its final anchor.
- With no `--output`, commands write to standard output. A specified output path must be new. An invalid input exits with code 1 and an error message. A complete file is published atomically on local filesystems supporting hard links.

The historical viewer selected a structure and graphical view through SGI menus. Use `scene` for the fixed-camera geometry and provenance, `render` for a direct SVG and `export` to redraw a saved scene. This release supports fixed-column ASCII PDB, orthographic backbone polylines and SVG. Historical ribbons, base rods, stereo views, molecular surfaces, interactive SGI menus and mmCIF input are outside its current scope.

## Verify

```bash
python -B -m unittest discover -s tests -v
```

The public workloads, input checksums and performance commands are in [benchmarks/README.md](benchmarks/README.md). [中文快速上手](QUICKSTART.zh-CN.md)
