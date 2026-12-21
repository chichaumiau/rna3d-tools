# Collision layout benchmark

The workload runs the same deterministic search against a small crowded
pseudoknot and a long drawing of 1,080 residues and 1,228 edges. It hashes
both full output documents. The long drawing drops from 21 label overlaps
to zero and retains all 310 initial crossings. The small drawing goes
from one overlap and one crossing to zero in both metrics.

The reference is the first working reconstruction with exhaustive global
pair scoring. The optimization keeps the same exact tests and prunes
disjoint horizontal ranges before checking label boxes and edge segments.
The exact layout and moves are unchanged.

| Measurement | Baseline | Optimized | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything 3.1.1, 11 repetitions per side | 856.60 ms | 295.58 ms | 2.898x |
| Independent alternating, 13 paired runs | 855.42 ms | 295.96 ms | 2.890x |
| Median peak RSS during independent runs | 19.86 MiB | 20.27 MiB | |

Apple M4 Pro and Python 3.14.10. The independent 95% paired bootstrap
interval is 2.879x to 2.901x. This measurement compares the two Python
versions. Dense overlapping edge ranges can reduce the benefit of the
sweep. Actual performance varies with canvas and layout.

```sh
repo=$(pwd)
baseline=$(mktemp -d)
mkdir "$baseline/benchmarks" "$baseline/examples"
cp rna3d_rnasearch.py "$baseline"
cp benchmarks/workload.py "$baseline/benchmarks"
cp examples/crowded-pseudoknot.json "$baseline/examples"
git -C "$baseline" apply --unidiff-zero --reverse "$repo/benchmarks/sweep-scoring.patch"
python3 -B "$repo/benchmarks/compare.py" "$baseline" "$repo" --runs 13
```

Fast Anything workload `collision_layout` is in `fast.toml`.
