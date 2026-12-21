#!/usr/bin/env python3
"""Build an independent Assemble2 installation from this checkout."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen


SOURCE = Path(__file__).resolve().parents[1]
MAVEN = "https://repo.maven.apache.org/maven2/"
TARGETS = {("Darwin", "arm64"): "mac-aarch64", ("Linux", "x86_64"): "linux"}
LEGACY_DOCK_LIBS = {"mydoggy-api-1.4.2.jar", "mydoggy-plaf-1.4.2.jar", "mydoggy-res-1.4.2.jar"}


def download_libraries(destination, cache, target):
    for line in (SOURCE / "tools/dependencies.lock").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        platform_id, checksum, maven_path = line.split()
        if platform_id not in ("any", target):
            continue
        name = Path(maven_path).name
        cached = cache / name if cache is not None else None
        output = destination / name
        if cached is not None and cached.exists():
            shutil.copyfile(cached, output)
        else:
            with urlopen(MAVEN + maven_path, timeout=40) as stream, output.open("xb") as file:
                shutil.copyfileobj(stream, file)
        if hashlib.sha256(output.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"SHA-256 mismatch for {name}")


def build(destination, cache, target, javac):
    for directory in ("lib", "classes", "bin"):
        (destination / directory).mkdir()
    libraries = destination / "lib"
    for library in sorted((SOURCE / "lib").glob("*.jar")):
        if library.name not in LEGACY_DOCK_LIBS and not library.name.endswith("-sources.jar"):
            shutil.copyfile(library, libraries / library.name)
    download_libraries(libraries, cache, target)
    sources = sorted((SOURCE / "src").rglob("*.java"))
    subprocess.run(
        [javac, "-J-Xmx768m", "-J-XX:ActiveProcessorCount=2", "-encoding", "UTF-8",
         "-cp", str(libraries / "*"), "-d", str(destination / "classes"),
         *map(str, sources)],
        check=True,
    )
    for path in sorted((SOURCE / "src").rglob("*")):
        if path.is_file() and path.suffix != ".java":
            resource = destination / "classes" / path.relative_to(SOURCE / "src")
            resource.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, resource)
    shutil.copytree(SOURCE / "Assemble2/samples", destination / "samples")
    shutil.copyfile(SOURCE / "Assemble2/LICENSE", destination / "LICENSE")
    peer = destination / "viewer"
    peer.mkdir()
    for filename in ("peer.mjs", "package.json", "package-lock.json"):
        shutil.copyfile(SOURCE / "tools/viewer" / filename, peer / filename)
    launcher = destination / "bin/assemble2"
    shutil.copyfile(SOURCE / "tools/assemble2", launcher)
    launcher.chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("--cache-dir", type=Path, help="read predownloaded Maven jars from this directory")
    args = parser.parse_args()
    target = TARGETS.get((platform.system(), platform.machine()))
    if target is None:
        parser.error("supported platforms are macOS arm64 and Linux x86-64")
    java_home = os.environ.get("JAVA_HOME")
    javac = str(Path(java_home) / "bin/javac") if java_home else "javac"
    version = subprocess.check_output([javac, "-version"], text=True).strip()
    if not version.startswith("javac 17."):
        parser.error("build this release with JDK 17")
    prefix = args.prefix.absolute()
    if prefix.exists() or prefix.is_symlink():
        parser.error(f"choose an unused installation path: {prefix}")
    with TemporaryDirectory(prefix=".assemble2-build-", dir=prefix.parent) as temporary:
        stage = Path(temporary) / "payload"
        stage.mkdir()
        build(stage, args.cache_dir, target, javac)
        if prefix.exists() or prefix.is_symlink():
            raise FileExistsError(prefix)
        stage.rename(prefix)
    print(f"Installed {prefix / 'bin/assemble2'}")


if __name__ == "__main__":
    main()
