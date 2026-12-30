#!/bin/sh
# Installs the archive on clean systems, runs sixteen jobs, and takes it away again: install_test.sh ARCHIVE MEDIA. Needs docker. What each system says goes to LOGS, or /tmp. MEDIA is the folder of `media.py films` with the files of `media.py small` in it.
set -eu
archive=$(realpath "$1"); media=$(realpath "$2"); here=$(cd "$(dirname "$0")" && pwd)
one() {
    docker run --rm -v "$archive:/a.tar.gz:ro" -v "$media:/media:ro" -v "$here/install_inside.sh:/inside.sh:ro" "$1" sh /inside.sh > "${LOGS:-/tmp}/install-$(echo "$1" | tr ':/' '--').txt" 2>&1 && echo "ok   $1" || echo "BAD  $1"
}
for system in ubuntu:22.04 ubuntu:24.04 debian:12; do one "$system" & done
wait
