# Assemble2 interchange migration

Import a documented CT or BPSEQ secondary structure and its PDB coordinates
as a project for Assemble2. This C3 release uses the upstream Assemble2
revision `1e8840f8973d18168f1bd8fc1565313096119ecd` and the campaign's
compatibility build `f9f7261c540e0041846a5408147238adc6b4f4e1` for replay.
[Upstream source](https://github.com/fjossinet/assemble2/tree/1e8840f8973d18168f1bd8fc1565313096119ecd)
[Compatibility build](https://github.com/chichaumiau/rna3d-tools/tree/f9f7261c540e0041846a5408147238adc6b4f4e1)

## Install and run

Use Python 3.10 or later. Install the pinned A7 coordinate reader before
installing this tool. Follow the compatibility build's installation steps
with JDK 17 for the desktop viewer.

```sh
python -m pip install 'git+https://github.com/chichaumiau/rna3d-tools.git@dd562b609ad1b2b418479377321a8e2bbe5c5edd'
python -m pip install .
rna3d-assemble-prepare ct input.ct input.pdb assembled-project --chain A
python -B -m unittest -v
```

Use `bpseq` for BPSEQ input. The output must be a new directory. Open it
as a project in the compatibility build. It keeps pair endpoints, author
residue labels, insertion codes and Cartesian coordinates in angstroms.
The selected PDB chain must have the same canonical RNA sequence in file
order. Use `--model` to select a one-based ordinal for multi-model inputs.
The CT sixth column is checked as an integer. Author labels come from PDB.
Unsupported atom names, alternative locations and nonreciprocal pairs
fail explicitly. The layout is a generated grid. The versioned receipt
binds the parsed byte snapshots, source roles and dependency commits.

The upstream loader restores positional labels. The compatibility build
preserves author labels and supports live selection with insertion codes.
The original 2010 Assemble native format and GUI state were unavailable
for verification. Tests and performance measurements use generated
software fixtures.

## Performance

Reproduce conversion on synthetic layouts with many separate local stems
and check robustness with a crossing layout.

```sh
python -B benchmarks/workload.py --pattern local
python -B benchmarks/workload.py --pattern crossing
```

The workload hashes every generated project file. The benchmark compares
the first runnable converter at `0712477` with the optimized converter.
Baseline, tool results and independent timings are documented in
`benchmarks/README.md`.
