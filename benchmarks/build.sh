#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
javac_bin=javac
if [ -n "${JAVA_HOME:-}" ]; then
  javac_bin="$JAVA_HOME/bin/javac"
fi
sh build.sh build
mkdir -p build/benchmark
"$javac_bin" --release 17 -cp build/nuclin.jar -d build/benchmark benchmarks/Batch.java
