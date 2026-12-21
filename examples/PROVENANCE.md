# Frozen NUCLSQ inputs

`1ehz/LSQ.DAT` and `1ehz/LSQ.INP` are generated test data. They use 1,329
canonical heavy atom coordinates from public yeast tRNA entry 1EHZ and
4,940 local pairwise distances measured in the deposited structure. A
deterministic coordinate offset provides a nontrivial starting residual.
These exercise the standalone solver and do not require the preprocessor.

```sh
curl -fL https://files.rcsb.org/download/1EHZ.pdb -o 1EHZ.pdb
shasum -a 256 1EHZ.pdb
python3 -B tests/make_fixture.py 1EHZ.pdb regenerated-1ehz
cmp examples/1ehz/LSQ.DAT regenerated-1ehz/LSQ.DAT
cmp examples/1ehz/LSQ.INP regenerated-1ehz/LSQ.INP
```

The downloaded PDB SHA-256 used here is
`3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f`.

[RCSB PDB 1EHZ](https://www.rcsb.org/structure/1EHZ)
