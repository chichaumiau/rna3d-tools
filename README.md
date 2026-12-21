# RNA3D rnasearch

Improve the layout of an existing annotated RNA drawing on a fixed canvas.
The command generates initial positions when needed and moves crowded
labels in a deterministic local search. It keeps all original edges,
including pseudoknots, stacks and contacts, in input order.

This reconstruction covers two-dimensional collision avoidance. The
published rnasearch used C and GL and described rearranging overlapping
portions of drawings. The original executable and source were unavailable
for comparison. See [Muller et al. 1993](https://doi.org/10.1093/bioinformatics/9.5.551).

## Install and run

Use Python 3.10 or later. There are no external runtime dependencies.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
rna3d-rnasearch examples/crowded-pseudoknot.json --metrics
rna3d-rnasearch examples/crowded-pseudoknot.json --output resolved.json
rna3d-rnasearch resolved.json --metrics
```

The enclosed example starts with one label overlap and one proper crossing.
Both counts reach zero while both edges and the pseudoknot flag remain in
the drawing. The command writes a fresh destination. Omit `--output` for
stdout. Invalid input gives a nonzero status and leaves the output path
unused. An existing output file is retained unchanged.

## Drawing format

| Field | Content |
| --- | --- |
| `canvas` | Positive width, height, font size, and optional nonnegative margin in the drawing's coordinate units |
| `residues` | Ordered objects with a unique string `id` and a visible string `label` |
| `residues[].x`, `residues[].y` | Starting centers. Provide both coordinates for every residue or omit both for every residue |
| `residues[].locked` | Optional boolean. A locked center stays in its starting position |
| `edges` | Ordered objects each giving a unique string `id`, a string `kind`, and existing residue IDs in `source` and `target` |
| `rnasearch_layout` | Initial centers, overlap and crossing counts, a replayable move list, and prior layout history if present |

Extra fields such as chain ID, residue number, pseudoknot, contact family,
source record, or drawing layer carry through unchanged. When centers
are omitted, the command starts with a grid arranged in input order.
The search considers offsets around labels and accepts a move only if
it removes a label overlap without adding a proper crossing. Use
`--passes 0` for initial placement and `--max-moves` to bound editing.

Labels use centered test rectangles with height equal to the font size
and width equal to 0.6 times font size per character. Real glyph widths
depend on the renderer. Boxes that touch count as separate. A proper
crossing is an intersection in the interior of both straight edge
segments. Shared endpoints and collinear contacts do not count as
proper crossings. Annotations stay fixed, including annotation
records whose geometry still crosses after the local search.

## RNAView 3.0.0 example

With an installed RNAView 3.0.0, run the following from the checkout root.

```sh
curl -fL --retry 3 https://files.rcsb.org/download/1EHZ.pdb -o 1EHZ.pdb
rnaview -p 1EHZ.pdb
python -B examples/rnaview_1ehz.py 1EHZ.pdb 1EHZ.pdb.out 1EHZ.pdb.stacks.json demonstration
rna3d-rnasearch demonstration/resolved.json --metrics
```

The example verifies residue identities, adds drawing backbone edges for
consecutive deposited residues, and retains all 42 base-pair report rows,
55 geometry or legacy stack rows, and two raw multiplet rows. It exports
initial and resolved JSON. The resolved drawing has 172 edges, 0 label
overlaps and 190 proper crossings. Source hashes are in `annotation_source`.
The converter is specific to 1EHZ and checks the expected report format.

## Comparison and tests

The 1993 paper used `rnasearch` to generate a layout. Use
`rna3d-rnasearch input.json --output resolved.json` for this reconstruction's
JSON input and output. The renderer and printing program can use the same
resolved drawing without rerunning the search.

```sh
python -B -m unittest discover -s tests -v
```

See [benchmarks](benchmarks/README.md), [changes](CHANGELOG.md) and
[citation](CITATION.cff).
