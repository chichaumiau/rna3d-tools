# Assemble legacy project recovery

This workstream recovers project import and selection replay for the 2010
Assemble application. It uses the independently released Assemble2 viewer
for modern replay. Its historical-project test requires a project from the
original application, with provenance and permission for the intended use.

The original publication describes CT, BPSEQ, and FASTA with bracket
notation as secondary-structure inputs. It also describes loading PDB
coordinates. Those input formats alone do not identify the native saved
project format. A current Assemble2 example provides a development input
for the viewer boundary. A native Assemble fixture is required to verify
historical project compatibility.

- Original publication. [Jossinet, Ludwig and Westhof, 2010](https://pmc.ncbi.nlm.nih.gov/articles/PMC2916716/)
- Original download site, which returned HTTP 404 during recovery. [Assemble](https://www.bioinformatics.org/assemble/)
- Released viewer. [Assemble2 campaign commit](https://github.com/chichaumiau/rna3d-tools/commit/f9f7261c540e0041846a5408147238adc6b4f4e1)

## Prepare documented exports

`prepare_exports.py` joins a single CT or BPSEQ secondary-structure export
to one deposited PDB chain. The selected chain must contain the same full,
canonical RNA sequence in file order. The conversion carries the original
author residue labels, reciprocal pair endpoints and Cartesian coordinates
into a project for the pinned Assemble2 loader. The display uses a generated
grid. The output records source file checksums and the two dependency commits.

Use Python 3.10 or later with the pinned A7 coordinate reader installed in
the active environment. The output argument must name a new directory.

```sh
python -m pip install 'git+https://github.com/chichaumiau/rna3d-tools.git@dd562b609ad1b2b418479377321a8e2bbe5c5edd'
python prepare_exports.py ct input.ct deposited.pdb prepared-project --chain A
python -B -m unittest -v
```

Use `bpseq` for a BPSEQ file. For a multi-model input, pass a one-based
`--model` ordinal. Alternate atom positions, unknown coordinate atom names,
and broken or nonreciprocal secondary records fail validation. The PDB path
carries selected canonical `ATOM` rows. Original GUI layout, tertiary bond
semantics, global annotations and other native state remain recovery gates.

The public 1S72 5S test prepared a CT and BPSEQ file from the same 38
observed cis Watson-Crick edge pairs reported by read-only RNAView.
Independent readback through a clean build of pinned Assemble2 reproduced
122 residues, 38 pair endpoints and all 2,600 deposited atom coordinates
in each conversion. A live canvas click at position 4 selected author
residue 4 in chain 9. This exercise is documented-format preparation.
The original native project is still required for C3 acceptance.
[RCSB PDB 1S72](https://www.rcsb.org/structure/1S72)
