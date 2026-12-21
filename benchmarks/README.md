# Vector export performance

The benchmark writes PostScript and SVG for the same frozen layout
containing 1,800 labels and 1,800 edges, then compares output digests.
File generation, parsing, validation and writes are timed. All
output bytes were identical with the direct implementation at
`8e1ae63`. The baseline is the first implementation of this
reconstruction.

| Method | Direct | Indexed | Speedup |
| --- | ---: | ---: | ---: |
| Fast Anything 3.1.1, 13 runs per side | 160.96 ms | 49.00 ms | 3.28x |
| Independent alternating comparison, 13 pairs | 155.65 ms | 45.37 ms | 3.43x |

The measurements used one Python process per command on an Apple M4 Pro
running macOS. Median peak RSS in the independent run was 18.53 MiB
and 18.64 MiB. Fast Anything session `mxwxuswt-bc638a9b5a` compared
stdout digests and ran the unit tests. Its measured interval was 3.23-3.34x.

Run both versions from fresh checkouts with the same Python.

    work=$(mktemp -d)
    git worktree add --detach "$work/direct" 8e1ae63
    python -B benchmarks/compare.py "$work/direct" .

The speed benchmark repeats the bundled drawing. Separate validation
rendered the frozen 1EHZ layout after RNAView annotation and rnasearch
layout. Its SVG preserved all 76 residue labels and all 172 edges.
Ghostscript converted the direct and optimized PostScript to a one-page
PDF matching the SVG's 510 by 240 point view box.
