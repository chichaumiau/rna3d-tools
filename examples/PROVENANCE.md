# Bundled 1EHZ drawing

The bundled example is derived from the experimentally solved 1EHZ yeast
tRNA structure. The frozen drawing uses RNAView 3.0.0 base-pair and stacking
output, plus the deterministic rnasearch reconstructed display geometry.
The viewer round-trips the frozen drawing itself without needing the
annotation or layout tools at runtime. [RCSB entry](https://www.rcsb.org/structure/1EHZ)

- PDB input SHA-256 `3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f`
- Pair-record block SHA-256 `af1547e4f84763d9b295d4534ee3f5ad39aca6734fe44ed26038879877c0f472`
- Stacking file SHA-256 `d128deb8086594e8d5e2701848947b3aa9c96828554d7f6e8b77525a9527582f`
- Frozen layout SHA-256 `2f9021cdd02d24e5bba23f273992108a4ebfbad2c6c03e7dd626338e8939c5a6`

The example includes 42 raw report records, 55 geometry or historical
stacking records, 75 consecutive-residue backbone edges and two raw
multiplet annotations. `demo-data.js` embeds the frozen layout as a
JavaScript object so the example loads when opened from local disk.
