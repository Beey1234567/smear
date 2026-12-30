#!/bin/zsh
# Makes the test files of the tools with the ffmpeg of the Mac. Usage: mac-samples.sh OUT_DIR
#
# The scripts of the tools stay as they are. What this ffmpeg cannot do is changed in a copy: HEVC comes from
# Apple's encoder, and files with VP9 and AV1, with Opus and MP3 from ffmpeg's libraries, and from mkvmerge are
# left out. "nproc" and the bash of macOS (3.2, where an empty array counts as unset) need a change too.
set -e
cd "${0:A:h}/.."
out=$1
tmp=$(mktemp -d "$out.XXXX")
trap 'rm -r $tmp' EXIT
mkdir -p $out/gen $out/parts $out/mkv $out/ts
X265='X265=(-c:v hevc_videotoolbox -b:v 1M -g 50 -bf 2 -pix_fmt yuv420p)'
NO='libmp3lame|libopus|libsvtav1|libvpx|VP9\[|OPUS\[|x265-params'

sed -E -e "s/^X265=.*/$X265/" libs/mp4/tools/make_samples.sh | grep -vE "$NO" | sed "s|\$here/|$PWD/libs/mp4/tools/|" > $tmp/mp4.sh
bash $tmp/mp4.sh $out/gen

sed -E -e 's/nproc/sysctl -n hw.perflevel0.logicalcpu/' -e 's/-c:v libx265 .*pools=1"\)/-c:v hevc_videotoolbox -b:v 1M -g 25 -bf 2 -pix_fmt yuv420p -tag:v hvc1)/' \
    libs/mp4/tools/make_parts.sh | grep -v libmp3lame > $tmp/parts.sh
bash $tmp/parts.sh $out/parts

# Up to the files of mkvmerge, then those of remake.py whose source is there.
sed -E -e "s/^X265=.*/$X265/" -e 's/ -x265-params "\$H"//' libs/mkv/tools/make_samples.sh | sed '/^# The same material through mkvmerge/,/^# Forms that neither/d' \
    | grep -vE "$NO|ff_vp9_opus|ff_opus|ff_mp3|sound\.opus" | sed "s|\$(dirname \"\$0\")|$PWD/libs/mkv/tools|" > $tmp/mkv.sh
bash $tmp/mkv.sh $out/mkv

sed -E 's/"\$\{(more|maps)\[@\]\}"/${\1[@]+"${\1[@]}"}/g' libs/hls/tools/make_samples.sh > $tmp/ts.sh
bash $tmp/ts.sh $out/gen $out/ts
for d in gen parts/h264 parts/hevc mkv ts; do echo "$d: $(ls $out/$d | wc -l) files"; done
