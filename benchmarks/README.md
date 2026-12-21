# DRAWNA benchmarks

Run the following commands in the repository root with the package installed. All fixtures are published structures from RCSB PDB. The PDB files are downloaded separately.

```bash
work=$(mktemp -d)
for id in 1EHZ 4TNA 1TRA; do
  curl -fLsS "https://files.rcsb.org/download/$id.pdb" -o "$work/$id.pdb"
done
curl -fLsS https://files.rcsb.org/download/1S72.pdb.gz -o "$work/1S72.pdb.gz"
gzip -dc "$work/1S72.pdb.gz" > "$work/1S72.pdb"
python -B benchmarks/check_public.py "$work"
python -B benchmarks/stability.py "$work/1EHZ.pdb" examples/1ehz-camera.json
python -B benchmarks/workload.py "$work/1S72.pdb" --measure
```

`check_public.py` verifies each input checksum and examines source identities, atom coordinates, SVG backbone IDs and chain breaks. 4TNA and 1TRA are held-out fixtures. `workload.py` draws the two RNA chains of 1S72 six times in one process and hashes the full scene and SVG. Its phase timers separate configuration and PDB parsing, orthographic rendering, SVG export and JSON serialization. External process timing includes interpreter startup, reading the PDB and hashing. The fixed 1S72 camera draws 2,864 P anchors, 2,852 links and 11 breaks. [1S72](https://www.rcsb.org/structure/1S72) · [4TNA](https://www.rcsb.org/structure/4TNA) · [1TRA](https://www.rcsb.org/structure/1TRA)

Use Fast Anything 3.1.1 or a compatible version in an isolated copy of the source directory. The scan runs the actual multichain drawing workload in whole-command mode. The prepared trial checks the complete hashes produced by the workload and runs the unit tests from `fast.toml`.

```bash
comparison=$(mktemp -d)
mkdir "$comparison/benchmarks"
cp rna3d_drawna.py fast.toml "$comparison/"
cp -R tests "$comparison/"
cp benchmarks/workload.py benchmarks/1s72-camera.json "$comparison/benchmarks/"
patch -R -p1 -d "$comparison" < benchmarks/renderer.patch
candidate=$(pwd)
export FAST_ANYTHING_HOME="$(mktemp -d)"
cd "$comparison"
fast-anything scan --whole --no-infer -- python -B benchmarks/workload.py "$work/1S72.pdb"
fast-anything context
fast-anything prepare --native --focus 'rna3d_drawna.py::[workload]'
# Copy the candidate module into the trial directory printed by prepare.
fast-anything verify --runs 11
fast-anything diff
cd "$candidate"
python -B benchmarks/compare.py "$comparison" "$candidate" "$work/1S72.pdb" --runs 15
```

## Measured results

Both comparisons use the first correct Python version reconstructed by reversing `benchmarks/renderer.patch`. The 1994 ANSI C and SGI GL executable was unavailable for comparison. `cProfile` identified repeated atom-field processing, projections and SVG formatting. The retained patch filters non-anchor records earlier, reuses per-point projections and bounds formatting caches to each SVG export.

Apple M4 Pro, macOS arm64, CPython 3.14.10. Each sample renders and exports the full 1S72 workload six times on one thread.

| Measurement | First correct version | 0.1.0 | Speedup | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Fast Anything process, 11 runs | 439.3 ms | 325.6 ms | 1.35x | 1.25-1.49x |
| Independent process, 15 pairs | 752.4 ms | 524.7 ms | 1.43x | 1.32-1.48x |
| Independent PDB parse phase | 309.8 ms | 210.1 ms | 1.47x | 1.31-1.53x |
| Independent render phase | 70.0 ms | 37.7 ms | 1.86x | 1.75-1.94x |
| Independent SVG export phase | 160.7 ms | 75.4 ms | 2.13x | 1.91-2.17x |
| Independent JSON serialization phase | 118.8 ms | 114.2 ms | 1.04x | 0.97-1.09x |
| Median process peak RSS | 80.02 MiB | 77.33 MiB | | |

All paired samples matched both complete output hashes. The independent timing launches a new `python` process under `/usr/bin/time` on each side. Both sides receive two warmups, and the measured pairs alternate order. Times are medians. Independent intervals use a paired bootstrap.
