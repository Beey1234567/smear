#!/bin/sh
# Install for one user. Existing ffmpeg and ffprobe commands are left in place.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
prefix=${PREFIX:-$HOME/.local}
bin=$prefix/bin
doc=$prefix/share/doc/smear
docs="HELP.txt LICENSE THIRD_PARTY_NOTICES.md BLOOD-LICENSE BLOOD-THIRD-PARTY-NOTICES.md BLOOD-UNICODE-LICENSE.txt"
is_ours() { [ -L "$bin/$1" ] && [ "$(readlink "$bin/$1")" = smear ]; }
usage() { echo "usage: install.sh [--link-ffmpeg | --link-ffprobe | --remove]" >&2; exit 2; }
[ "$#" -le 1 ] || usage
case ${1:-} in
--remove)
    [ -f "$doc/HELP.txt" ] || { echo "no smear installation in $prefix" >&2; exit 1; }
    for f in ffmpeg ffprobe smear-probe; do
        if is_ours "$f"; then rm "$bin/$f"; fi
    done
    for f in smear smear-tls; do
        if [ -f "$here/$f" ] && cmp -s "$here/$f" "$bin/$f"; then rm "$bin/$f"; fi
    done
    for f in $docs; do
        if cmp -s "$here/$f" "$doc/$f"; then rm "$doc/$f"; fi
    done
    rmdir "$doc" 2>/dev/null || true
    echo "removed matching files from $prefix"
    exit 0 ;;
''|--link-ffmpeg|--link-ffprobe) ;;
*) usage ;;
esac

host="$(uname -s) $(uname -m)"
[ "$(cat "$here/PLATFORM")" = "$host" ] || { echo "wrong release for $host" >&2; exit 1; }
case "$host" in
    "Linux x86_64")
        grep -qw avx2 /proc/cpuinfo || { echo "this program needs AVX2" >&2; exit 1; }
        (cd "$here" && sha256sum -c SHA256SUMS >/dev/null) ;;
    "Darwin arm64")
        (cd "$here" && shasum -a 256 -c SHA256SUMS >/dev/null) ;;
    *) echo "unsupported release platform: $host" >&2; exit 1 ;;
esac
"$here/smear" --skill >/dev/null
links=smear-probe
if [ -n "${1:-}" ]; then links="$links ${1#--link-}"; fi
for f in $links; do
    if ! is_ours "$f" && { [ -e "$bin/$f" ] || [ -L "$bin/$f" ]; }; then
        echo "$bin/$f already exists. Nothing installed." >&2
        exit 1
    fi
done
for f in smear smear-tls; do
    [ -f "$here/$f" ] || continue
    if [ -L "$bin/$f" ] || { [ -e "$bin/$f" ] && [ ! -f "$doc/HELP.txt" ]; }; then
        echo "$bin/$f already exists. Nothing installed." >&2
        exit 1
    fi
done
mkdir -p "$bin" "$doc"
tmp=$(mktemp -d "$bin/.smear.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
for f in smear-tls smear; do
    [ -f "$here/$f" ] || continue
    install -m 755 "$here/$f" "$tmp/$f"
    mv -f "$tmp/$f" "$bin/$f"
done
for f in $docs; do install -m 644 "$here/$f" "$doc/$f"; done
for f in $links; do
    if ! is_ours "$f"; then ln -s smear "$bin/$f"; fi
done
echo "Installed $bin/smear and $bin/smear-probe"
case ":$PATH:" in *":$bin:"*) ;; *) echo "Add $bin to your PATH." ;; esac
"$bin/smear" -version >/dev/null 2>&1 || echo "Install FFmpeg for commands that need fallback."
