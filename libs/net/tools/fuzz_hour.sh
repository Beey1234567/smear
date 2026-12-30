#!/bin/bash
# Hostile input for one hour (or SECONDS_TO_RUN): two fuzz programs in memory, one more that was built with
# AddressSanitizer, and one worker that starts the real bbnet against hostile servers.
# Usage: fuzz_hour.sh BBNET FUZZ FUZZ_WITH_ASAN SEEDS_DIR OUT_DIR
set -u
tool=$1 seeds=$4 out=$5
seconds=${SECONDS_TO_RUN:-3600}
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
date -u +"start %FT%TZ" > "$out/times.txt"
sha256sum "$1" "$2" "$3" | sed 's/ .*\// /' >> "$out/times.txt"
i=0
for fuzz in "$2" "$2" "$3"; do
  i=$((i + 1))
  (
    /usr/bin/time -f "seconds %e, most memory %M KB" -o "$out/memory$i.txt" \
      timeout "$seconds" "$fuzz" "$seeds" "$((i * 1000000000000))" 900000000000 2> "$out/errors$i.txt" |
      awk '{ last = $0 } END { print last }' > "$out/progress$i.txt"
    echo "exit ${PIPESTATUS[0]} (124: stopped after $seconds s)" >> "$out/progress$i.txt"
  ) &
done
python3 -I "$here/hostile_processes.py" "$tool" "$seeds" 7000000 "$seconds" "$out/processes.json" > "$out/processes.txt" 2>&1 &
wait
date -u +"end %FT%TZ" >> "$out/times.txt"
