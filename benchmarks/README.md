# Drag replay benchmark

The replay drives a Chromium window from a physical pointer-down into a
series of deterministic pointer-move events. It checks twelve intermediate
positions and every SVG residue and edge at the end of the replay and
after physical pointer-up. The default 1EHZ fixture moves the 14 residues
of helix H1 across 4,800 events. The 968-residue 1X8W drawing replays 480
events for a single residue. The recorded command peak RSS comes from
`/usr/bin/time`. In-browser timing covers event processing and a final SVG
geometry query. It excludes compositor frame pacing and physical pointer
latency.

From the release directory, create a disposable copy and apply the patch
that restores the first correct all-redraw renderer. Install the same
locked test dependency in both directories. Ensure the two copies use the
same Chrome or Chromium executable.

```sh
baseline=$(mktemp -d)
tar --exclude=.git --exclude=node_modules -cf - . | tar -xf - -C "$baseline"
(cd "$baseline" && git apply --unidiff-zero benchmarks/all-redraw.patch && npm ci)
npm ci
python3 benchmarks/paired.py "$baseline" "$PWD" --pairs 12
python3 benchmarks/paired.py "$baseline" "$PWD" --pairs 12 --rnaml "$PWD/fixtures/1X8W/1X8W.pdb.xml"
```

The second run expects an independently generated 1X8W RNAML produced using
the same RNAView analysis steps described in the main README. The command
prints every measurement and aborts if the replay outputs differ.

Fast Anything uses the same replay and the locked browser tests. Run the
scan in the all-redraw directory. Select `assets/drawing.js` as the scope,
replace only that renderer in the trial checkout with the optimized file,
and rerun verification. `--whole` measures the command including Chrome
startup, navigation, interaction and drawing snapshot generation.

```sh
fast-anything scan --cwd "$baseline" --whole --workload helix-drag
fast-anything prepare --cwd "$baseline" --session YOUR_SESSION --native --focus assets/drawing.js
fast-anything verify --cwd "$baseline" --session YOUR_SESSION --attempt a1 --runs 11
```

Copy the optimized file into the trial directory printed by `prepare` and
run `npm ci` there if the checkout does not already have test dependencies.
