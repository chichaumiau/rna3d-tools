#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
java_bin=java
if [ -n "${JAVA_HOME:-}" ]; then
  java_bin="$JAVA_HOME/bin/java"
fi
deck=${NUCLIN_BENCH_DECK:-tests/fixtures/1ehz-a1-9}
exec "$java_bin" -XX:ActiveProcessorCount=2 -Xms64m -Xmx256m \
  -cp build/nuclin.jar:build/benchmark \
  fr.unistra.ibmc.assemble2.io.computations.rnart.Batch build/dictionaries "$deck" "${NUCLIN_BENCH_REPEAT:-10}"
