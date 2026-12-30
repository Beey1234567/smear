#!/usr/bin/env bash
# From the workspace root, pass the output binary and representative training clips.
set -euo pipefail
if (( $# < 2 )); then
    echo "Usage: $0 OUTPUT CLIP [CLIP ...]" >&2
    exit 2
fi
out="$1"
shift
for clip in "$@"; do
    if [[ ! -r "$clip" || "$clip" -ef "$out" ]]; then
        echo "Expected a readable training clip distinct from the output: $clip" >&2
        exit 2
    fi
done

if [[ -n "${LLVM_PROFDATA:-}" ]]; then
    merge="$LLVM_PROFDATA"
elif [[ "$(uname -s)" == Darwin ]]; then
    merge="$(xcrun --find llvm-profdata)"
else
    merge=llvm-profdata
fi
if ! command -v "$merge" >/dev/null; then
    echo "Set LLVM_PROFDATA to the llvm-profdata that matches your compiler." >&2
    exit 2
fi
work="$(mktemp -d "${TMPDIR:-/tmp}/bbh264.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
flags=(--release --lto full)
blood build "${flags[@]}" --pgo="generate=$work" h264.cli.main -o "$work/train"
for clip in "$@"; do
    LLVM_PROFILE_FILE="$work/clip-%p.profraw" "$work/train" decode "$clip" --threads 1 -o /dev/null
done
"$merge" merge -o "$work/mix.profdata" "$work"/*.profraw
blood build "${flags[@]}" --pgo="use=$work/mix.profdata" h264.cli.main -o "$out"
