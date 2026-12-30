#!/usr/bin/env python3
"""Makes H.264 test files with x264 in many settings.

    python3 make_clips.py DIRECTORY [SOURCE.y4m] [--form NAME]

NAME is one of tff, bff (interlaced, with macroblocks that switch between frame and field), 10 (10 bits), 422, 422-10, and tff-422-10; without
it the files have frames with 8 bits in 4:2:0. Settings that x264 does not have for a form are left out.

Needs ffmpeg with libx264. Without SOURCE the pictures are ffmpeg's test pattern with noise and motion; with it they are
taken from the clip and scaled. Files that exist already are kept.
"""
import os
import subprocess
import sys

args = sys.argv[1:]
form = ""
if "--form" in args:
    i = args.index("--form")
    form = args[i + 1]
    args = args[:i] + args[i + 2:]
out = args[0]
clip = args[1] if len(args) > 1 else None
fields = form[:3] if form[:3] in ("tff", "bff") else ""
FORMATS = {"": "yuv420p", "tff": "yuv420p", "bff": "yuv420p", "10": "yuv420p10le", "422": "yuv422p", "422-10": "yuv422p10le", "tff-422-10": "yuv422p10le"}
os.makedirs(out, exist_ok=True)
S = "320x180"
JOBS = []


def add(name, options, size=S, frames=60, ext="mp4", x264=""):
    JOBS.append((name, size, frames, options + (["-x264-params", x264] if x264 else []), ext))


for p in ["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow", "placebo"]:
    add("preset-" + p, ["-preset", p])
for p in ["baseline", "main", "high"]:
    add("profile-" + p, ["-profile:v", p])
    add("profile-%s-crf40" % p, ["-profile:v", p, "-crf", "40"])
    add("profile-%s-crf8" % p, ["-profile:v", p, "-crf", "8"])
for t in ["film", "animation", "grain", "stillimage", "fastdecode", "zerolatency", "psnr", "ssim"]:
    add("tune-" + t, ["-tune", t])
for q in [1, 20, 51]:
    add("qp-%d" % q, ["-qp", str(q)])
for b in [1, 2, 5, 16]:
    add("bframes-%d" % b, ["-bf", str(b)], x264="b-adapt=0")
add("pyramid-none", ["-bf", "4"], x264="b-pyramid=none")
add("pyramid-strict", ["-bf", "4"], x264="b-pyramid=strict")
add("pyramid-normal", ["-bf", "7"], x264="b-pyramid=normal:b-adapt=0")
for d in ["none", "spatial", "temporal", "auto"]:
    add("direct-" + d, ["-bf", "3"], x264="direct=%s:b-adapt=0" % d)
    add("direct-%s-no8x8" % d, ["-bf", "3"], x264="direct=%s:8x8dct=0:b-adapt=0:partitions=all" % d)
for r in [1, 2, 4, 16]:
    add("ref-%d" % r, ["-refs", str(r), "-bf", "2"])
for n in [2, 4, 8]:
    add("slices-%d" % n, [], x264="slices=%d" % n)
add("slice-size", [], x264="slice-max-size=400")
add("slice-mbs", ["-bf", "0"], x264="slice-max-mbs=17:cabac=0")
for w in [0, 1, 2]:
    add("weightp-%d" % w, ["-vf", "fade=in:0:30,fade=out:30:30"], x264="weightp=%d:bframes=0" % w)
