#!/usr/bin/env python3
"""Encodes many combinations of size, depth, quality, key frame interval and content, and decodes each with ffmpeg and with bbhevc.

    python3 check.py BBHEVCENC BBHEVC FFMPEG OUT.jsonl CLIP.y4m... [--part K/N] [--only TEXT]

Every picture from both decoders must equal the encoder's own reconstruction bit for bit, neither may say anything, and the bytes for 1, 2 and 4 threads must be equal.
MP4 is checked too: the same pictures at even distances, and key frames where they were asked for.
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
tool, own_decoder, ffmpeg, result, clips = args[0], args[1], args[2], args[3], args[4:]
SMALL = ["16x16", "18x16", "16x18", "32x16", "16x64", "34x50", "48x48", "64x34", "130x98", "176x144", "178x142", "320x180", "322x182", "352x288"]
MIDDLE = ["640x360", "638x358", "720x576", "854x480", "480x854", "1280x720", "1366x768"]
LARGE = ["1920x1080", "1080x1920", "2560x1440", "3840x2160"]
KINDS = ["clip", "noise", "pattern", "flat", "cuts", "fast", "extreme", "scroll"]
JOBS = []
draw = random.Random(1)
for size in SMALL:
    for kind in KINDS:
        JOBS.append((size, kind, draw.choice([8, 8, 10]), draw.choice([8, 12, 18, 22, 26, 28, 30, 34, 40, 51]), draw.choice([1, 2, 5, 12, 250]), None))
for size in SMALL + MIDDLE:
    for quality in (8, 21, 33, 45):
        JOBS.append((size, draw.choice(KINDS), draw.choice([8, 10]), quality, draw.choice([1, 3, 10, 250]), None))
for size in ("176x144", "322x182", "640x360", "1280x720"):
    for rate in ("60k", "400k", "3M"):
        JOBS.append((size, "clip", draw.choice([8, 10]), None, 50, rate))
for quality in range(8, 52, 3):
    JOBS.append(("352x288", "clip", 8 if quality % 2 else 10, quality, 17, None))
for size in LARGE:
    for kind, quality in (("clip", 26), ("clip", 36), ("noise", 24), ("extreme", 14), ("cuts", 31)):
        JOBS.append((size, kind, draw.choice([8, 8, 10]), quality, draw.choice([2, 250]), None))
# Pages of letters that are scrolled: blocks without a transform, and motion over hundreds of rows. Each speed in turn.
for size in SMALL + MIDDLE + LARGE:
    for quality in (draw.choice([8, 14, 20]), draw.choice([26, 32, 45])):
        JOBS.append((size, "page", draw.choice([8, 8, 10]), quality, draw.choice([3, 250]), None))


def page(w, h, depth, frames, seed, path):
    r = random.Random(seed)
    letters = [[bytes(r.choice((0x10, 0x20, 0xE8, 0xF0, 0xF0)) if 0 < x < 7 and 0 < y < 11 else 0xF0 for x in range(8)) for y in range(12)] for _ in range(40)]
    wide = (w + 7) // 8
    luma, tints = [], []
    while len(luma) < h + 60 * frames:
        line = [r.choice(letters) if r.random() < 0.8 else [b"\xf0" * 8] * 12 for _ in range(wide)]
        luma += [b"".join(c[y] for c in line)[:w] for y in range(12)]
        # Some lines have a colour, some only a part of one.
        ink = b"".join(bytes([r.choice((128, 128, 128, 90, 200))]) * 4 for _ in range(wide))[: w // 2]
        tints += [ink] * 6
    wider = lambda d: d if depth == 8 else b"".join(bytes(((x << 2) & 255, x >> 6)) for x in d)
    if depth == 10:
        seen = {}
        luma, tints = [seen.setdefault(d, wider(d)) for d in luma], [seen.setdefault(d, wider(d)) for d in tints]
    at = 0
    with open(path, "wb") as f:
        f.write(b"YUV4MPEG2 W%d H%d F25:1 Ip A1:1 C420%s\n" % (w, h, b"p10" if depth == 10 else b"jpeg"))
        for _ in range(frames):
            tint = b"".join(tints[at // 2: at // 2 + h // 2])
            f.write(b"FRAME\n" + b"".join(luma[at: at + h]) + tint + tint)
            at += 2 * r.randrange(2, 27)


def source(kind, size, depth, frames, seed, path):
    w, h = (int(x) for x in size.split("x"))
    if kind == "page":
        return page(w, h, depth, frames, seed, path)
    if kind == "noise" or kind == "extreme":
        # Random samples; extreme ones are only the smallest or the largest.
        r = random.Random(seed)
        with open(path, "wb") as f:
            f.write(b"YUV4MPEG2 W%d H%d F25:1 Ip A1:1 C420%s\n" % (w, h, b"p10" if depth == 10 else b"jpeg"))
            for _ in range(frames):
                d = r.randbytes(w * h * 3 // 2)
                if kind == "extreme":
                    d = d.translate(bytes(0 if x < 128 else 255 for x in range(256)))
                if depth == 10:
                    low = d if kind == "extreme" else r.randbytes(len(d))
                    b = bytearray(2 * len(d))
                    b[0::2] = low
                    b[1::2] = d.translate(bytes(x & 3 for x in range(256)))
                    d = bytes(b)
                f.write(b"FRAME\n" + d)
        return
    scale = "scale=%d:%d,setsar=1,format=yuv420p%s" % (w, h, "10le" if depth == 10 else "")
    if kind == "clip":
        a = ["-i", clips[seed % len(clips)]]
    elif kind == "pattern":
        a = ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=25"]
    elif kind == "flat":
        a = ["-f", "lavfi", "-i", "color=c=0x%06x:s=64x64:r=25" % (seed * 7919 % 0xFFFFFF)]
    elif kind == "cuts":
        a = ["-f", "lavfi", "-i", "life=s=80x60:r=25:seed=%d:mold=10" % seed]
    elif kind == "scroll":
        a, scale = ["-i", clips[seed % len(clips)]], "crop=iw/2:ih/2:mod(n*37\\,iw/2):mod(n*23\\,ih/2)," + scale
    else:
        a, scale = ["-i", clips[seed % len(clips)]], "select=not(mod(n\\,5))," + scale
    subprocess.run([ffmpeg, "-v", "error", "-y", "-threads", "1", *a, "-vf", scale, "-fps_mode", "passthrough", "-frames:v", str(frames), "-strict", "-1", path], check=True)


def digest(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            d = f.read(1 << 20)
            if not d:
                return h.hexdigest()
            h.update(d)


def check(job):
    number, (size, kind, depth, quality, gop, rate) = job
    w, h = (int(x) for x in size.split("x"))
    pixels = w * h
    frames = 26 if pixels < 200000 else 12 if pixels < 1500000 else 10 if kind == "page" else 4
    name = "%s %s %d bits %s gop %d" % (size, kind, depth, "rate " + rate if rate else "quality %d" % quality, gop)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source(kind, size, depth, frames, number, d + "/in.y4m")
        # Clips can be shorter than asked for.
        with open(d + "/in.y4m", "rb") as f:
            head = len(f.readline())
        frames = (os.path.getsize(d + "/in.y4m") - head) // (pixels * 3 // 2 * (2 if depth == 10 else 1) + 6)
        options = ["--gop", str(gop)] + (["--bitrate", rate] if rate else ["--quality", str(quality)]) + (["--speed", str(number % 3 + 1)] if kind == "page" else [])
        wrong = []
        r = subprocess.run([tool, d + "/in.y4m", *options, "--threads", "1", "--recon", d + "/own.yuv", "-o", d + "/a.hevc"], capture_output=True, text=True, timeout=300)
        if r.returncode or r.stderr:
            return {"case": name, "wrong": ["encoder: %d %s" % (r.returncode, r.stderr[:200])]}
        own, stream = digest(d + "/own.yuv"), digest(d + "/a.hevc")
        if os.path.getsize(d + "/own.yuv") != frames * pixels * 3 // 2 * (2 if depth == 10 else 1):
            wrong.append("the encoder's own pictures have the wrong size")
        for threads in ("2", "4"):
            subprocess.run([tool, d + "/in.y4m", *options, "--threads", threads, "-o", d + "/b.hevc"], capture_output=True, timeout=300)
            if digest(d + "/b.hevc") != stream:
                wrong.append("other bytes with %s threads" % threads)
        r = subprocess.run([tool, d + "/in.y4m", *options, "--threads", "3", "-o", d + "/a.mp4"], capture_output=True, text=True, timeout=300)
        if r.returncode or r.stderr:
            wrong.append("mp4: %s" % r.stderr[:200])
        for path in ("a.hevc", "a.mp4"):
            r = subprocess.run([ffmpeg, "-v", "warning", "-threads", "2", "-i", d + "/" + path, "-f", "rawvideo", "-fps_mode", "passthrough", "-y", d + "/f.yuv"], capture_output=True, text=True)
            # A raw stream of few pictures leaves ffmpeg in doubt about their rate; that is no fault.
            said = "\n".join(x for x in r.stderr.split("\n") if x and "not enough frames to estimate rate" not in x)
            if r.returncode or said or digest(d + "/f.yuv") != own:
                wrong.append("ffmpeg, %s: %s" % (path, said[:300] or "other pictures"))
            r = subprocess.run([own_decoder, "decode", d + "/" + path, "-o", d + "/o.yuv"], capture_output=True, text=True)
            if r.returncode or r.stderr or digest(d + "/o.yuv") != own:
                wrong.append("bbhevc, %s: %s" % (path, r.stderr[:300] or "other pictures"))
        probe = os.path.join(os.path.dirname(ffmpeg), "ffprobe")
        r = subprocess.run([probe, "-v", "warning", "-select_streams", "v", "-show_entries", "frame=pts_time,key_frame", "-of", "csv=p=0", d + "/a.mp4"], capture_output=True, text=True)
        rows = [x.split(",") for x in r.stdout.split()]
        times = [round(float(x[1]) * 25) if kind in ("noise", "extreme", "pattern", "flat", "cuts") else None for x in rows]
        if len(rows) != frames or (times and times[0] is not None and times != list(range(frames))):
            wrong.append("mp4: times %s" % times)
        keys = [i for i, x in enumerate(rows) if x[0] == "1"]
        if not set(range(0, 1)).issubset(keys) or any(b - a > gop for a, b in zip(keys, keys[1:] + [frames])):
            wrong.append("mp4: key frames at %s" % keys)
        return {"case": name, "frames": frames, "bytes": os.path.getsize(d + "/a.hevc"), "wrong": wrong}


jobs = [j for i, j in enumerate(enumerate(JOBS)) if i % part[1] == part[0]]
bad = 0
with ThreadPoolExecutor(4) as pool, open(result, "a" if part[0] else "w") as out:
    count = 0
    for r in pool.map(check, [j for j in jobs if not only or only in "%s %s" % (j[1][0], j[1][1])]):
        out.write(json.dumps(r) + "\n")
        out.flush()
        count += 1
        if r["wrong"]:
            bad += 1
            if bad < 12:
                print(r["case"], [x[:160] for x in r["wrong"]], flush=True)
print("%d of %d combinations right (of %d in all)" % (count - bad, count, len(JOBS)))
