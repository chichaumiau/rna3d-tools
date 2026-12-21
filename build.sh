#!/bin/sh
set -eu

cd "$(dirname "$0")"
if [ -n "${JAVA_HOME:-}" ]; then
    javac="$JAVA_HOME/bin/javac"
    jar="$JAVA_HOME/bin/jar"
else
    javac=javac
    jar=jar
fi
mkdir -p build/classes
find src -name '*.java' | sort > build/source.list
"$javac" --release 17 -d build/classes @build/source.list
"$jar" --create --file build/nuclsq.jar --main-class fr.unistra.ibmc.assemble2.io.computations.rnart.Main -C build/classes .
