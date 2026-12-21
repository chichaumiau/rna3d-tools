# Build and verify RNArtist 1.1.3

This maintenance update is based on RNArtist commit
`4be253abb4438fa90fe31d0102f2591b5ba42aac`. It guards early resize
events until the drawing canvas is ready and shows the main window
as soon as the original scripting-engine warm-up finishes.

Install JDK 21, Maven, Python 3, and a graphical session. Run these
commands from the source directory.

```sh
sh benchmarks/install-core.sh
python3 -B benchmarks/desktop.py build
python3 -B benchmarks/desktop.py launch
```

The first command obtains and verifies the public RNArtistCore source
archive for `f75599709f28894f7b7c7a276a4ea0bb3973f46d`, matching the
GUI's declared 0.4.2-SNAPSHOT API. It builds that version into your Maven
repository. Set `RNARTIST_CORE_ARCHIVE` to reuse a matching local archive.
Set `MAVEN_LOCAL_REPO` to use a separate repository. The original GUI
version, selected JavaFX 20.0.2 distribution and Kotlin 1.9 compiler
remain part of this build. Provenance and original credits are recorded
upstream. [RNArtist](https://github.com/fjossinet/RNArtist)

## Replay an edit in the desktop application

```sh
python3 -B benchmarks/desktop.py replay
```

The replay drives controls on the visible JavaFX stage. Use an X11 graphical
session on Linux, including a virtual X server in CI. The test opens a fixed
Vienna fixture, uses the detail toolbar and undo and redo actions, confirms
the save through the dialog, verifies the generated SVG, then reopens the
saved Kotlin script and checks the residue count and edited theme. All test
files and settings are created under a temporary directory.

To draw an existing local structure in the application, open the 2D database
or a script from the file controls. Select the folder containing the drawing,
choose its preview, and use the detail controls to edit the display. The
save action updates the script and its configured preview file. The
SVG export control opens the platform's file chooser.

## Measure startup

```sh
fast-anything scan --whole --workload desktop-first-paint
python3 -B benchmarks/compare.py /path/to/baseline.jar target/rnartist-1.1.3.jar
```

The Fast Anything workload opens the real desktop app and observes a JavaFX
pulse after the main stage becomes visible. Maven and harness compilation run
as preparation. The independent comparison also measures elapsed process time
and peak RSS. Timing runs use the same JDK, JavaFX modules, fixture and display.

On macOS arm64, Fast Anything 3.1.1 measured 12.797 s before and
8.771 s after the startup change, for a 1.46x speedup with ten runs
per build and a 95% interval of 1.443x to 1.474x. The baseline includes
the startup race fix. The trial checks rebuilt both versions and
ran the full desktop edit and replay. Measured peak memory was 95% of
the baseline. Startup timings include Java, JavaFX and desktop overhead.

Ten independent alternating pairs after one warm-up per build yielded
these macOS arm64 results.

| Observation | Baseline | Updated | Ratio |
| --- | ---: | ---: | ---: |
| Median first visible JavaFX pulse | 6.753 s | 2.701 s | 2.50x |
| Median elapsed process time | 12.606 s | 8.566 s | 1.47x |
| Maximum peak RSS | 591 MiB | 586 MiB | 0.99x |

The first pulse follows the actual window opening. Elapsed process time
also includes starting and shutting down JavaFX, the JVM and the replay
harness. These measurements are for application startup.
