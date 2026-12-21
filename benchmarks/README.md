# Deformation Profile benchmark

The control is the direct implementation at commit `57bc3b6`, after
coordinate intake was corrected to preserve the modified residues in
the test structure. Both builds use that same intake. The workload reads
public yeast tRNA 1EHZ, compares it with a local test copy offset at one
residue, and writes five complete matrices and five summary reports.

| Comparison | Direct | Blocked | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything, 13 runs per side | 396.50 ms | 188.26 ms | 2.11x |
| Independent, 13 paired runs | 403.86 ms | 193.31 ms | 2.09x |

The independent paired 95% interval is 2.08-2.10x. Median peak RSS was
51.48 MiB for the direct version and 51.17 MiB for the blocked version.
Both ran on Apple M4 Pro, macOS arm64, Python 3.14.10, NumPy 2.5.5 and
Biopython 1.89 with single-threaded numeric libraries. The CLI timing
includes Python startup, input read, all fits, serialization and report
verification. It measures the direct Python version rather than the
historical Python 2 executable.

Fast Anything 3.1.1 session `mxwwfa7p-84c2b26d1d` compared complete
workloads. An initial 32-anchor block exceeded its peak-memory limit.
Attempt `a2` limits blocks to four and passed the timing, memory and
deterministic output checks. Reports are normalized to eight decimal
places for the digest. The unit tests independently compare unrounded
numbers against BioPython SVD superimposition and scalar distances.

## Reproduce

Run from the optimized source tree with NumPy and Biopython installed.
Keep each tree and its build environment independent.

```sh
work=$(mktemp -d)
curl -fsSL https://files.rcsb.org/download/1EHZ.pdb -o "$work/1EHZ.pdb"
printf '%s  %s\n' 3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f "$work/1EHZ.pdb" | shasum -a 256 -c
python -B benchmarks/perturb.py "$work/1EHZ.pdb" "$work/offset.pdb"
git worktree add --detach "$work/direct" 57bc3b6
python -B benchmarks/compare.py "$work/direct" . "$work/1EHZ.pdb" "$work/offset.pdb"
```

The historical RNA-Puzzles example rounds reported values to 0.001
angstrom. Its 400 matrix entries, fitted diagonal RMSDs and both sets
of means agree with the new implementation within its rounding
precision. The historical source and fixture are identified in the
README and can be retrieved at the pinned revision.
