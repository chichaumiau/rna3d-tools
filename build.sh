#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build=${1:-"$root/build"}
mkdir -p "$build"
classes=$(mktemp -d "$build/classes.XXXXXX")
trap 'rm -rf "$classes"' EXIT HUP INT TERM
javac_bin=javac
jar_bin=jar
if [ -n "${JAVA_HOME:-}" ]; then
  javac_bin="$JAVA_HOME/bin/javac"
  jar_bin="$JAVA_HOME/bin/jar"
fi
source_dir="$root/src/fr/unistra/ibmc/assemble2"
"$javac_bin" --release 17 -encoding UTF-8 -d "$classes" \
  "$source_dir"/utils/*.java "$source_dir"/io/computations/rnart/*.java
"$jar_bin" --create --file "$build/nuclin.jar" \
  --main-class fr.unistra.ibmc.assemble2.io.computations.rnart.NuclinMain -C "$classes" .
mkdir -p "$build/dictionaries/dc" "$build/dictionaries/dc2"
cp "$root"/dictionaries/dc/*.DC "$build/dictionaries/dc/"
cp "$root"/dictionaries/dc2/*.DC "$build/dictionaries/dc2/"
