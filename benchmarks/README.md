# Performance reproduction

This comparison uses the first working local reconstruction as its baseline.
The original SGI distribution was unavailable. The measured change indexes
contiguous canonical spans once per input, then searches their strings in
source order. Each hit still uses the same original residue records.

Fetch the fixed public test structure and check its digest.

```sh
curl -fL https://files.rcsb.org/download/1S72.pdb -o 1S72.pdb
echo "8d8dc3e2bf605928b6d2063d1db28b3ac8c410b5082a825f70ee47e9a147d4a8  1S72.pdb" | shasum -a 256 -c
python -m pip install .
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m benchmarks.lookup "$PWD/1S72.pdb"
```

The workload reads one PDB and performs 180 fixed queries. Both versions
return 5,680 hits in the same order. The SHA-256 of all serialized lookup
results is `6a61e4ca3d1fa84a59a8b137cde94cd44431a5e5185fa254523b86c6630161b0`.

Create a separate baseline copy of this source tree and reverse the included
optimization patch in that copy. On macOS, compare the two source directories
using the same installed Python and NumPy versions.

```sh
git apply -R benchmarks/indexed-spans.patch
python -B benchmarks/paired_macos.py /path/to/baseline /path/to/candidate /path/to/1S72.pdb
python -B benchmarks/paired_macos.py --single /path/to/baseline /path/to/candidate /path/to/1S72.pdb
```

For Fast Anything, run the commands from the baseline copy and apply the
forward patch in the editable workspace returned by `prepare`.

```sh
fast-anything scan --whole --no-infer -- python -B -m benchmarks.lookup /path/to/1S72.pdb
fast-anything prepare --native --focus 'rna3d_manip.py::[workload]'
fast-anything verify --runs 11
```

Results on Apple M4 Pro arm64 with macOS, Python 3.14.10 and NumPy 2.5.5:

| Workload | Baseline | Candidate | Ratio |
| --- | ---: | ---: | ---: |
| Fast Anything, 11 runs | 0.68758 s | 0.14358 s | 4.789x |
| Independent lookup batch, 12 alternating pairs | 0.71221 s | 0.15243 s | 4.672x |
| Independent single lookup CLI, 12 alternating pairs | 0.14869 s | 0.14408 s | 1.032x |

Fast Anything v3.1.1 session `mxx1nsuf-5b298ab12a`, attempt `a1`, observed
exact stdout and a 4.672x to 5.033x ratio interval. In the independent lookup
batch, median peak RSS was 54.39 MiB before and 54.61 MiB after. The single
lookup difference is small and no single-call speedup is claimed. No timing
claim is made for geometric overlays or contact distance calculations.
