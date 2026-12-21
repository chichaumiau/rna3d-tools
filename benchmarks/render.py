"""Exercise RNArtistCore end to end on offline drawing fixtures."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
TRNA = ROOT / "samples" / "1ehz.pdb"
RNASE = ROOT / "samples" / "D.radiodurans_RNaseP_from_CRW_database.ct"
TOY_VIENNA = ">toy-drawing\nACGUACGUACGU\n(((......)))\n"


def build():
    maven = os.environ.get("MAVEN_EXECUTABLE", "mvn")
    opts = ["-B", "-ntp", "-T", "1"]
    if repository := os.environ.get("MAVEN_LOCAL_REPO"):
        opts += [f"-Dmaven.repo.local={repository}"]
    subprocess.run([maven, *opts, "package"], cwd=ROOT, check=True)


def invoke(jar, folder, *args):
    return subprocess.run(
        ["java", "-Xmx1g", "-XX:ActiveProcessorCount=2", "-Djava.awt.headless=true", "-jar",
         str(jar), *map(str, args)],
        cwd=folder, check=True, timeout=90, capture_output=True, text=True,
    )


def drawing_inputs(folder, mode):
    data = folder / "drawing inputs"
    data.mkdir()
    if mode == "single":
        file = data / "toy.vienna"
        file.write_text(TOY_VIENNA)
        return ["--with-svg", "--no-png", "-f", file], {"toy.svg"}
    if mode == "uniform":
        for index in range(6):
            (data / f"toy-{index}.vienna").write_text(TOY_VIENNA)
        return ["--with-svg", "--no-png", "-d", folder], {f"toy-{i}.svg" for i in range(6)}
    if mode == "mixed":
        shutil.copyfile(TRNA, data / "1ehz.pdb")
        shutil.copyfile(RNASE, data / "RNase P.ct")
        (data / "toy.vienna").write_text(TOY_VIENNA)
        return ["--with-svg", "--no-png", "-d", folder], {"1ehz_A.svg", "RNase P.svg", "toy.svg"}
    raise ValueError(mode)


def measure(jar, mode):
    with tempfile.TemporaryDirectory(prefix="rnartist-drawing-") as temp:
        folder = Path(temp)
        args, expected_svg = drawing_inputs(folder, mode)
        previous = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        result = invoke(jar, folder, *args)
        return snapshot(folder, previous, result, expected_svg)


def snapshot(folder, previous, result, expected_svg):
    for path, original in previous.items():
        assert path.read_bytes() == original, f"Input changed {path.name}"
    assert not result.stderr, result.stderr
    assert "drawings with issues" not in result.stdout, result.stdout
    svg_paths = list(folder.rglob("*.svg"))
    assert {p.name for p in svg_paths} == expected_svg, ([p.name for p in svg_paths], result.stdout)
    for path in svg_paths:
        root = ElementTree.parse(path).getroot()
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert len(root) > 10 and "NaN" not in path.read_text(), path.name
    trace = result.stdout.replace(str(folder), "<DRAWING_ROOT>")
    outputs = {}
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p not in previous):
        body = path.read_bytes()
        body = body.replace(os.fsencode(str(folder)), b"<DRAWING_ROOT>")
        outputs[str(path.relative_to(folder))] = hashlib.sha256(body).hexdigest()
    return {"trace": trace, "outputs": outputs}


def check(jar):
    for mode in ("single", "uniform", "mixed"):
        assert measure(jar, mode) == measure(jar, mode), f"Drawing drift in {mode}"
    print("Single, homogeneous and heterogeneous SVG reports are stable.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "check", "single", "uniform", "mixed"])
    parser.add_argument("--jar", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build()
        return
    else:
        jar = args.jar or next((ROOT / "target").glob("*-jar-with-dependencies.jar"))
        jar = jar.absolute()
        if args.command == "check":
            check(jar)
        else:
            print(json.dumps(measure(jar, args.command), sort_keys=True))


if __name__ == "__main__":
    main()