add("weightb-0", ["-bf", "3"], x264="weightb=0")
add("weightb-1", ["-bf", "3", "-vf", "fade=in:0:40"], x264="weightb=1:b-adapt=0")
add("open-gop", ["-g", "12"], x264="open-gop=1:bframes=3")
add("closed-gop", ["-g", "12"], x264="open-gop=0:bframes=3")
add("intra-only", ["-g", "1"])
add("intra-refresh", [], x264="intra-refresh=1:keyint=30")
add("constrained-intra", ["-bf", "2"], x264="constrained-intra=1")
add("no-deblock", [], x264="no-deblock=1")
add("deblock-6-6", [], x264="deblock=6,6")
add("deblock--6--6", [], x264="deblock=-6,-6")
add("cavlc", [], x264="cabac=0")
add("cavlc-8x8", ["-crf", "15"], x264="cabac=0:8x8dct=1:partitions=all")
add("cqm-jvt", [], x264="cqm=jvt")
add("cqm-flat", [], x264="cqm=flat")
add("chroma-qp-offset", [], x264="chroma-qp-offset=-8")
add("chroma-qp-offset-12", [], x264="chroma-qp-offset=12:qp=45")
add("me-esa-range", [], x264="me=esa:merange=64:partitions=all:subme=9")
add("aud-nal-hrd", ["-b:v", "300k", "-maxrate", "300k", "-bufsize", "300k"], x264="aud=1:nal-hrd=cbr:force-cfr=1")
add("grey", ["-pix_fmt", "gray"], frames=30)
add("annexb", ["-bf", "2"], ext="h264")
add("annexb-repeat", ["-bf", "2", "-g", "10"], ext="h264", x264="repeat-headers=1")
for size in ["16x16", "18x18", "34x50", "176x144", "322x182", "638x358", "854x480", "1280x720", "1920x1080", "1080x1920", "3840x2160"]:
    n = 60 if int(size.split("x")[0]) < 1000 else 12
    add("size-" + size, [], size=size, frames=n)
    if n == 60 and size not in ("638x358", "854x480"):
        add("size-%s-slow" % size, ["-preset", "veryslow"], size=size, frames=n)

# Baseline and Main have none of these forms but Main fields; pictures of fields need a height that is a multiple of four.
if form:
    JOBS = [j for j in JOBS if not j[0].startswith(("profile-baseline", "profile-main")) and (j[0] != "grey" or "422" not in form)]
if form and form not in ("tff", "bff"):
    JOBS = [(n, s, f, [x for x in o if x not in ("-profile:v", "high")], e) for n, s, f, o, e in JOBS]
if fields:
    JOBS = [(n, "%sx%d" % (s.split("x")[0], (int(s.split("x")[1]) + 3) // 4 * 4), f, o, e) for n, s, f, o, e in JOBS]
    # x264 build 164 predicts from samples that this setting forbids when the two pairs differ in kind. ffmpeg 6.1.1 says "left block unavailable
    # for requested intra mode" of the same macroblock as bbh264.
    JOBS = [j for j in JOBS if j[0] != "constrained-intra"]

done = 0
for name, size, frames, options, ext in JOBS:
    path = os.path.join(out, name + "." + ext)
    if not os.path.exists(path):
        w, h = size.split("x")
        if clip:
            source = ["-i", clip]
            scale = "scale=%s:%s" % (w, h)
        else:
            source = ["-f", "lavfi", "-i", "testsrc2=s=%s:r=25,noise=alls=10:allf=t,rotate=0.02*n:ow=iw:oh=ih" % ("64x64" if int(w) < 64 else size)]
            scale = "scale=%s:%s" % (w, h) if int(w) < 64 else "null"
        if "-vf" in options:
            i = options.index("-vf")
            scale += "," + options[i + 1]
            options = options[:i] + options[i + 2:]
        if "-pix_fmt" not in options:
            options = ["-pix_fmt", FORMATS[form]] + options
        elif "10" in form:
            options = ["gray10le" if x == "gray" else x for x in options]
        if fields:
            # Two pictures become one, so that something moves between the fields.
            scale += ",tinterlace=interleave_%s,setfield=%s" % ("top" if fields == "tff" else "bottom", fields)
            options += ["-flags", "+ilme+ildct"]
            more = "%s=1" % fields + (":level=5.2" if size.startswith("3840") else "")
            if "-x264-params" in options:
                options[options.index("-x264-params") + 1] += ":" + more
            else:
                options += ["-x264-params", more]
        r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + source + ["-vf", scale, "-frames:v", str(frames), "-an", "-c:v", "libx264"] + options + [path])
        if r.returncode:
            print("not made: " + name)
            continue
    done += 1
print("%d of %d files" % (done, len(JOBS)))
