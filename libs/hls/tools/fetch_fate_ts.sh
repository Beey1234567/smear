#!/usr/bin/env bash
# Downloads the public FATE samples that are transport streams. Usage: fetch_fate_ts.sh OUT_DIR
# The samples belong to their owners and are not kept in this repository.
set -euo pipefail
out=$1
mkdir -p "$out"
site=https://fate-suite.ffmpeg.org
for dir in $(curl -s "$site/" | grep -oE 'href="[^"?/][^"]*/"' | sed 's/^href="//; s/"$//'); do
    for name in $(curl -s "$site/$dir" | grep -oE 'href="[^"?/][^"]*\.(ts|m2ts|mts|m2t|trp|TS|MTS)"' | sed 's/^href="//; s/"$//'); do
        file=$out/$(echo "$dir$name" | tr / -)
        [ -s "$file" ] || curl -sf --max-filesize 80000000 -o "$file" "$site/$dir$name" || echo "not fetched: $dir$name"
    done
done
ls "$out" | wc -l
