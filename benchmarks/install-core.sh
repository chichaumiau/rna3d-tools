#!/bin/sh
set -eu

revision=f75599709f28894f7b7c7a276a4ea0bb3973f46d
expected=b20cd6b7e981f6e80f223460c2df1bb5e9fba4be5a0956ae12f7d4b8b32e302d
maven=${MAVEN_EXECUTABLE:-mvn}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT HUP INT TERM

if [ -n "${RNARTIST_CORE_ARCHIVE:-}" ]; then
    cp "$RNARTIST_CORE_ARCHIVE" "$work/source.tar.gz"
else
    curl -qfsSL --retry 2 --connect-timeout 15 --max-time 360 \
        "https://codeload.github.com/fjossinet/RNArtistCore/tar.gz/$revision" \
        -o "$work/source.tar.gz"
fi
actual=$(python3 - "$work/source.tar.gz" <<'PY'
import hashlib, sys
from pathlib import Path
print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())
PY
)
if [ "$actual" != "$expected" ]; then
    printf '%s\n' "Checksum mismatch for historical RNArtistCore archive" >&2
    exit 1
fi
mkdir "$work/core"
tar -xzf "$work/source.tar.gz" -C "$work/core" --strip-components 1
cd "$work/core"
if [ -n "${MAVEN_LOCAL_REPO:-}" ]; then
    set -- "-Dmaven.repo.local=$MAVEN_LOCAL_REPO"
else
    set --
fi
"$maven" -B -ntp -T 1 "$@" package
"$maven" -B -ntp "$@" install:install-file \
    -Dfile=target/rnartistcore-0.4.2-SNAPSHOT.jar -DpomFile=pom.xml
