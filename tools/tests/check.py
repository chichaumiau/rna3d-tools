"""Validate an installed copy against deterministic linked RNAML projects."""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from project_fixture import generate


HERE = Path(__file__).resolve().parent
EXPECTED_BATCH = (
    "Loaded 12 projects with 72 sequences of 32 residues\n"
    "model digest 0c12f320c2bdb4bbec873e8011395f7922cf7a2d49ff5f7fa22a35c9239df3e4\n"
)


def run(install, desktop, bpviewer):
    java_home = os.environ.get("JAVA_HOME")
    java_bin = Path(java_home) / "bin" if java_home else None
    java = str(java_bin / "java") if java_bin else "java"
    javac = str(java_bin / "javac") if java_bin else "javac"
    with TemporaryDirectory(prefix="assemble2-check-") as scratch:
        temporary = Path(scratch)
        classes = temporary / "test-classes"
        classes.mkdir()
        classpath = os.pathsep.join(str(path) for path in (install / "classes", install / "lib/*"))
        subprocess.run(
            [javac, "-J-XX:ActiveProcessorCount=2", "-cp", classpath, "-d", str(classes),
             str(HERE / "ProjectBatch.java"), str(HERE / "DesktopReplay.java"),
             str(HERE / "ViewerReplay.java")],
            check=True, timeout=30,
        )
        isolated_java = [
            java, "-Xmx512m", "-XX:ActiveProcessorCount=2", f"-Duser.home={temporary}",
            f"-Djava.util.prefs.userRoot={temporary / 'prefs'}", f"-Dassemble2.home={install}",
            "-Dassemble2.offline=true", "-Dhttp.proxyHost=127.0.0.1", "-Dhttp.proxyPort=9",
            "-Dhttps.proxyHost=127.0.0.1", "-Dhttps.proxyPort=9",
        ]
        test_classpath = os.pathsep.join((str(classes), classpath))
        batch = temporary / "linked-layouts"
        generate(batch, 72, 32)
        result = subprocess.check_output(
            [*isolated_java, "-Djava.awt.headless=true", "-cp", test_classpath, "ProjectBatch",
             str(batch), "72", "32", "12"],
            text=True, timeout=30,
        )
        if result != EXPECTED_BATCH:
            raise ValueError(f"Project semantics changed: {result!r}")
        print(result, end="")
        if desktop:
            gui = temporary / "Display Example"
            generate(gui, 1, 16, desktop=True)
            subprocess.run(
                [*isolated_java, "-cp", test_classpath, "DesktopReplay", str(gui)],
                check=True, timeout=45,
            )
        if bpviewer:
            browser = temporary / "Shared Coordinates"
            generate(browser, 2, 16, desktop=True, alignment=True)
            subprocess.run(
                [*isolated_java, f"-Dassemble2.bpviewer={bpviewer}",
                 f"-Dassemble2.bpviewer.peer={install / 'viewer/peer.mjs'}",
                 "-cp", test_classpath, "ViewerReplay", str(browser)],
                check=True, timeout=65,
                env=dict(os.environ, ASSEMBLE2_VIEWER_TEST="1", ASSEMBLE2_VIEWER_HEADLESS="1"),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installation", type=Path)
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--bpviewer", type=Path,
                        help="also replay the shared viewer with this installed bpviewer command")
    args = parser.parse_args()
    run(args.installation.resolve(strict=True), args.desktop, args.bpviewer)


if __name__ == "__main__":
    main()
