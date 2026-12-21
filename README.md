# NUCLIN standalone

NUCLIN prepares geometry restraints for a deposited nucleic-acid structure.
This package isolates the Java preprocessing implementation from Assemble2.
It reads a legacy fixed-width atom deck and produces solver-readable input
without running a refinement solver or changing the input directory.

## Install and run

Use a JDK 17 installation on macOS or Linux. Set `JAVA_HOME` if `java`,
`javac` and `jar` are outside `PATH`. Python 3 is required for tests and the
example converter.

```sh
sh build.sh build
java -jar build/nuclin.jar build/dictionaries tests/fixtures/1ehz-a1-9 example-output
python3 -B -m unittest discover -s tests -v
```

The build folder is the complete installation. It contains `nuclin.jar`
and four restraint dictionaries, and can be moved as a unit. The final
argument must be a new directory under an existing writable parent.
Successful conversion produces three files.

| File | Content |
| --- | --- |
| `NUCLIN.OUT` | Preprocessing report and diagnostics |
| `LSQ.DAT` | Section counts, orthogonal cell, and dictionary weights |
| `LSQ.INP` | Fixed-width atom rows and indexed distance, plane, chirality, and contact restraints |

The input directory contains `NUCLIN.DAT`, `ATOMS.DAT`, and `HBND.DAT`.
An empty `HBND.DAT` requests no user-supplied hydrogen bonds. This release
verifies canonical RNA in the legacy `MODEL` path and zero optional
refinement flags. Historical optional modes and arbitrary PDB/mmCIF
conversion have not been qualified. The sample converter handles one
contiguous canonical interval from a deposited PDB file. Translate `OP1`,
`OP2`, and `OP3` into the corresponding legacy phosphate labels when
preparing such a deck. Coordinates and distance targets use angstroms.

The included example is yeast phenylalanine tRNA, 1EHZ chain A, residues
1 through 9. It yields 194 atoms, 680 distances, 9 planes, 36 chirality
restraints, and 527 contacts. The tests verify exact output hashes,
section counts, coordinate rows, dictionary weights, and all signed
chirality-distance references for that fixture. [RCSB PDB 1EHZ](https://www.rcsb.org/structure/1EHZ)

## Provenance

The pinned MIT-licensed Java rewrite and dictionary material come from
Assemble2 commit `1e8840f8973d18168f1bd8fc1565313096119ecd`. The performance
baseline is this same standalone Java implementation with the compatible
CLI and tests, before the chiral lookup optimization. The frozen outputs
attest to the Java port. The legacy Fortran writer can use a different
restraint ordering. [Pinned Assemble2 source](https://github.com/fjossinet/assemble2/tree/1e8840f8973d18168f1bd8fc1565313096119ecd)

For data checksums, matched measurements and the Fast Anything workload,
see [benchmark reproduction](benchmarks/README.md).
