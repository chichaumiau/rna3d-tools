# MANIP deposited-fragment replay

`rna3d-manip` retrieves RNA fragments in deposited PDB coordinates and
compares named observations. It reports residue identifiers, join distances,
signed sugar volumes, and proper-rotation overlay residuals in JSON. Source
coordinates are read only. The package requires Python 3.10 or newer and NumPy.

```sh
python -m pip install .
rna3d-manip find examples/1EHZ-excerpt.pdb GCG
rna3d-manip replay examples/1EHZ-excerpt.pdb examples/1EHZ-excerpt.pdb GCG \
  --first A 1 - --second A 1 -
rna3d-manip contacts examples/1EHZ-excerpt.pdb --first A 1 - --second A 72 - \
  --atom N1 N3 --atom N2 O2 --atom O6 N4
rna3d-manip trace examples/1EHZ-excerpt.pdb --part A 1 - GC --part A 2 - CG --part A 3 - GG
python -m unittest discover -s tests -v
```

In `--first` and `--second`, the arguments are chain, author residue number
and insertion code. Use `-` for a blank chain or code. `--model` selects the
same explicit model ordinal across the provided files. The default is the
first model. Exact lookup searches consecutive canonical A, C, G and U
residues. Modified or unrecognized bases, chain changes, PDB `TER` records
and numbering gaps end a span. Alternate atom locations are selected as a
residue-wide group by mean reported occupancy, with shared blank positions
retained. Distances are reported in angstroms. Sugar volume uses `(C1', C3',
C4', O4')` in that order. Missing measurements are represented by `null`.

Replay fits shared `C1'`, `C3'` and `C4'` atoms in sequence order. Fewer
than three noncollinear matches leaves the overlay unresolved. The `contacts`
command measures the explicit heavy-atom pairs chosen by the caller. Its 1EHZ
example uses the observed A:1 G / A:72 C pair. The three distances are 2.879140,
2.838476 and 2.831754 angstroms. They are geometry measurements of the named
contacts. They do not give the donor hydrogen position or a bond assignment.

`trace` accepts ordered overlapping fragments from one deposition. Its 1EHZ
example replays three observed fragments into their four-residue trace. It
checks each shared overlap and the following backbone junction. Each fragment
must extend the trace by at least one observed residue. A missing or ambiguous
overlap is an error. The output records existing geometry without moving atoms.

The 1998 MANIP program used C, OpenGL, and X11/Motif. The original executable,
source, and fragment database were unavailable in the examined workspace and
public listings. This independent implementation covers deposited-fragment
retrieval and geometric replay. Historical GUI, interactive assembly, and
refinement sessions require the original distribution for comparison.
[Massire and Westhof, 1998](https://doi.org/10.1016/S1093-3263(98)80004-1)

The excerpt retains deposited atom serial numbers, names and coordinates for
chain A residues 1 through 4 and 72 from yeast tRNA Phe.
The full deposition is available from RCSB. [RCSB entry 1EHZ](https://www.rcsb.org/structure/1EHZ)

See the [performance reproduction](benchmarks/README.md) for the exact
workload, pinned input digest and commands for matching benchmark pairs.
