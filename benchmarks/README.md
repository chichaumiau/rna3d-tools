# RNArtistCore directory rendering

This update builds on upstream RNArtistCore 0.4.9
(`416c62597927b9a10b914709136ad58d31f44bc0`). It runs the built-in directory
script through the existing Kotlin drawing builders and initializes the script
engine only when needed. A generated script must match the default template
before this optimization can run. Quantitative themes, explicit `.kts` input
and directory resume continue through the Kotlin interpreter.

## Build and draw

Install JDK 17, Maven and Python 3.10 or newer. Python is used for the tests and
benchmark. Run these commands from the repository root.

```sh
mvn -B -ntp -T 1 clean package
jar="$PWD/target/rnartistcore-0.4.9-jar-with-dependencies.jar"
tmp=$(mktemp -d)
mkdir "$tmp"/input
cp samples/1ehz.pdb "$tmp"/input/
java -Djava.awt.headless=true -jar "$jar" -d "$tmp" --with-svg --no-png
ls "$tmp"/drawings/input/1ehz_A.svg "$tmp"/input/1ehz_A.kts
```

This draws the public yeast phenylalanine tRNA structure 1EHZ. Replay the
saved script in the same directory with:

```sh
java -Djava.awt.headless=true -jar "$jar" "$tmp"/input/1ehz_A.kts
```

The batch expects structural files in subdirectories. Keep input names
distinct within one directory. Use a fresh output directory when comparing
versions. The existing directory command can skip files with previously
computed previews. Native PDB mode uses RNArtistCore's own annotation
routine. The layouts represent structural drawings in canvas coordinates.
For a drawing based on RNAView output, with original interactions, replay
scripts and a node position table, see [Draw an RNAView report](../examples/rnaview/README.md).

The existing commands keep their syntax.

| Purpose | Command after `java -jar "$jar"` |
| --- | --- |
| Run a user script | `plot.kts` |
| Draw one local file | `-f structure.vienna --with-svg --no-png` |
| Draw a directory | `-d batch --with-svg --no-png` |
| Resume a directory | `-d batch --from sample --with-svg --no-png` |

Repository and authorship are documented upstream. [RNArtistCore](https://github.com/fjossinet/RNArtistCore)

## Verify a build

```sh
python3 -B benchmarks/verify.py "$jar"
```

The verification script checks that every expected SVG parses, no input is
changed, filenames are stable and a saved layout can be replayed. Comparisons
with the frozen upstream JAR use `--baseline /path/to/upstream.jar`. The test
suite exercises different canvas dimensions, PNG and SVG together, a
quantitative color theme, user scripts, restart behavior and invalid input.
The fixtures are the bundled 1EHZ PDB, the bundled CRW D. radiodurans RNase P
CT and a toy Vienna diagram used only to test drawing.

The upstream renderer can emit invalid coordinates for invisible
zero-size numbering labels when a large diagram is fitted to a small
explicit canvas. The RNase P example reproduces this behavior at 620 by
470 in both builds. Use the default canvas or a larger explicit size.
Upstream saved scripts round some junction radii to two decimal places.
For the RNase P fixture, loading the saved layout also changes the SVG
ordering of some labels relative to the initial drawing. Both builds produce
the same initial drawing and the same replay. Each build also reproduces
the replay byte for byte on successive runs.

## Reproduce performance

Build the baseline and candidate with an identical JDK, Maven version and
flags. The benchmark alternates which executable runs first, uses the same
inputs in fresh directories and times CLI startup through file output. It
compares SHA-256 digests of all SVG and replay files in every run. It normalizes
the temporary directory prefix in replay files and progress messages, and
includes any differences in rendering, labels, or order.

```sh
python3 -B benchmarks/compare.py /path/to/upstream.jar "$jar" --runs 10
fast-anything scan --whole --workload mixed-svg
```

Fast Anything 3.1.1 measured the three-file mixed batch in whole-workload mode
on macOS arm64 with OpenJDK 17.0.21.1. The verifier ran the build and tests and
compared output manifests exactly. Ten timings on each side gave 2.827 s for
the upstream executable and 1.032 s for the candidate (2.74x, 95% interval
2.71-2.77x). Tool-measured peak memory was 62% of baseline. Java Flight Recorder
sampled the original executable and identified repeated Kotlin script
compilation on the generated directory path. For the other workloads use the
paired script above with the same two executables.

An independent run alternated the executables for ten measured pairs
after one warm-up per executable. Every pair matched the same output
manifest. Maximum resident set size is the maximum across the measured
runs.

| Input | Upstream median | Updated median | Ratio | Peak RSS before / after |
| --- | ---: | ---: | ---: | ---: |
| One Vienna input | 2.333 s | 2.348 s | 0.99x | 451 / 444 MiB |
| Six Vienna inputs | 2.780 s | 0.760 s | 3.66x | 482 / 127 MiB |
| PDB, CT and Vienna batch | 2.794 s | 0.993 s | 2.81x | 525 / 295 MiB |
