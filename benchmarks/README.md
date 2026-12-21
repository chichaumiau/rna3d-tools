# Chain batch benchmark

The deterministic PDB fixture contains 37,200 coordinate rows across 62
chains. The command generates the input, makes 78 single-chain or
overlapping selections, writes the coordinate and correspondence files,
and hashes every output byte. Both variants perform the same work.
The baseline is the first working version of this command, with one
selection scan per output and separate parsing of before and after
identity fields. The benchmark ratio compares this baseline with the
optimized command. Compatibility with upstream rna-tools was evaluated
separately on 1EHZ.

| Measurement | Baseline | Optimized | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything 3.1.1, 11 runs per variant | 273.43 ms | 228.37 ms | 1.197x |
| Independent alternating, 13 paired runs | 273.56 ms | 226.85 ms | 1.206x |
| Median peak RSS in independent check | 42.88 MiB | 42.84 MiB | |

Timings are same-machine macOS arm64 measurements on an Apple M4 Pro with
Python 3.14.10. The independent speedup had a 95% paired bootstrap interval
of 1.171x to 1.215x. Every timed run produced the same output digest.
The command runs on a single thread. Small or highly overlapping plans
will see different speed and memory effects.

To reproduce, reconstruct the baseline in a temporary directory by reversing
only the measured code change. Run from the checkout root.

```sh
repo=$(pwd)
baseline=$(mktemp -d)
mkdir "$baseline/benchmarks"
cp rna3d_pdb_batch.py "$baseline"
cp benchmarks/workload.py "$baseline/benchmarks"
git -C "$baseline" apply --unidiff-zero --reverse "$repo/benchmarks/selection-optimization.patch"
python3 -B "$repo/benchmarks/compare.py" "$baseline" "$repo" --runs 13
```

Fast Anything used the `chain_batch` whole-workload configuration in
`fast.toml`. A cProfile run located repeated identity parsing and selection
scans. The validated patch dispatches all selections in source order in
one pass, and reads the original PDB identity once per output atom.
Raw Fast Anything session data are independent of this package.

After installing the wheel, run a repeatability check from any directory.

```sh
python3 -B "$repo/benchmarks/stability.py"
```

The qualification run completed 100 repeated batches and retried ten expected
failures. Every successful output matched the same digest.
