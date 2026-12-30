#!/usr/bin/env python3
"""Decodes many files that are 16, 32 or a little less samples wide, where blocks at both edges of the picture touch each other in memory.

    python3 narrow.py BBH264 OUT.tsv [--encoder BBH264ENC] [--openh264 PROGRAM]

The files come from x264 (through ffmpeg) with 1 to 8 slices, slices of a few macroblocks, all entropy coders, transforms, partitions, B pictures, intra pictures
only, and with and without the filter; with --encoder also from bbh264enc. The pictures of bbh264 with 1 and 8 threads, those of ffmpeg and the encoder's own
reconstruction all have to be equal. PROGRAM is the one from libs/h264enc/tools/openh264.c. It is asked only about files without B pictures: OpenH264 2.4.1
gives other pictures than x264's own reconstruction for most files that have them, of any size.
"""
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

a = sys.argv[1:]
encoder = other = None
if "--encoder" in a:
    i = a.index("--encoder")
    encoder = a[i + 1]
    del a[i:i + 2]
if "--openh264" in a:
    i = a.index("--openh264")
    other = a[i + 1]
    del a[i:i + 2]
tool, table = a
draw = random.Random(16)
WIDTHS = [16, 16, 16, 32, 32, 18, 30, 34, 48]
HEIGHTS = [16, 18, 30, 32, 34, 48, 64, 66, 80, 98, 112, 128, 144, 160, 200, 240, 256, 320, 368, 480, 482, 576, 720, 1000, 1080, 1440, 2160]
OPTIONS = ["", "bframes=0", "bframes=0:cabac=0:partitions=all", "bframes=0:ref=4:8x8dct=1", "cabac=0", "8x8dct=0", "8x8dct=1:partitions=all", "keyint=1", "keyint=1:cabac=0:8x8dct=0", "bframes=3:b-adapt=0", "bframes=3:direct=temporal:b-adapt=0", "bframes=5:b-pyramid=normal:ref=4",
           "no-deblock=1", "deblock=3,3", "constrained-intra=1", "weightp=2:ref=3", "cqm=jvt", "keyint=5:scenecut=0", "chroma-qp-offset=-6", "partitions=none", "me=esa:subme=9:partitions=all"]
SLICES = ["", "slices=2", "slices=3", "slices=4", "slices=8", "slice-max-mbs=1", "slice-max-mbs=5", "slice-max-size=300"]
JOBS = []
for width in (16, 32):
    for height in HEIGHTS:
        for slices in (draw.choice(SLICES[1:5]), draw.choice(SLICES[5:]), ""):
            JOBS.append(("x264", width, height, draw.choice(OPTIONS), slices, draw.choice([14, 22, 28, 36, 45])))
for options in OPTIONS:
    for slices in SLICES:
        JOBS.append(("x264", draw.choice(WIDTHS), draw.choice(HEIGHTS[3:-2]), options, slices, draw.choice([18, 26, 34])))
if encoder:
    for width in (16, 32, 18, 30):
        for height in HEIGHTS:
            JOBS.append(("bbh264enc", width, height, "--gop %d" % draw.choice([1, 2, 4, 250]), "--threads %d" % draw.choice([1, 4]), draw.choice([12, 20, 28, 35, 46])))


def source(path, w, h, frames, seed):
    """A gradient that moves, blocks that jump, and more or less noise."""
    r = random.Random(seed)
    noise, step = r.choice([0, 6, 40, 160]), r.randrange(1, 9)
    with open(path, "wb") as f:
        f.write(b"YUV4MPEG2 W%d H%d F25:1 Ip A1:1 C420jpeg\n" % (w, h))
        for n in range(frames):
            d = bytearray()
            for y in range(h):
                base = (y * step + n * 7) % 200 + (60 if (y // 24 + n // 2) % 3 == 0 else 0)
                d += bytes(min(255, max(0, base + x * step // 2 % 50 + (r.randrange(noise) - noise // 2 if noise else 0))) for x in range(w))
            for c in range(2):
                for y in range(h // 2):
                    d += bytes((90 + c * 30 + (x * 3 + y * step + n * 5) % 70 + (r.randrange(noise // 4 + 1))) & 255 for x in range(w // 2))
            f.write(b"FRAME\n" + d)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def check(item):
    number, (kind, w, h, options, slices, q) = item
    name = "%s %dx%d %s %s q%d" % (kind, w, h, options or "-", slices or "-", q)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source(d + "/in.y4m", w, h, 7, number)
        wrong = []
        if kind == "x264":
            params = ":".join(x for x in (options, slices, "dump-yuv=%s/own" % d) if x)
            r = subprocess.run(["ffmpeg", "-v", "error", "-i", d + "/in.y4m", "-c:v", "libx264", "-threads", "1", "-qp", str(q), "-x264-params", params, d + "/a.mp4"], capture_output=True, text=True)
        else:
            r = subprocess.run([encoder, d + "/in.y4m", "--quality", str(q), *options.split(), *slices.split(), "--recon", d + "/own", "-o", d + "/a.mp4"], capture_output=True, text=True)
        if r.returncode:
            return name, ["not made: " + r.stderr.strip()[-120:]]
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", d + "/a.mp4", "-fps_mode", "passthrough", "-f", "rawvideo", d + "/f"], capture_output=True, text=True)
        wanted = read(d + "/f")
        if r.stderr or len(wanted) != w * h * 3 // 2 * 7:
            wrong.append("ffmpeg: %d bytes %s" % (len(wanted), r.stderr[:100]))
        if read(d + "/own") != wanted:
            wrong.append("ffmpeg differs from the encoder")
        for threads in ("1", "8"):
            r = subprocess.run([tool, "decode", d + "/a.mp4", "--threads", threads, "-o", d + "/b"], capture_output=True, text=True)
            if r.returncode or read(d + "/b") != wanted:
                wrong.append("bbh264 with %s threads differs %s" % (threads, r.stderr.strip()[:100]))
        if other:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=has_b_frames", "-of", "csv=p=0", d + "/a.mp4"], capture_output=True, text=True)
            if r.stdout.strip() == "0":
                subprocess.run(["ffmpeg", "-v", "error", "-i", d + "/a.mp4", "-c", "copy", "-bsf:v", "h264_mp4toannexb", d + "/a.h264"], check=True)
                r = subprocess.run([other, d + "/a.h264", d + "/o"], capture_output=True, text=True)
                asked.append(1)
                if r.returncode or read(d + "/o") != wanted:
                    wrong.append("OpenH264 differs %s" % r.stderr.strip()[:80])
        return name, wrong


asked, bad, missing = [], 0, 0
with ThreadPoolExecutor(4) as pool, open(table, "w") as f:
    for name, wrong in pool.map(check, enumerate(JOBS)):
        f.write("%s\t%s\n" % (name, "; ".join(wrong) or "equal"))
        if wrong and wrong[0].startswith("not made"):
            missing += 1
        elif wrong:
            bad += 1
            if bad <= 12:
                print(name, "|", "; ".join(wrong), flush=True)
print("%d files, %d not made, %d wrong; OpenH264 took part in %d" % (len(JOBS) - missing, missing, bad, len(asked)))
sys.exit(1 if bad else 0)
