#!/bin/sh
# Looks whether the resizer was compiled to the vector instructions that make it fast: sh instructions.sh, in the folder of the repository, with blood in
# the path. The compiler has to recognise them in loops, and a small change somewhere else in the program can hide them.
set -e
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
blood build --release --symbols convert.main -o "$t/bbconvert" > "$t/log" || { cat "$t/log"; exit 1; }
objdump -d --no-show-raw-insn "$t/bbconvert" > "$t/code"
count() { awk -v f="$1" -v i="$2" '/^[0-9a-f]+ </{p = index($0, f)} p && index($0, i){n++} END{print n + 0}' "$t/code"; }
across=$(count weigh_across_small vpmaddubsw)
down=$(count 'convert.weigh_rows' vpmulhw)
echo "across: $across vpmaddubsw (80 expected), down: $down vpmulhw (360 expected)"
[ "$across" -ge 80 ] && [ "$down" -ge 360 ]
