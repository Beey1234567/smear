#!/usr/bin/env python3
"""Encodes many combinations of size, quality, key frame interval and content, and decodes each with ffmpeg and with OpenH264.

    python3 check.py BBH264ENC OPENH264 OUT.jsonl CLIP.y4m... [--part K/N] [--only TEXT]

OPENH264 is the program from openh264.c. Every picture from both decoders must equal the encoder's own reconstruction bit for bit, neither may say
anything, and the bytes for 1, 2 and 4 threads must be equal. MP4 is checked too: the same pictures, and key frames where they were asked for.
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

args = sys.argv[1:]
part, only = (0, 1), ""
if "--only" in args:
    i = args.index("--only")
    only = args[i + 1]
    del args[i:i + 2]
if "--part" in args:
    i = args.index("--part")
    part = tuple(int(x) for x in args[i + 1].split("/"))
    del args[i:i + 2]
tool, other, result, clips = args[0], args[1], args[2], args[3:]
SMALL = ["16x16", "18x16", "16x18", "32x16", "16x64", "34x50", "48x48", "64x34", "130x98", "176x144", "178x142", "320x180", "322x182", "352x288"]
MIDDLE = ["640x360", "638x358", "720x576", "854x480", "480x854", "1280x720", "1366x768"]
LARGE = ["1920x1080", "1080x1920", "2560x1440", "3840x2160"]
KINDS = ["clip", "noise", "pattern", "flat", "cuts", "fast", "extreme"]
JOBS = []
draw = random.Random(1)
for size in SMALL:
    for kind in KINDS:
        JOBS.append((size, kind, draw.choice([12, 14, 18, 22, 26, 28, 30, 34, 40, 51]), draw.choice([1, 2, 5, 12, 250]), None))
for size in SMALL + MIDDLE:
    for quality in (12, 24, 33, 45):
        JOBS.append((size, draw.choice(KINDS), quality, draw.choice([1, 3, 10, 250]), None))
for size in ("176x144", "322x182", "640x360", "1280x720"):
    for rate in ("60k", "400k", "3M"):
        JOBS.append((size, "clip", None, 50, rate))
for quality in range(12, 52, 3):
    JOBS.append(("352x288", "clip", quality, 7, None))
for size in LARGE:
    for kind, quality in (("clip", 28), ("clip", 38), ("noise", 20), ("extreme", 12), ("cuts", 31)):
        JOBS.append((size, kind, quality, draw.choice([2, 250]), None))


def source(kind, size, frames, seed, path):
    w, h = (int(x) for x in size.split("x"))
    if kind == "noise" or kind == "extreme":
        # Random samples; extreme ones are only 0 or 255.
        r = random.Random(seed)
        with open(path, "wb") as f:
            f.write(b"YUV4MPEG2 W%d H%d F25:1 Ip A1:1 C420jpeg\n" % (w, h))
            for _ in range(frames):
                d = r.randbytes(w * h * 3 // 2)
                if kind == "extreme":
                    d = d.translate(bytes(0 if x < 128 else 255 for x in range(256)))
                f.write(b"FRAME\n" + d)
        return
    scale = "scale=%d:%d,setsar=1,format=yuv420p" % (w, h)
    if kind == "clip":
        a = ["-i", clips[seed % len(clips)]]
    elif kind == "pattern":
        a, scale = ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=25"], scale
    elif kind == "flat":
        a = ["-f", "lavfi", "-i", "color=c=0x%06x:s=64x64:r=25" % (seed * 7919 % 0xFFFFFF)]
    elif kind == "cuts":
        a = ["-f", "lavfi", "-i", "life=s=80x60:r=25:seed=%d:mold=10" % seed]
    else:
        a, scale = ["-i", clips[seed % len(clips)]], "select=not(mod(n\\,5))," + scale
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", *a, "-vf", scale, "-fps_mode", "passthrough", "-frames:v", str(frames), "-strict", "-1", path], check=True)


def digest(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            d = f.read(1 << 20)
            if not d:
                return h.hexdigest()
            h.update(d)


def check(job):
    number, (size, kind, quality, gop, rate) = job
    w, h = (int(x) for x in size.split("x"))
    pixels = w * h
    frames = 24 if pixels < 200000 else 10 if pixels < 1500000 else 4
    name = "%s %s %s gop %d" % (size, kind, "rate " + rate if rate else "quality %d" % quality, gop)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source(kind, size, frames, number, d + "/in.y4m")
        options = ["--gop", str(gop)] + (["--bitrate", rate] if rate else ["--quality", str(quality)])
        wrong = []
        r = subprocess.run([tool, d + "/in.y4m", *options, "--threads", "1", "--recon", d + "/own.yuv", "-o", d + "/a.h264"], capture_output=True, text=True, timeout=100)
        if r.returncode or r.stderr:
            return {"case": name, "wrong": ["encoder: %d %s" % (r.returncode, r.stderr[:200])]}
        own, stream = digest(d + "/own.yuv"), digest(d + "/a.h264")
        if os.path.getsize(d + "/own.yuv") != frames * pixels * 3 // 2:
            wrong.append("pictures are missing")
        for threads in ("2", "4"):
            subprocess.run([tool, d + "/in.y4m", *options, "--threads", threads, "-o", d + "/b.h264"], check=True, timeout=100)
            if digest(d + "/b.h264") != stream:
                wrong.append("other bytes with %s threads" % threads)
        subprocess.run([tool, d + "/in.y4m", *options, "-o", d + "/a.mp4"], check=True, timeout=100)
        for f in ("a.h264", "a.mp4"):
            r = subprocess.run(["ffmpeg", "-v", "warning", "-probesize", "200M", "-threads", "1", "-i", d + "/" + f, "-map", "0", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-y", d + "/x.yuv"], capture_output=True, text=True)
            said = [x for x in r.stderr.splitlines() if x.strip()]
            if r.returncode or said:
                wrong.append("ffmpeg on %s says: %s" % (f, " / ".join(said)[:300]))
            if digest(d + "/x.yuv") != own:
                wrong.append("ffmpeg gets other pictures from " + f)
        r = subprocess.run([other, d + "/a.h264", d + "/x.yuv"], capture_output=True, text=True)
        if r.returncode or digest(d + "/x.yuv") != own:
            wrong.append("OpenH264 gets other pictures: " + r.stderr[-200:])
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=flags", "-of", "csv=p=0", d + "/a.mp4"], capture_output=True, text=True)
        keys = [i for i, x in enumerate(r.stdout.split()) if x.startswith("K")]
        if keys != list(range(0, frames, gop)):
            wrong.append("key frames at %s" % keys)
        return {"case": name, "frames": frames, "bytes": os.path.getsize(d + "/a.h264"), "wrong": wrong}


jobs = [j for j in enumerate(JOBS) if j[0] % part[1] == part[0] and only in "%s %s" % (j[1][0], j[1][1])]
bad = 0
with ThreadPoolExecutor(4) as pool, open(result, "a") as f:
    for r in pool.map(check, jobs):
        f.write(json.dumps(r) + "\n")
        f.flush()
        if r["wrong"]:
            bad += 1
            print(r["case"], "WRONG:", "; ".join(r["wrong"]), flush=True)
print("%d of %d combinations right (of %d in all)" % (len(jobs) - bad, len(jobs), len(JOBS)))
sys.exit(1 if bad else 0)
