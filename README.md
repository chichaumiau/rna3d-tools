# BPViewer Local

Inspect base-pair annotations and deposited PDB coordinates in a browser.
Select a pair to highlight its atoms, or click a 3D atom to find its source
residue. The viewer uses 3Dmol.js and serves the dataset over loopback.

This is an independent reimplementation of the local viewing workflow
described by Yang et al. The historical server redirects to a missing page.
The timings below compare two runnable versions of this implementation.

## Install and open a dataset

Use Node.js 24 or newer. From the checkout, run `npm ci`. For a packaged
local installation, run `npm pack` and install the resulting tarball in
a fresh directory with `npm install /path/to/bpviewer-local-0.1.0.tgz`.

The following example uses the deposited 1EHZ yeast tRNA and annotations
made by already installed RNAView and MC-Annotate. Run both tools on the
same unmodified coordinate file. RNAView writes a report next to the input.

```sh
mkdir bpviewer-example
cd bpviewer-example
curl -fLO https://files.rcsb.org/download/1EHZ.pdb
rnaview 1EHZ.pdb
MC-Annotate 1EHZ.pdb > 1EHZ.mcout
node ../bin/bpviewer.mjs build 1EHZ.pdb 1EHZ.viewer.json \
  --rnaview 1EHZ.pdb.out --mcannotate 1EHZ.mcout --title '1EHZ yeast tRNA'
node ../bin/bpviewer.mjs serve 1EHZ.viewer.json
```

Open the URL printed by the last command. Search for `A:8 A:14 tWH`.
The result shows the noncanonical pair between residues 8 and 14.
Selecting it highlights 42 source atoms and shows the RNAView and
MC-Annotate rows with their original text and line numbers. Either source
can be supplied independently. With neither source, the coordinate view
still supports atom clicks and reports there are no annotated pairs.

The **Compare sources** filter groups rows by their two qualified endpoints
and reports shared families, different families, source-only rows and
unresolved endpoints. It retains the original endpoint order and source
labels in each raw row. For family comparison only, it reverses the edge
order when canonicalizing endpoint order. RNAView `+` and `-` edge
symbols map to Watson-Crick. MC-Annotate edge variants such as `Ww` map to
their W, H or S family. Rows with unspecified edges remain unclassified.
Flags such as `!` and `bhbond` remain visible in the source rows.

The installed viewer loads its dependencies from local disk and binds to
`127.0.0.1`. Close it by stopping the serving command. Remove the isolated
install directory to uninstall. No browser extensions are required.

## Selection and supported files

The [selection protocol](docs/selection-v1.md) is available to embedding
applications. It qualifies residues by original structure, model, chain,
sequence, insertion, component and assembly operator. An atom click
returns the exact source record IDs for the selected residue. Missing
atoms are never synthesized. Alternate locations stay distinct.

The importer uses fixed-column PDB coordinates and supports RNAView 3.0.0
text reports and MC-Annotate 2.0.0 text reports. Pass `--model N` when a
single annotation report describes a specific deposited model. Annotation
text may lack some identity fields. If an endpoint matches more than one
coordinate residue, the corresponding row is unresolved. The viewer
displays existing PDB atoms, including deposited heteroatoms, as spheres.
mmCIF and assembly expansion need separate support.

## Tests and benchmark

```sh
npm test
node node_modules/playwright-core/cli.js install chromium
npm run test:browser
BPVIEWER_PUBLIC_JSON="$PWD/bpviewer-example/1EHZ.viewer.json" npm run test:browser
```

The browser fixtures cover same-number chains, insertion codes, alternate
locations, a missing atom, selection from both directions and differing
raw annotations. The optional real fixture checks the 1EHZ noncanonical
pair against both reports.

Run `node bench/selection.mjs bpviewer-example/1EHZ.viewer.json 6000` for
the selection workload. To recreate the comparison, apply
`bench/linear-selection.patch` to a disposable copy and pass the two
copies' `bench/selection.mjs` files and the same dataset to
`python3 bench/paired.py`. Both variants print the resolved selection digest.

On an Apple M4 Pro running Node 26.10.0, Fast Anything measured 0.141 s
before and 0.063 s after indexing residues and atoms for 6,000 requests
from 40 real pair rows. A separate 13-pair run measured medians of 0.145 s
and 0.067 s, with median peak RSS of 67.0 MiB and 65.9 MiB. Each run
produced the same selection digest. The benchmark includes starting
Node and reading the dataset. It does not measure WebGL frame rate.

## Citations

The original BPViewer was described by Yang et al. in *Tools for the
automatic identification and classification of RNA base pairs*.
3Dmol.js provides the 3D renderer. The 1EHZ example is a public PDB
coordinate deposition. [Original paper](https://doi.org/10.1093/nar/gkg529) |
[3Dmol.js](https://github.com/3dmol/3Dmol.js) | [PDB 1EHZ](https://www.rcsb.org/structure/1EHZ)
