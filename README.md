# rnadisplay

Open a saved two-dimensional RNA drawing in an offline web viewer.
Pan, zoom and inspect original residue identities while controlling
backbone, base-pair, stacking and other contact layers independently.
The viewer uses the stored centers and edges directly.

This is a focused reconstruction of the display behavior described for the
original UNIX graphics workstation program. The historical executable and
source were unavailable for comparison. [Muller et al. 1993](https://doi.org/10.1093/bioinformatics/9.5.551)

## Open the viewer

Open [index.html](index.html) in a browser from an extracted checkout.
The app and its public 1EHZ example are local files. No server, runtime
dependencies or internet access are needed once the checkout is available.
To open another positioned layout, use **Open layout**.

- Use **+**, **−**, or the wheel to zoom. **Fit** restores the declared canvas.
- Drag the drawing to pan. Arrows also pan when the drawing has focus.
- Click or tap a residue to inspect its original ID, label, chain and position.
  The displayed position is rounded for readability. The full value is in
  the position field's tooltip and the SVG data attributes.
- Toggle layers to see the included edge types. Dashed pairs indicate an
  explicit pseudoknot flag from the input layout.
- **Refresh** redraws the last valid file with the same zoom, pan, selections
  and layer settings. To load an edited disk file, use **Open layout** again.

On touch devices, drag with one finger and use the zoom buttons. On desktop
you can tab to a residue and press Enter or Space to select it. With the
drawing focused, **+**, **−** and **0** zoom or fit.

## Saved layout format

The viewer accepts JSON with a `canvas` object containing `width`, `height`
and `font_size`. Each `residues` row needs a unique string `id`, a string
`label`, and finite `x` and `y`. A `chain` can be included. Each
`edges` row needs a unique `id`, `kind`, and exact residue IDs in
`source` and `target`. Extra data from the producer stay in the loaded
document. The layout can come from any producer that meets the schema.

The embedded example is the frozen RNAView 3.0.0 derived layout of public
yeast tRNA structure 1EHZ. Its 76 positioned residues and 172 edges are
checked against all SVG positions and endpoints in the browser test. See
[example provenance](examples/PROVENANCE.md).

The original `rnadisplay` command loaded the historical drawing format.
Use the web viewer for positioned JSON. It does not recalculate a layout
or add structural annotations.

## Tests

The viewer works without npm. Its test harness requires Node 20 or
newer and a real Chromium browser. When installed, Google Chrome on
macOS is used automatically. Otherwise set `RNA3D_CHROMIUM` to a compatible
executable, or install the Playwright Chromium bundle.

```sh
npm ci
npx playwright install chromium
npm test
npm run bench
```

The Playwright tests use desktop Chromium and iPhone 13 emulation.
See the [benchmark](benchmarks/README.md) for measurement methods.
