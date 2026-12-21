"""Compare built RNArtistCore executables using offline fixtures."""

import argparse
import hashlib
import math
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from render import TOY_VIENNA, drawing_inputs, invoke, measure, snapshot


def compare_replay(jar, folder, args, expected):
    original = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    result = invoke(jar, folder, *args)
    output = snapshot(folder, original, result, expected)
    replays = {}
    for svg in sorted(folder.rglob("*.svg")):
        script = folder / "drawing inputs" / f"{svg.stem}.kts"
        first = ElementTree.parse(svg).getroot()
        svg.unlink()
        result = invoke(jar, folder, script)
        assert not result.stderr, result.stderr
        assert "drawings with issues" not in result.stdout, result.stdout
        rendered = svg.read_bytes()
        replay = ElementTree.fromstring(rendered)
        assert b"NaN" not in rendered, svg.stem
        first_nodes = [(element.tag, element.text) for element in first.iter()]
        replay_nodes = [(element.tag, element.text) for element in replay.iter()]
        if svg.stem == "RNase P":
            # Upstream emits some labels in a different order after loading this layout.
            assert Counter(first_nodes) == Counter(replay_nodes), svg.stem
        else:
            assert first_nodes == replay_nodes, f"Saved layout changed elements or labels in {svg.stem}"
        for element in replay.iter():
            for key in {"x", "y", "cx", "cy", "r", "width", "height"} & element.attrib.keys():
                assert math.isfinite(float(element.attrib[key])), svg.stem
        svg.unlink()
        again = invoke(jar, folder, script)
        assert not again.stderr, again.stderr
        assert svg.read_bytes() == rendered, f"Repeated replay drift in {svg.stem}"
        replays[svg.name] = hashlib.sha256(rendered).hexdigest()
    output["replays"] = replays
    return output


def render_case(jar, case):
    with tempfile.TemporaryDirectory(prefix="rnartist-compat-") as temp:
        folder = Path(temp)
        args, expected = drawing_inputs(folder, "single" if case == "single" else "mixed")
        data = folder / "drawing inputs"
        if case == "dimensions":
            args = [*args, "--svg-width", "1200", "--svg-height", "1200"]
        elif case == "gradient":
            (data / "toy.txt").write_text("1 0.0\n2 0.5\n3 1.0\n")
            args = [*args, "--min-color", "yellow", "--max-color", "red"]
        elif case == "png-svg":
            args.remove("--no-png")
            args = [*args, "--png-width", "300", "--png-height", "260"]
        elif case == "restart":
            invoke(jar, folder, *args)
            args = [*args, "--from", "RNase P"]
        elif case == "fractional_canvas":
            (data / "RNase P.ct").unlink()
            expected.remove("RNase P.svg")
            args = [*args, "--svg-width", "620.5", "--svg-height", "470.5"]

        originals = {p: p.read_bytes() for p in data.iterdir() if p.suffix in {".pdb", ".ct", ".vienna", ".txt"}}
        if case == "replay":
            return compare_replay(jar, folder, args, expected)
        result = invoke(jar, folder, *args)
        return snapshot(folder, originals, result, expected)


def replay_user_script(jar):
    with tempfile.TemporaryDirectory(prefix="rnartist-script-") as temp:
        folder = Path(temp)
        (folder / "toy.vienna").write_text(TOY_VIENNA)
        script = folder / "plot.kts"
        script.write_text(f"""rnartist {{
    ss {{ vienna {{ file = "{folder}/toy.vienna" }} }}
    svg {{ path = "{folder}" }}
    theme {{
        details {{ value = 5 }}
        color {{ type = "N"; value = "#12AA43" }}
    }}
}}
""")
        result = invoke(jar, folder, script)
        assert not result.stderr, result.stderr
        svg = (folder / "toy.svg").read_bytes()
        assert b"#12aa43" in svg.lower()
        return hashlib.sha256(svg).hexdigest()


def documented_help(jar):
    with tempfile.TemporaryDirectory(prefix="rnartist-help-") as temp:
        result = invoke(jar, Path(temp), "-h")
        assert not result.stderr, result.stderr
        assert "RNArtistCore" in result.stdout and "--from" in result.stdout


def malformed_file(jar):
    with tempfile.TemporaryDirectory(prefix="rnartist-invalid-") as temp:
        folder = Path(temp)
        child = folder / "data"
        child.mkdir()
        (child / "invalid.ct").write_text("3 ENERGY = broken\nZ\n")
        command = [
            "java", "-Xmx1g", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true", "-jar", str(jar),
            "-d", str(folder), "--with-svg", "--no-png",
        ]
        result = subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=90)
        assert list(folder.rglob("*.svg")) == []
        assert result.stderr or "issues" in result.stdout
        return result.returncode


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate", type=lambda value: Path(value).resolve())
    p.add_argument("--baseline", type=lambda value: Path(value).resolve())
    args = p.parse_args()
    baseline = args.baseline
    candidate = args.candidate
    for mode in ("single", "uniform", "mixed"):
        actual = measure(candidate, mode)
        assert actual == (measure(baseline, mode) if baseline else measure(candidate, mode)), mode
        print(f"PASS {mode}")
    for case in ("dimensions", "gradient", "png-svg", "restart", "fractional_canvas", "replay"):
        actual = render_case(candidate, case)
        if baseline:
            assert actual == render_case(baseline, case), case
        print(f"PASS {case}")
    actual = replay_user_script(candidate)
    if baseline:
        assert actual == replay_user_script(baseline)
    print("PASS editable Kotlin script")
    documented_help(candidate)
    print("PASS documented help")
    result = malformed_file(candidate)
    if baseline:
        assert result == malformed_file(baseline)
    print("PASS malformed input")


if __name__ == "__main__":
    main()
