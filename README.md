# NUCLSQ command-line refinement

NUCLSQ runs the geometry-only least-squares solver from the MIT-licensed
Assemble2 Java port at `1e8840f8973d18168f1bd8fc1565313096119ecd`. It reads
a frozen `LSQ.DAT` control deck and its companion `LSQ.INP` restraint deck.
The CLI is independent of Assemble2's GUI and NUCLIN. The Java source
retains the original implementation credits and license.

[Assemble2 source](https://github.com/fjossinet/assemble2/tree/1e8840f8973d18168f1bd8fc1565313096119ecd)

[Westhof et al., original refinement study](https://pubmed.ncbi.nlm.nih.gov/3897553/)

## Build and run

Use JDK 17 or newer. Set `JAVA_HOME` if Java is outside your `PATH`.

```sh
./build.sh
java -jar build/nuclsq.jar examples/1ehz result-1ehz 6
```

The third argument is the number of outer refinement cycles, from 1 to 30.
Choose a new output directory under an existing parent. The command keeps
the input files intact. A successful output contains the original restraint
deck, the working control deck, `trace.tsv`, each `cycle-XX.OUT` report,
the accumulated shifts `SHFTS.BIN` and the final coordinates `ATOMS.hd`.
The residual in `trace.tsv` is the weighted mean squared distance error
evaluated before each corresponding coordinate update. Weights come from
the supplied control deck. The legacy reports retain their run timestamps.

This entry point requires the geometry-only control mode. Diffraction,
temperature or occupancy optimization, torsion, pseudorotation and extra
symmetry modes are rejected explicitly. The independently quantified
fixtures cover the distance-restraint path. Do not use the example deck's
distance targets or weights as a substitute for an experimental restraint
model.

## Validate

```sh
python3 -B tests/check.py
```

The check derives a closed-form two-atom contraction, checks the zero-error
and degenerate paths, and independently recomputes the public example's
distance residuals and final coordinates from the emitted shifts. The
frozen 1EHZ fixture derives from public yeast tRNA coordinates. See the
example provenance for hashes and regeneration.

[RCSB PDB 1EHZ](https://www.rcsb.org/structure/1EHZ)

## Performance

The optimized solver reconstructs and writes the final coordinates once
after the final cycle. Every cycle still follows the same numerical path
and writes the same residuals, shift history and report. Both builds were
measured on Apple M4 Pro with JDK 17.0.21.1 and two logical JVM processors.

| Test | Baseline | Optimized | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything, 11 runs per build | 1.115 s | 0.615 s | 1.81x |
| Independent, 12 alternating pairs | 1.145 s | 0.633 s | 1.81x |
| Independent median peak RSS | 173.54 MiB | 181.02 MiB | +4.31% |

The matched workload includes startup, all six cycles and final output.
Fast Anything's 95% speedup interval was 1.717x to 1.854x. The baseline is
the first tested standalone build with equivalent numerical and output
semantics. The complete scientific output digest agreed on every pair.

To repeat the comparison, build the baseline in a separate worktree at
`06b8ba8daee1c7e8b7f9c8d20f10db1e960fe15c`, then build this revision.

```sh
fast-anything scan --whole --workload public-geometry-refinement
python3 -B benchmarks/compare.py /path/to/baseline/nuclsq.jar build/nuclsq.jar
```
