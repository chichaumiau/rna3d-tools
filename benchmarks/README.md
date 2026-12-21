# Round-trip benchmark

Replay 18,000 author-residue-to-column queries on a deterministic mapping
with 2,900 sequence positions, gaps, insertion codes and unresolved
residues. Each observed result goes back through the forward query and
must return the original residue identity. Every timed run prints the
same digest of the ordered results.

The baseline is the initial correct Python implementation, which
scanned the observed residue list on every reverse query. The optimized
version builds an index while validating key uniqueness. Figures are
for this lookup workload, with Apple M4 Pro and Python 3.14.10.

| Measurement | Baseline | Optimized | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything 3.1.1, 11 repetitions each | 517.66 ms | 64.42 ms | 8.04x |
| Independent alternating, 13 pairs | 530.88 ms | 70.80 ms | 7.50x |
| Median peak RSS in independent test | 21.25 MiB | 20.61 MiB | |

The independent 95% paired bootstrap interval was 7.431x to 7.537x.
The release has a separate end-to-end Rfam and mmCIF validation. These
timings cover in-memory lookup and include index construction. They do not
measure the historical Java program, file parsing or GUI response.

```sh
repo=$(pwd)
baseline=$(mktemp -d)
mkdir "$baseline/benchmarks"
cp rna3d_s2s.py "$baseline"
cp benchmarks/workload.py "$baseline/benchmarks"
git -C "$baseline" apply --unidiff-zero --reverse "$repo/benchmarks/reverse-index.patch"
python3 -B "$repo/benchmarks/compare.py" "$baseline" "$repo" --runs 13
```

Fast Anything uses the workload `round_trip` from `fast.toml`.
