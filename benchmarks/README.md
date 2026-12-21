# Matched NUCLIN measurements

JDK Flight Recorder sampled the frozen Java baseline on the 2,600-atom
archaeal 5S fixture. The chiral distance row search inside `fcvt` appeared
in 165 execution samples. Each query visited distance rows in their
emitted order. The released code builds an atom-pair index while writing
those rows. Duplicate keys retain the first row and reverse lookups
retain the signed index. All measured runs emitted the same digest for
the report and both solver input files.

Apple M4 Pro, macOS 26.7.4 arm64, JDK 17.0.21.1, two processors exposed
to the JVM, 64 MiB initial and 256 MiB maximum Java heap. Each timed
process starts a JVM, converts all input decks, hashes the three output
files, and cleans up. Both versions use identical input, JVM flags and
output paths within fresh scratch directories.

| Trial | Decks per process | Runs per side | Baseline median | Indexed median | Speedup | Median peak RSS before / after |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Fast Anything `mxx1en90-196042cac8/a1`, 1S72 5S | 6 | 11 | 1.3574 s | 0.6956 s | 1.95x | |
| Independent alternating pairs, 1S72 5S | 6 | 12 | 1.4067 s | 0.7190 s | 1.96x | 288.13 / 169.59 MiB |
| Independent alternating pairs, 1EHZ fragment | 18 | 12 | 0.3632 s | 0.3522 s | 1.03x | 155.05 / 153.83 MiB |

The Fast Anything interval on the 1S72 workload was 1.850x to 2.110x.
The 1EHZ control showed near parity. Matched 1S72 throughput increased
from 4.27 to 8.35 deck conversions per second.

## Reproduction

The baseline is this source tree with `chiral-index.patch` reversed. Build
both trees with the same JDK. Run the download and conversion once before
measurement and use the same resulting directory for both versions.

```sh
curl -fL https://files.rcsb.org/download/1S72.pdb -o 1S72.pdb
python3 tests/public_fixture.py 1S72.pdb 1s72-deck 9 1 122
export NUCLIN_BENCH_DECK="$PWD/1s72-deck"
export NUCLIN_BENCH_REPEAT=6

baseline=$(mktemp -d)
tar --exclude=.git --exclude=build --exclude=1S72.pdb --exclude=1s72-deck -cf - . \
  | tar -xf - -C "$baseline"
git -C "$baseline" apply --reverse benchmarks/chiral-index.patch
(cd "$baseline" && sh benchmarks/build.sh)
sh benchmarks/build.sh
python3 -B benchmarks/paired.py "$baseline" "$PWD" --pairs 12
```

The formal run used Fast Anything 3.1.1 with the same workload. Start in
the baseline tree, prepare a native trial focused on `Nuclin.java`, apply
`chiral-index.patch` in the trial workspace, then verify the attempt.

```sh
fast-anything scan --whole --no-infer --workload constraint-batch
fast-anything prepare --native --session SESSION_ID \
  --focus src/fr/unistra/ibmc/assemble2/io/computations/rnart/Nuclin.java
fast-anything verify --session SESSION_ID --attempt a1 --runs 11
```

## Frozen input sources

The small bundled example uses 1EHZ chain A residues 1-9, `ATOM` records
with a blank alternate location or alternate `A`, and the original
Cartesian coordinates, B factors and occupancies. The other structures
are obtained from the same public archive. Original file SHA-256 digests
record the versions used for validation.

| PDB | Selection | Source file SHA-256 |
| --- | --- | --- |
| [1EHZ](https://www.rcsb.org/structure/1EHZ) | Yeast tRNA, chain A 1-9 | `3a43aefed0b6d5d8b4be47c44470e61258d0e90b5ff608f132a2c9731c9df41f` |
| [1S72](https://www.rcsb.org/structure/1S72) | Archaeal 5S RNA, chain 9 1-122 | `8d8dc3e2bf605928b6d2063d1db28b3ac8c410b5082a825f70ee47e9a147d4a8` |
| [4TNA](https://www.rcsb.org/structure/4TNA) | Held-out yeast tRNA, chain A 59-76 | `ec88291bec667e33de2e34b92829b7f53ea187adf4747cf390620050443b5edd` |
