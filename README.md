# RNA Deformation Profile

Compute directional deformation profiles from two fixed PDB or mmCIF structures.
For each matched residue i, fit the model to the reference using only its
shared atoms. Cell i,j gives the mean Euclidean distance across the matched
heavy atoms at residue j after that fit. All distances are in angstroms.
Each fit uses a proper rotation. See Parisien et al. (2009), Figure 5.

## Install

    python -m pip install .
    rna-deformation-profile examples/anchors.pdb examples/anchors.pdb --summary
    python -m unittest discover -s tests

The example compares the same coordinates. Both anchors are valid and both
diagonal mean displacements are zero within floating-point precision.

## Input and output

Supply reference first and model second. The default match uses author
chain, residue number, insertion code and residue type. A JSON mapping
with explicit `model` and `reference` triplets supports renumbered
structures. For example, this compares model residue X:8A with reference A:12.

    {"pairs":[{"model":["X",8,"A"],"reference":["A",12,""]}]}

Pass the mapping with `--mapping pairs.json`. A model ordinal starts at one.
Select it explicitly for inputs with multiple models. `--evaluation`
uses the installed RNA-Puzzles Toolkit Evaluation correspondence,
including that toolkit's own supported residue set and matching policy.

The JSON matrix rows are anchors in reference input order and columns
are the comparison sites in that same order. A mapping uses its own row
order. Use `atom_count` to find sites lacking shared heavy atoms and
`valid_anchor` to identify fits that could be computed. Missing cells are
null. Fewer than three noncollinear matched atoms gives a null row.
Row and column means ignore nulls. Anchor RMSD is reported separately
from the diagonal mean displacement. A deformation profile is directional.

Specify `--output result.json` to publish an atomic file. With `--summary`,
the output omits matrix values while calculating the same summaries.
The implementation streams matrix rows and bounds the working set by
processing independent anchor blocks.

## Historical reference

The previous Python 2 program accepted two PDB filenames or a Python
configuration file. This implementation supports the two-coordinate
invocation and explicit JSON correspondence. Its output is JSON,
with separate fields for the matrix, diagonal, summaries and fit RMSD.
The historical example is documented in the upstream RNA-Puzzles repo.

- Method and original authors: [Parisien et al., 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2743038/)
- Historical software: [Deformation_Profile at e507f48](https://github.com/RNA-Puzzles/Deformation_Profile/tree/e507f484607097e86791af2691b63b0fd7339496)
- Reproduction: [Benchmarks](benchmarks/README.md)
