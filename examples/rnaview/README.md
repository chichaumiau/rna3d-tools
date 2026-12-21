# Draw an RNAView report

This example starts with the two local outputs of one RNAView 3.0.0 run.
RNAView supplies the residue identifiers and interaction records.
RNArtistCore draws one chain at a time and exports canvas coordinates.

From the repository root, build the JAR described in the
[directory rendering guide](../../benchmarks/README.md). Then run:

```sh
jar="$PWD/target/rnartistcore-0.4.9-jar-with-dependencies.jar"
root=$(mktemp -d)
cp samples/1ehz.pdb "$root/1ehz.pdb"
rnaview "$root/1ehz.pdb"
python3 -B examples/rnaview/render_bundle.py \
  "$root/1ehz.pdb.out" "$root/1ehz.pdb.stacks.json" "$root/bundle"
RNARTIST_RENDER_BUNDLE="$root/bundle" java -Djava.awt.headless=true -jar \
  "$jar" examples/rnaview/layout_coordinates.kts
```

The bundle contains:

- `interactions.out` and `stacks.json` copied byte for byte.
- `annotation.json` mapping stable residue IDs to chain, residue number,
  insertion code, original residue name, positional index and display label.
  Each pair-block row has its raw text, source line and display status.
- `input/*.vienna` with one layout input per chain.
- `layout.tsv` with node positions and labels in canvas coordinates.
- `svg/*.svg` and the generated replay scripts beside the Vienna files.

The Vienna representation accepts cis Watson-Crick annotations whose
mapped endpoints are within one chain and do not cross or share an already
drawn endpoint. Other pair and stacking records stay in the annotation
bundle. Unrecognized records remain traceable to the original report.
A modified residue retains its original component name even when its
letter is normalized for rendering. The layout TSV uses the matching
Vienna filename and position to join to the manifest.

Use text and stacking reports from the same input and model. The adapter
cross-checks printed chain, residue and insertion code against the stacking
report before including an edge. A row whose numbering cannot be reconciled
remains in the source layer. This example uses RNAView's PDB-formatted report.
