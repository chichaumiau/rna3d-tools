# RNA3D S2S

Link an existing multiple sequence alignment to residues in a deposited RNA
structure. The command reads a Stockholm or aligned FASTA file and an mmCIF
structure. It returns a JSON table relating alignment columns, ungapped
sequence positions, polymer indices, and observed author residue IDs.

This focused implementation follows the sequence-to-structure linkage
described for S2S by Fabrice Jossinet and Eric Westhof. Its command line
and JSON are a new implementation of that linkage. See the
[original publication](https://doi.org/10.1093/bioinformatics/bti504).

## Install and use

Use Python 3.10 or later.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
rna3d-s2s --help
rna3d-s2s map input.sto structure.cif --format stockholm --target ROW/1-73 --chain A > map.json
rna3d-s2s column map.json 15
rna3d-s2s residue map.json --chain A --number 10
```

Give the exact alignment row ID, including any fragment range. Specify the
mmCIF author chain with `--chain`. When it selects several polymer label
chains, add `--label-chain` to select the intended one. Use `--model` for the
deposited model number, which defaults to 1. Supply a positive `--start` to
set the first ungapped position for an ID without a range.

Columns and labels are one-based. An ID such as `name/76-4` gives coordinate
step -1, with the first aligned base at 76. Alignment gaps retain their own
columns and carry no sequence position. Stockholm gap periods are presented
as hyphens by Biopython.

## Interpret the mapping

- `observed` maps to a labeled polymer position with at least one atom of
  positive occupancy and finite coordinates in the requested model. An omitted
  occupancy counts as unspecified, with the same observation behavior as 1.
- `unresolved` has a deposited polymer position and lacks an observed atom.
- `gap` is a gap in the target row.
- `outside_structure` is a target letter outside a unique inferred match
  in a longer target row.
- `unmapped` is a target position omitted from an explicitly supplied mapping.

Residue identity includes model, author and label chain, author and label
sequence ID, and insertion code. The component and canonical base are
separate fields. Keep the source hashes with the report. Use
`--insertion B` for an author residue reported with insertion code B.
The reverse command returns a JSON null column when the specified
residue is absent or unresolved.

Without an explicit mapping, a match must be an exact ordered
correspondence between canonical bases. Multiple exact embeddings yield
a nonzero exit status and earliest and latest alternatives on stderr.
Supply documented residue pairs to resolve the ambiguity.

```json
{"pairs":[{"target_index":13,"label_seq_id":1},{"target_index":14,"label_seq_id":2}]}
```

Pass the file with `--pairs`. The indices must be in alignment order and
strictly increasing in label sequence. Each known target base must agree
with the deposited canonical base. The report pins a digest of the supplied
correspondence. This release uses the mmCIF polymer scheme and atom tables.
PDB input, de novo alignment, structural modeling and graphical editing
are outside this command's supported formats and operations.

## Reproduce the public RF00005 example

Fetch the current Rfam SEED archive and the three public reference files.
Run with the environment from the install section.

```sh
curl -fL --retry 3 https://ftp.ebi.ac.uk/pub/databases/Rfam/CURRENT/Rfam.seed.gz -o Rfam.seed.gz
curl -fL --retry 3 https://files.rcsb.org/download/1EHZ.cif -o 1EHZ.cif
curl -fL --retry 3 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=K01553.1&rettype=gb&retmode=text' -o K01553.1.gb
curl -fL --retry 3 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=M10263.1&rettype=gb&retmode=text' -o M10263.1.gb
python -B examples/rfam_1ehz.py Rfam.seed.gz 1EHZ.cif K01553.1.gb M10263.1.gb demo
rna3d-s2s residue demo/map.json --chain A --number 73
```

The example validates that both full yeast tRNA accessions and the deposited
canonical sequence are identical, confirms the Rfam row spans positions
1 to 73, and writes an explicit mapping. It records the ambiguity from
the unqualified match. All 73 observed target positions round-trip. The
fixture used in the release had 45 gap columns and residue A73 maps back
to column 118. A revised Rfam release may change columns.

The CLI builds an index for each invocation. A viewer or batch caller
can keep one `MappingIndex` per report and call `column` and `reverse`
without reopening the file. Observed author keys are indexed once.

```sh
python -B -m unittest discover -s tests -v
```

See [benchmark methods](benchmarks/README.md) and [citation](CITATION.cff).
