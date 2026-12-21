"""Build and measure RNArtist in a real JavaFX desktop session."""

import argparse
import hashlib
import os
import platform
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT / "target" / "rnartist-1.1.3.jar"
CLASSES = ROOT / "target" / "desktop-replay"
MODULES = "javafx.controls,javafx.swing,javafx.web"
VIENNA = ">drawing\nACGUACGUACGU\n(((......)))\n"


def module_path():
    custom = os.environ.get("RNARTIST_JAVAFX_MODULE_PATH")
    if custom:
        return custom
    repo = Path(os.environ.get("MAVEN_LOCAL_REPO", Path.home() / ".m2" / "repository"))
    if platform.system() == "Darwin":
        classifier = "mac-aarch64" if platform.machine() == "arm64" else "mac"
    elif platform.system() == "Linux":
        classifier = "linux-aarch64" if platform.machine() == "aarch64" else "linux"
    else:
        raise RuntimeError("Set RNARTIST_JAVAFX_MODULE_PATH for this platform")
    jars = sorted((repo / "org" / "openjfx").glob(f"*/20.0.2/*-20.0.2-{classifier}.jar"))
    if len(jars) != 6:
        raise RuntimeError("Expected the six JavaFX 20.0.2 platform modules")
    return os.pathsep.join(map(str, jars))


def build():
    maven = os.environ.get("MAVEN_EXECUTABLE", "mvn")
    flags = ["-B", "-nsu", "-ntp", "-T", "1", "-Djava.version=21"]
    if repo := os.environ.get("MAVEN_LOCAL_REPO"):
        flags += [f"-Dmaven.repo.local={repo}"]
    if os.environ.get("RNARTIST_MAVEN_OFFLINE") == "1":
        flags += ["-o"]
    subprocess.run([maven, *flags, "package"], cwd=ROOT, check=True)
    CLASSES.mkdir(exist_ok=True)
    subprocess.run(
        ["javac", "-proc:none", "--module-path", module_path(), "--add-modules", MODULES,
         "-cp", str(JAR), "-d", str(CLASSES), str(ROOT / "benchmarks" / "DesktopReplay.java")],
        check=True,
    )


def fixture(folder):
    data = folder / "input"
    data.mkdir()
    (folder / "plots").mkdir()
    (data / "drawing.vienna").write_text(VIENNA)
    (data / "drawing.kts").write_text(f'''import io.github.fjossinet.rnartist.core.*
rnartist {{
    ss {{
        vienna {{
            file = "{data / 'drawing.vienna'}"
        }}
    }}
    theme {{
        details {{
            value = 1
            step = 1
        }}
    }}
    svg {{
        path = "{folder / 'plots'}"
        width = 640.0
        height = 640.0
    }}
}}
''')


def run(jar, classes, scenario, resource_file=None, allow_original_resize_errors=False):
    with tempfile.TemporaryDirectory(prefix="rnartist-desktop-") as temporary:
        folder = Path(temporary).resolve()
        home = folder / "isolated-user"
        home.mkdir()
        command = [
            "java", "-Xmx1g", "-XX:ActiveProcessorCount=2", f"-Duser.home={home}",
            "-Dprism.order=sw", "--module-path", module_path(), "--add-modules", MODULES,
            "-cp", os.pathsep.join([str(jar), str(classes)]), "DesktopReplay",
        ]
        if scenario == "replay":
            fixture(folder)
            command.append(str(folder))
        if resource_file is not None:
            if platform.system() == "Darwin":
                command = ["/usr/bin/time", "-o", str(resource_file), "-l", *command]
            else:
                command = ["/usr/bin/time", "-o", str(resource_file), "-f", "%M", *command]
        result = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=100)
        if result.returncode or (
            not allow_original_resize_errors
            and ("Exception in thread" in result.stderr or "AssertionError" in result.stderr)
        ):
            raise RuntimeError(result.stdout + result.stderr)
        seconds = re.search(r"^visible_seconds=([0-9.]+)$", result.stderr, re.MULTILINE)
        if seconds is None:
            raise RuntimeError(result.stdout + result.stderr)
        result_summary = result.stdout.strip().splitlines()
        if scenario == "replay":
            script = (folder / "input" / "drawing.kts").read_text().replace(str(folder), "<FIXTURE>")
            svg = (folder / "plots" / "drawing.svg").read_bytes()
            assert ElementTree.fromstring(svg).tag.endswith("}svg")
            assert (folder / "input" / "drawing.vienna").read_text() == VIENNA
            for content in (script.encode(), svg):
                result_summary.append(hashlib.sha256(content).hexdigest())
        return result_summary, float(seconds.group(1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "launch", "startup", "replay"))
    parser.add_argument("--jar", type=lambda value: Path(value).resolve(strict=True), default=JAR)
    parser.add_argument("--classes", type=lambda value: Path(value).resolve(strict=True), default=CLASSES)
    parser.add_argument("--allow-original-resize-errors", action="store_true")
    args = parser.parse_args()
    if args.operation == "build":
        build()
    elif args.operation == "launch":
        subprocess.run(["java", "--module-path", module_path(), "--add-modules", MODULES,
                        "-jar", str(args.jar)], check=True)
    else:
        summary, _ = run(args.jar, args.classes, args.operation, allow_original_resize_errors=args.allow_original_resize_errors)
        print(*summary, sep="\n")


if __name__ == "__main__":
    main()
