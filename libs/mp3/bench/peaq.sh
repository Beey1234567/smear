#!/bin/bash
# Objective difference grade of PEAQ (0 best, -4 worst): peaq.sh PEAQ CLIPS_DIR OUT.txt NAME=COMMAND ...
# PEAQ is the program of https://github.com/HSU-ANT/gstpeaq, with its plugin in .libs beside it. A COMMAND has {i} and {o}.
export PEAQ=$1; export GST_PLUGIN_PATH=$(dirname "$1")/.libs; dir=$2 out=$3; shift 3
one() {
  t=$(mktemp -d /dev/shm/peaqXXXX); o=$t/o.mp3; c=${3//\{i\}/$1}; eval "${c//\{o\}/$o}" > /dev/null 2>&1; mpg123 -q -w $t/o.wav $o
  echo "$(basename "$1" .wav) $2 $("$PEAQ" "$1" $t/o.wav 2>/dev/null | grep -i 'objective difference' | grep -o '[-0-9.]*$')"; rm -rf $t
}
export -f one
for c in "$dir"/*.wav; do for a in "$@"; do printf '%s\0%s\0%s\0' "$c" "${a%%=*}" "${a#*=}"; done; done | xargs -0 -n3 -P"${JOBS:-4}" bash -c 'one "$@"' _ | sort > "$out"
