#!/usr/bin/env python3
"""Makes the small films for check.py with ffmpeg and x264, from its own test pictures.

    python3 -I make_files.py DIR

They have what makes times and key frames difficult: edit lists, open groups, fragments, a single key frame, pauses, odd time scales,
rotation. Edit lists that ffmpeg does not write are put in by changing the boxes here.
"""
import concurrent.futures
import os
import struct
import subprocess
import sys

SRC = "testsrc2=s=%s:r=%s:d=%s"


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y"] + [str(x) for x in a], check=True)


def x264(out, size="320x180", rate="25", seconds=8, params="", vf="", more=(), src=None):
    ff("-f", "lavfi", "-i", src or SRC % (size, rate, seconds), *(["-vf", vf] if vf else []), "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-x264-params", params or "keyint=50", *more, out)


def boxes(d, at, end):
    while at + 8 <= end:
        n, kind = struct.unpack(">I4s", d[at:at + 8])
        yield kind, at, n
        at += n


def with_edits(src, out, edits):
    """Copies a film whose moov box is at its end and gives its track the edit list EDITS: (length in seconds, start in seconds or -1)."""
    d = open(src, "rb").read()
    _, moov, size = [b for b in boxes(d, 0, len(d)) if b[0] == b"moov"][0]
    assert moov + size == len(d), "the moov box has to be the last one"
    mvhd = [b for b in boxes(d, moov + 8, moov + size) if b[0] == b"mvhd"][0][1]
    movie = struct.unpack(">I", d[mvhd + 20:mvhd + 24])[0]
    _, trak, tsize = [b for b in boxes(d, moov + 8, moov + size) if b[0] == b"trak"][0]
    inner = list(boxes(d, trak + 8, trak + tsize))
    mdia = [b for b in inner if b[0] == b"mdia"][0]
    mdhd = [b for b in boxes(d, mdia[1] + 8, mdia[1] + mdia[2]) if b[0] == b"mdhd"][0][1]
    media = struct.unpack(">I", d[mdhd + 20:mdhd + 24])[0]
    # Pictures begin at the composition offset of the first one, where the old list pointed.
    old = [b for b in inner if b[0] == b"edts"]
    first = struct.unpack(">i", d[old[0][1] + 28:old[0][1] + 32])[0] if old else 0
    elst = struct.pack(">II", 0, len(edits)) + b"".join(struct.pack(">IiI", round(n * movie), -1 if s < 0 else round(s * media) + first, 65536) for n, s in edits)
    elst = struct.pack(">I4s", 8 + len(elst), b"elst") + elst
    edts = struct.pack(">I4s", 8 + len(elst), b"edts") + elst
    body = b"".join(edts + d[a:a + n] if k == b"mdia" else d[a:a + n] for k, a, n in inner if k != b"edts")
    new = struct.pack(">I4s", 8 + len(body), b"trak") + body
    whole = d[moov + 8:trak] + new + d[trak + tsize:moov + size]
    open(out, "wb").write(d[:moov] + struct.pack(">I4s", 8 + len(whole), b"moov") + whole)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    os.chdir(sys.argv[1])
    copy = lambda src, out, *before, more=(): ff(*before, "-i", src, "-map", "0", "-c", "copy", *more, out)
    first = [
        lambda: x264("plain.mp4"),
        lambda: x264("base.mp4", params="keyint=50:bframes=3:b-pyramid=normal"),
        lambda: x264("baseline.mp4", more=["-profile:v", "baseline"]),
        lambda: x264("cavlc_slices.mp4", params="keyint=40:cabac=0:slices=4"),
        lambda: x264("slices.mp4", params="keyint=40:slices=6"),
        lambda: x264("one_key.mp4", params="keyint=100000:scenecut=0"),
        lambda: x264("open.mp4", params="keyint=30:open-gop=1:bframes=5:b-adapt=0:scenecut=0"),
        lambda: x264("open_pyramid.mp4", params="keyint=24:open-gop=1:bframes=8:b-pyramid=normal:b-adapt=0:ref=4"),
        lambda: x264("open_bluray.mp4", params="keyint=25:open-gop=1:bluray-compat=1:bframes=3:slices=4"),
        lambda: x264("all_keys.mp4", params="keyint=1", seconds=3),
        lambda: x264("ntsc.mp4", rate="30000/1001"),
        lambda: x264("film_rate.mov", rate="24000/1001"),
        lambda: x264("fast.mp4", rate="120", seconds=4),
        lambda: x264("slow_rate.mp4", rate="1/2", seconds=60, params="keyint=5"),
        lambda: x264("one_picture.mp4", seconds=0.04),
        lambda: x264("two_pictures.mp4", seconds=0.08),
        lambda: x264("timescale.mp4", more=["-video_track_timescale", "1000000"]),
        lambda: x264("timescale_small.mp4", more=["-video_track_timescale", "25"]),
        lambda: x264("odd.mp4", size="318x178"),
        lambda: x264("small.mp4", size="66x50"),
        lambda: x264("tiny.mp4", size="16x16"),
        lambda: x264("high.mp4", size="180x320"),
        lambda: x264("grey.mp4", more=["-pix_fmt", "gray"]),
        lambda: x264("bt709.mp4", vf="scale=out_color_matrix=bt709", more=["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]),
        lambda: x264("full_range.mp4", vf="scale=out_range=pc", more=["-color_range", "pc"]),
        lambda: x264("wide_samples.mp4", vf="setsar=4/3"),
        lambda: x264("variable.mp4", vf="select='not(mod(n\\,3))+not(mod(n\\,7))'", more=["-fps_mode", "vfr"]),
        lambda: x264("gap.mp4", vf="setpts='if(gt(N\\,90)\\,PTS+3/TB\\,PTS)'", more=["-fps_mode", "vfr"]),
        lambda: x264("black.mp4", vf="drawbox=t=fill:c=black:enable='lt(t\\,2.5)+between(t\\,4\\,5.9)'", params="keyint=25"),
        lambda: x264("one_colour.mp4", src="color=c=orange:s=320x180:r=25:d=3", params="keyint=25"),
        lambda: x264("fragments.mp4", more=["-movflags", "frag_keyframe+empty_moov+default_base_moof"]),
        lambda: x264("fragments_each.mp4", seconds=4, more=["-movflags", "frag_every_frame+empty_moov"]),
        lambda: x264("fragments_mixed.mp4", more=["-movflags", "frag_keyframe"]),
        lambda: x264("fragments_cts.mp4", more=["-movflags", "frag_keyframe+empty_moov+negative_cts_offsets"]),
        lambda: x264("negative_cts.mp4", more=["-movflags", "negative_cts_offsets"]),
        lambda: x264("front.mp4", more=["-movflags", "+faststart"]),
        lambda: x264("shown_late.mp4", more=["-output_ts_offset", "2"]),
        lambda: x264("no_edits.mp4", more=["-use_editlist", "0"]),
        lambda: ff("-f", "lavfi", "-i", SRC % ("320x180", 25, 8), "-f", "lavfi", "-i", "sine=d=8", "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-pix_fmt", "yuv420p", "-g", 40, "-c:a", "aac", "with_sound.mp4"),
        lambda: ff("-f", "lavfi", "-i", "sine=d=8", "-f", "lavfi", "-i", SRC % ("320x180", 25, 8), "-map", 0, "-map", 1, "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-pix_fmt", "yuv420p", "-g", 40, "-c:a", "aac", "sound_first.mov"),
    ]
    second = [
        lambda: copy("base.mp4", "cut.mp4", "-ss", "1.3"),
        lambda: copy("base.mp4", "cut_end.mp4", "-ss", "2.7", "-t", "3.1"),
        lambda: copy("one_key.mp4", "one_key_cut.mp4", "-ss", "3.5"),
        lambda: copy("open.mp4", "open_cut.mp4", "-ss", "2.5"),
        lambda: copy("with_sound.mp4", "sound_cut.mp4", "-ss", "1.9"),
        lambda: copy("base.mp4", "turned_90.mp4", "-display_rotation", "90"),
        lambda: copy("base.mp4", "turned_180.mp4", "-display_rotation", "180"),
        lambda: copy("odd.mp4", "turned_270.mp4", "-display_rotation", "270"),
        lambda: copy("base.mp4", "mirrored.mp4", "-display_hflip"),
        lambda: with_edits("base.mp4", "edit_inside.mp4", [(4.0, 1.0)]),
        lambda: with_edits("base.mp4", "edit_pause.mp4", [(1.5, -1), (5.0, 0.0)]),
        lambda: with_edits("base.mp4", "edit_pause_inside.mp4", [(0.7, -1), (3.0, 2.6)]),
        lambda: with_edits("one_key.mp4", "edit_one_key.mp4", [(2.0, 5.0)]),
        lambda: with_edits("open.mp4", "edit_open.mp4", [(3.0, 1.32)]),
    ]
    # Lists with several stretches of the film, which ffmpeg 6.1 joins in its own way; check.py compares them with the list itself.
    third = [
        lambda: with_edits("base.mp4", "several_edits.mp4", [(2.0, 0.0), (2.0, 4.0)]),
        lambda: with_edits("base.mp4", "several_back.mp4", [(2.0, 4.0), (2.0, 0.0)]),
    ]
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        for part in (first, second + third):
            for f in [pool.submit(f) for f in part]:
                f.result()
    print("%d films" % len([f for f in os.listdir(".") if f.endswith((".mp4", ".mov"))]))


main()
