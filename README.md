# RNA3D PDB Batch

`rna3d-pdb-batch` extracts chains from a local PDB or mmCIF coordinate file.
It reads the source once per plan, writes a separate coordinate file and
atom correspondence table for each selection, and checks that retained
atom coordinates survive normalization unchanged.

The baseline for upstream compatibility is [rna-tools at 5c0244a](https://github.com/mmagnus/rna-tools/tree/5c0244a146d6f36f05fa35a8ca3cedf6950e385a).
On the public yeast tRNA example [1EHZ](https://www.rcsb.org/structure/1EHZ),
the atom records match `rna_pdb_tools.py --get-chain A` in the same order.
The separate `evaluation-1.4rc1` profile calls the RNA-Puzzles toolkit
normalizer through its existing API.

## Install

Use Python 3.10 or later. From this checkout, install into an isolated
environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[cif]'
rna3d-pdb-batch --help
```

The PDB-only command has no runtime dependencies. The `cif` extra adds
Biopython for mmCIF input.

## Run

The example downloads the public 1EHZ coordinate file and pulls out its A chain.

```sh
curl --fail --location https://files.rcsb.org/download/1EHZ.pdb -o 1EHZ.pdb
rna3d-pdb-batch 1EHZ.pdb examples/trna.json 1ehz-chain-a
```

The plan is a JSON object keyed by output basename. In this example,
`yeast_trna` writes `yeast_trna.pdb` and `yeast_trna.json`.
Each atom in the map includes its source row, output row, atom serial,
chain, residue number, insertion code, component name and alternate
location. `manifest.json` records the source and output SHA-256 digests,
the model ordinal and serial, selected chains, and counts of written
and dropped atoms. The command also prints the manifest to stdout.

Use a `model` value starting at 1 when input has multiple models.
Model ordinals count from the first model in the file. In mmCIF plans,
`chains` contain `auth_asym_id` values. Chain IDs can contain multiple
characters. Output remains mmCIF and keeps both author and label IDs.
For fixed-column PDB only, a blank chain ID is written as `""` in the plan.

The default `preserve` profile keeps atom rows, with the original
coordinate precision, in input order. It writes one selected model
per output. PDB output includes applicable TER records and an END
record. mmCIF output contains the selected `atom_site` table. Header
metadata, annotations and other tables should be read from the source.

For a PDB normalizer matching RNA-Puzzles Evaluation, install the release
`1.4.0rc1` from a verified toolkit checkout in the same environment, then run

```sh
rna3d-pdb-batch 1EHZ.pdb examples/trna.json normalized --profile evaluation-1.4rc1
```

The profile retains the toolkit's name and occupancy rules, removes atoms
when indicated by those rules, and reports both changes and drops.
The output records include no inferred atoms. It records the hashes of
the two rule files. It rejects ambiguous atom serials or a coordinate
change. Use `preserve` to keep original records.

## Previous commands

The original `rna_pdb_tools.py --get-chain A input.pdb` continues to
run in rna-tools. A batch plan with one A-chain selection is the
equivalent atom selection. The batch command writes an END record and
adds manifests. Use the original CLI when a downstream consumer
expects its exact text formatting.

The `evaluation-1.4rc1` profile follows the toolkit normalization policy.
It differs from rna-tools' `--rpr`, which can rebuild missing atoms,
rename chains and renumber residues. This module preserves coordinate
provenance and leaves reconstruction to the caller's existing workflow.

## Errors and retry

Use a fresh destination. Input files are read-only. Invalid or
missing selections fail the complete batch, and regular failures leave
no result directory. When two runs use the same destination, a sibling
reservation prevents concurrent publication. Ctrl-C or SIGTERM cleans up
staging during a run. After a forced interruption, inspect the sibling
folder and use a fresh destination if an old reservation persists.
Output names are limited to letters, digits, underscores and hyphens.

## Tests and performance

```sh
python -B -m unittest discover -s tests -v
```

The tests cover input order, distinct chains with the same residue numbers,
insertion codes, alternate locations, modified residues, truncated
records, model selection, rollback on failure, concurrent use of one
destination, and long mmCIF chain identifiers. See [benchmark methods](benchmarks/README.md)
and [changes](CHANGELOG.md).

Separately held-out checks matched the upstream atom rows for chains 0 and B
of [1S72](https://www.rcsb.org/structure/1S72), and chain A of
[4TNA](https://www.rcsb.org/structure/4TNA) and
[1TRA](https://www.rcsb.org/structure/1TRA). On the pinned upstream 1EHZ
fixture, the RNA-Puzzles profile kept 1,648 atoms and recorded 173 dropped
atoms. Its output matched a direct normalizer run byte for byte.

The original software and scientific attribution belong to the rna-tools
and RNA-Puzzles authors. Cite the method and use the pinned source links
when reporting compatibility. [Citation](CITATION.cff)
