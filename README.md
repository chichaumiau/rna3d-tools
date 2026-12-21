# RNA3D IsoDiscrepancy Index

Compare observed RNA base-pair geometry from a deposited PDB structure.
The reference lookup provides published exemplar scores independently of a
coordinate calculation. Scores are in angstroms.

```sh
python -m pip install .
rna3d-idi compare examples/1ehz-selected.pdb examples/1ehz-requests.json
rna3d-idi lookup examples/table3-probes.tsv examples/table3-requests.json
python -m unittest -v
```

The coordinate request uses four ordered residue addresses composed of
chain and residue number, including insertion code where present.
This implementation accepts canonical bases in the first PDB model.
It uses the deposited glycosidic bond and a Watson-Crick edge landmark.
The landmark is N1 for purines and N3 for pyrimidines. Positions shared
among alternates take precedence, followed by conformer A. Missing or
ambiguous coordinates fail explicitly.

The 2009 paper gives a `3*pi` penalty for a base-plane flip. A later FR3D
source snapshot uses `2*pi`. Use the published equation for this release.
Coordinates from individual structures and published exemplar scores have
different provenance. Table 3 probes use a subset of the published table.
[Stombaugh et al., 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2673412/)

The coordinate fixture contains selected deposited atoms for the requested
residues. The full 1EHZ PDB used in the independent replay has SHA-256
`3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f`.
RNAView's annotation identifies the example cis WC and trans WC pairs.
[RCSB PDB 1EHZ](https://www.rcsb.org/structure/1EHZ)
