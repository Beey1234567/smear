#!/bin/sh
# Build the CLI archive for this host. Usage: dropin/pack/pack.sh OUTPUT_DIRECTORY
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
out=$(mkdir -p "$1" && cd "$1" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
platform="$(uname -s) $(uname -m)"
case "$platform" in
    "Linux x86_64")
        name=smear-linux-x86_64
        # Ubuntu 22.04 cannot load packed relocations.
        export BLOOD_NO_RELR=1
        checksum() { sha256sum "$@"; } ;;
    "Darwin arm64")
        name=smear-macos-arm64
        checksum() { shasum -a 256 "$@"; } ;;
    *) echo "unsupported release platform: $platform" >&2; exit 1 ;;
esac
dest=$work/$name
mkdir "$dest"
echo "$platform" > "$dest/PLATFORM"
(cd "$root" && blood build dropin -o "$dest/smear" --release)
"$dest/smear" --skill | cmp - "$root/.agents/skills/smear/SKILL.md"
if [ "$platform" = "Linux x86_64" ]; then
    # Only the HTTPS helper needs OpenSSL 3.
    (cd "$root" && blood build dropin.tls.main -o "$dest/smear-tls" --release)
    for f in smear smear-tls; do
        readelf -d "$dest/$f" > "$work/dynamic"
        readelf -V "$dest/$f" > "$work/versions"
        if grep -q RELR "$work/dynamic" || grep -oE 'GLIBC_2\.[0-9]+' "$work/versions" | grep -vE 'GLIBC_2\.([0-9]|[12][0-9]|3[0-4])$'; then
            echo "$f needs a newer C library than 2.34" >&2
            exit 1
        fi
    done
else
    codesign --verify "$dest/smear"
fi
cp "$root/dropin/pack/HELP.txt" "$root/dropin/pack/install.sh" "$root/LICENSE" "$root/THIRD_PARTY_NOTICES.md" "$dest/"
# Use the notices from the same official distribution as the compiler.
blood_dir=${BLOOD_DIST:-$(dirname "$(command -v blood)")}
for f in LICENSE THIRD-PARTY-NOTICES.md UNICODE-LICENSE.txt; do
    cp "$blood_dir/$f" "$dest/BLOOD-$f"
done
chmod 755 "$dest"/smear* "$dest/install.sh"
(cd "$dest" && checksum * > SHA256SUMS)
if [ "$platform" = "Linux x86_64" ]; then
    tar -C "$work" --sort=name --owner=0 --group=0 --numeric-owner --mtime=@0 -cf "$work/pack.tar" "$name"
else
    COPYFILE_DISABLE=1 tar -C "$work" --no-xattrs --uid 0 --gid 0 -cf "$work/pack.tar" "$name"
fi
gzip -n -9 < "$work/pack.tar" > "$out/$name.tar.gz"
(cd "$out" && checksum "$name.tar.gz" > "$name.tar.gz.sha256" && cat "$name.tar.gz.sha256")
