# Browser replay benchmarks

The harness opens the local viewer in Chromium, waits for the 1EHZ
example to render, selects a residue, and uploads a synthetic drawing
with 1,140 residues and 1,418 edges. It selects a residue in that drawing,
runs 60 native browser keyboard inputs for zoom, pan, and fit, and
clicks Refresh. Animation frame barriers let the browser present the
updated SVG during the replay. The benchmark verifies an identical
digest for all displayed residue labels, edge endpoints, layers, camera
and selection.

Apple M4 Pro, Node 26.10.0, Chrome 159.0.8154.108, Playwright 1.66.0.
The reference is the first correct reconstruction, which rebuilt the SVG
on camera input. The new version keeps that scene and updates the camera
transform. The browser still constructs the scene when first loading or
refreshing the document. A Chromium CDP sample located work in constructing
SVG elements and replacing the scene during navigation.

| Measurement | Baseline median | Optimized median | Speed ratio |
| --- | ---: | ---: | ---: |
| Fast Anything full replay, 11 runs per side | 2.447 s | 1.766 s | 1.386x |
| Independent full replay, 13 paired runs | 2.402 s | 1.712 s | 1.404x |
| Independent first presented 1EHZ frame | 58.31 ms | 60.47 ms | 0.964x |
| Independent first presented upload frame | 121.78 ms | 122.46 ms | 0.994x |
| Independent repeated interaction phase | 1,451.92 ms | 784.30 ms | 1.851x |
| OS runner peak RSS on the replay | 359.11 MiB | 219.25 MiB | |

The full replay includes browser launch, browser input, rendering checks and
shutdown. Frame measurements begin at page navigation or file upload and
finish after the UI readiness check and two animation frames. The full
independent replay 95% paired bootstrap interval is 1.373x to 1.421x.
Both first-frame intervals encompass 1.0x. RSS is the OS-reported maximum for
the replay command. It does not sum GPU memory or resident bytes across all
browser subprocesses. No historical workstation timing is claimed.

Run from the checkout with Playwright and a compatible browser installed.
The two copies use the same fixture and browser settings.

```sh
source=$(pwd)
baseline=$(mktemp -d)
cp -R index.html viewer.css viewer.js demo-data.js package.json package-lock.json +  benchmarks tests "$baseline/"
git -C "$baseline" apply --unidiff-zero --reverse "$source/benchmarks/camera-transform.patch"
npm --prefix "$baseline" ci --ignore-scripts
node benchmarks/compare.mjs "$baseline" "$source" 13
```

To run 100 real browser interaction cycles separately, use
`node benchmarks/stability.mjs`. The Fast Anything workload
`viewer_replay` is in `fast.toml`.
