# Assemble2: visualize, construct and study RNA architectures

## Maintaining existing local projects

Use JDK 17 and Python 3 on macOS arm64 or Linux x86-64. Build into a new
directory with a writable parent:

```sh
python3 tools/install.py ./assemble2-installed
./assemble2-installed/bin/assemble2 --offline
```

The installer verifies pinned JavaFX, MyDoggy and IntelliJ Forms archives
from Maven Central. A directory with predownloaded jars can be supplied as
`--cache-dir`. When the shell does not already select JDK 17, set
`JAVA_HOME` to its installation before building or launching.

In the desktop app, open an existing Assemble project with the **File**
menu. Clicking a plotted residue selects it. Alt-right-drag a selected helix
to move its 2D layout. Use Command-Z on macOS or Ctrl-Z on Linux with focus
on the canvas to undo the move. **Save Project** writes the current layout.
The saved layout and linked coordinates can be reopened independently.

`--offline` skips the server list download and initial connection. It
supports opening saved projects with plotted coordinates. Commands that
explicitly open remote services still require those services.

### Link the local coordinate viewer

Install BPViewer Local from the pinned
[A2 commit](https://github.com/chichaumiau/rna3d-tools/commit/c5420d1592fd57640fcb5961263ffe2d1fe153c3).
The Java bridge verifies the installed selection protocol. The optional peer
uses Node.js 24 and Chromium. Install its locked dependency, install Chromium
through it, then set the absolute path to the BPViewer command:

```sh
npm ci --prefix assemble2-installed/viewer --ignore-scripts
node assemble2-installed/viewer/node_modules/playwright-core/cli.js install chromium
export ASSEMBLE2_BPVIEWER=/path/to/node_modules/.bin/bpviewer
./assemble2-installed/bin/assemble2 --offline
```

Open a saved project with linked coordinates and choose **Open linked
BPViewer** from the **File** menu. The browser highlights existing atoms
when you select their residue on the Swing canvas. An atom click in
the browser switches to the linked molecule and selects the exact residue
on the Swing canvas. The bridge uses RNAML molecule names as chain
identifiers and preserves source residue labels, including insertion codes.
Projects with duplicate active molecule names require disambiguation.

Close the browser window or choose **Disconnect linked BPViewer** to stop
the peer. Opening it again uses the current project and Swing selection.
The original Chimera integration is separate.

The bridge passes existing coordinates to the local peer and keeps the
original atom identities. A residue lacking coordinates stays unselected
in the browser. The temporary dataset uses a SHA-256 of the serialized
RNAML atom snapshot for source identity.

Run the installed-loader checks and the desktop replay from the checkout:

```sh
python3 -B tools/tests/check.py ./assemble2-installed
python3 -B tools/tests/check.py ./assemble2-installed --desktop
python3 -B tools/tests/check.py ./assemble2-installed --desktop --bpviewer "$ASSEMBLE2_BPVIEWER"
```

The desktop check requires a graphical session. On Linux, use
`xvfb-run -a` to provide a display for the replay. The test opens a Swing
frame, clicks a residue, drags a helix, restores the layout through Undo,
saves using the **File** menu, and checks the reopened layout and linked
coordinates. The optional browser replay verifies forward selection, a
real browser pick into a second chain with the same residue number,
disconnect and reopening. The fixtures are generated for display and
serialization tests.

The project loader reuses its configured RNAML parser for successive
documents. Twelve alternating pairs on one Apple M4 Pro and JDK 17
compared the fresh installation with a JDK-compatible implementation
that constructs a parser for every document. Reloading 72 linked layouts
twelve times took 0.667 s before and 0.522 s after, with identical output
bytes. Median peak RSS was 258.9 MiB before and 227.2 MiB after. The
separate Fast Anything whole-command run measured 0.724 s before and
0.579 s after. These measurements include startup of the benchmark JVM.

A separate live Swing workload opened, painted and clicked the reference
residue of a saved 72-layout project 18 times. Fast Anything measured
2.849 s before and 2.792 s after with identical results. Timing variation
covered the measured difference, so this run establishes no GUI speedup.

The original MIT license and attribution are in
[Assemble2/LICENSE](Assemble2/LICENSE).

## Original project overview

Main features:

* Assemble2 allows you to visualize and edit RNA structures described in a file (CT, BPSep, FASTA, PDB) or recovered from databases (RFAM, PDB, SSTRAND).
* Assemble2 provides a panel dedicated to the dispaly and the interactive manipulation of an RNA secondary structure (2D).
* if the 2D is derived from a solved 3D, Assemble2 can load this 3D into to the viewer [UCSF Chimera](http://www.cgl.ucsf.edu/chimera/).
* Assemble2 keeps a link between the two structures, making the 2D a guide in the exploration of the solved 3D.
* this link makes also the 2D a guide for the construction of a new 3D. Each selection in the 2D can be used to query a database of 3D fragments to be assembled into a 3D model.
* Assemble2 is connected to RNA algorithms and databases made available as Web Services from a cloud in order to automate recurrent tasks of a working session:
  * 2D prediction from an RNA primary sequence
  * 2D annotation from an RNA tertiary structure
  * 2D plot of a secondary structure
  * query of 3D fragments from a 2D selection

Assemble2 has been developed with the Java language on MacOSX. It has been tested on MacOSX and Linux Ubuntu. But it should run on any operating system having a Java environment.

![Assemble2 description](media/poster-assemble2.png)

* [Documentation](https://github.com/fjossinet/assemble2/wiki)
* [Download and installation](https://github.com/fjossinet/assemble2/wiki/Download-and-installation)

