# BPViewer selection protocol v1

A host and the viewer exchange a JSON message for one displayed coordinate
source. BPViewer accepts the message through `window.bpviewer.setSelection(message)`.
It returns the resolved message synchronously and dispatches it as the detail of
the `rna3d:selection` event on `window`. The module signals readiness by
assigning `window.bpviewer`. Listen to this event for picks made directly in
the 3D canvas and filter by `origin` when forwarding events between viewers.

```json
{
  "schema": "rna3d.selection/v1",
  "structure": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "origin": "2d",
  "residues": [{
    "model": 4,
    "authChain": "A",
    "authSequence": "7",
    "insertion": "A",
    "component": "G",
    "labelChain": null,
    "labelSequence": null,
    "assemblyOperator": null
  }]
}
```

- `structure` is the SHA-256 of the exact unmodified source bytes. A host
  can use `window.bpviewer.structure` to read the token of the displayed
  snapshot. Use an empty `residues` list to clear a selection.
- `model` is the deposited PDB model number, with 1 for a PDB without a
  MODEL record. `authChain` and `authSequence` are the author identifiers
  written as strings. Use the empty string for an absent chain or insertion
  code and preserve insertion code case.
- `component` is the PDB residue name from the source, such as `5MU`.
  The PDB reader emits `null` for the label aliases and assembly operator.
- Selection identity consists of `structure`, `model`, `authChain`,
  `authSequence`, `insertion`, `component`, and `assemblyOperator`. Label
  fields stay available as source metadata. Residue order is preserved and
  repeated requests for the same key appear once.

The resulting message adds `atoms` (ordered IDs of source atom records)
and `unresolved` (unmatched requested identities and a reason). For PDB,
each `atoms` entry is `pdb:<one-based-source-line>`, qualified by
`structure`. The dataset's atom record preserves the exact model via its
residue key, raw atom serial, atom name, alternate location and parsed
coordinates. Alternate locations remain distinct. A click emits a
residue selection from the atom hit by the 3D backend. It never guesses a
residue based on number alone.

The visible canvas contains one PDB model. A resolved same-model
selection switches to the selected model when needed. A deliberately
mixed-model request resolves atom IDs across the file and highlights
visible atoms in the current model.

Consumers can run `bpviewer serve <dataset.json>` and open the printed
loopback URL. This JavaScript boundary is the shareable viewer contract.
Embedding applications can use it through a WebView or an equivalent
JavaScript bridge. The server accepts reads for the page, dependency and
display dataset. It does not offer remote control endpoints or write
coordinate files.
