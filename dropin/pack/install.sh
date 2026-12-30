#!/bin/sh
# Installs smear for one user, below ~/.local or the folder in PREFIX. Nothing outside of it is touched, and an ffmpeg that is there already is never replaced.
#
#   ./install.sh                 installs smear
#   ./install.sh --link-ffmpeg   also gives it the name ffmpeg in the same folder, if there is nothing of that name
#   ./install.sh --link-ffprobe  the same with the name ffprobe
#   ./install.sh --remove        takes all of it away again
set -eu
here=$(cd "$(dirname "$0")" && pwd)
prefix=${PREFIX:-$HOME/.local}
bin=$prefix/bin
doc=$prefix/share/doc/smear

is_ours() { [ -L "$bin/$1" ] && [ "$(readlink "$bin/$1")" = smear ]; }

case ${1:-} in
--remove)
    for f in ffmpeg ffprobe; do
        if is_ours $f; then rm "$bin/$f"; echo "removed the link $bin/$f"; fi
    done
    rm -f "$bin/smear" "$bin/smear-tls" "$doc/HELP.txt" "$doc/LICENSE" "$doc/THIRD_PARTY_NOTICES.md"
    rmdir "$doc" 2>/dev/null || true
    echo "removed smear from $prefix"
    exit 0 ;;
''|--link-ffmpeg|--link-ffprobe) ;;
*) echo "usage: install.sh [--link-ffmpeg | --link-ffprobe | --remove]" >&2; exit 2 ;;
esac

[ "$(uname -s) $(uname -m)" = "Linux x86_64" ] || { echo "this program is for Linux on x86-64" >&2; exit 1; }
grep -q avx2 /proc/cpuinfo || { echo "this program needs a processor with AVX2" >&2; exit 1; }
(cd "$here" && sha256sum -c SHA256SUMS >/dev/null) || { echo "a file of this archive is damaged" >&2; exit 1; }

mkdir -p "$bin" "$doc"
# Under another name first, so that a copy that is running keeps its file.
for f in smear-tls smear; do
    cp "$here/$f" "$bin/.$f.new"
    chmod 755 "$bin/.$f.new"
    mv "$bin/.$f.new" "$bin/$f"
done
cp "$here/HELP.txt" "$here/LICENSE" "$here/THIRD_PARTY_NOTICES.md" "$doc/"
echo "installed $bin/smear; $doc/HELP.txt tells about it"

if [ -n "${1:-}" ]; then
    f=${1#--link-}
    if is_ours "$f"; then
        echo "$bin/$f is this program already"
    elif [ -e "$bin/$f" ] || [ -L "$bin/$f" ]; then
        echo "$bin/$f is there already and stays as it is" >&2
        exit 1
    else
        ln -s smear "$bin/$f"
        echo "$bin/$f is now this program; it uses the next $f in the path"
    fi
fi
case ":$PATH:" in *":$bin:"*) ;; *) echo "$bin is not in the path of this shell" ;; esac
"$bin/smear" -version >/dev/null 2>&1 || echo "there is no other ffmpeg in the path: only the jobs that smear does itself will work"
