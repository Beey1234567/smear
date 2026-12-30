#!/bin/sh
# Builds the program and packs it with its help, the install script and checksums: dropin/pack/pack.sh FOLDER. Nothing is published.
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
out=$(mkdir -p "$1" && cd "$1" && pwd)
name=smear-linux-x86_64
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/$name"
# Without this the linker packs relocations in a form that C libraries before 2.36 do not read, and the program does not start on Ubuntu 22.04.
export BLOOD_NO_RELR=1
(cd "$root" && blood build dropin -o "$work/$name/smear" --release)
# The program for https addresses needs libssl-dev to be built and OpenSSL 3 to start. Nothing else needs it.
(cd "$root" && blood build dropin.tls.main -o "$work/$name/smear-tls" --release)
for f in smear smear-tls; do
    if readelf -d "$work/$name/$f" | grep -q RELR || readelf -V "$work/$name/$f" | grep -oE 'GLIBC_2\.[0-9]+' | grep -vE 'GLIBC_2\.([0-9]|[12][0-9]|3[0-4])$'; then
        echo "$f needs a newer C library than 2.34" >&2
        exit 1
    fi
done
cp "$root/dropin/pack/HELP.txt" "$root/dropin/pack/install.sh" "$root/LICENSE" "$root/THIRD_PARTY_NOTICES.md" "$work/$name/"
chmod 755 "$work/$name/smear" "$work/$name/smear-tls" "$work/$name/install.sh"
(cd "$work/$name" && sha256sum smear smear-tls HELP.txt install.sh LICENSE THIRD_PARTY_NOTICES.md > SHA256SUMS)
# The same input gives the same archive.
tar -C "$work" --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cf - "$name" | gzip -n -9 > "$out/$name.tar.gz"
(cd "$out" && sha256sum "$name.tar.gz")
