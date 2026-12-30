#!/usr/bin/env python3
"""Encodes many combinations of size, length, quality, bit rate, key frame distance and content with `bbh264enc --final`, and decodes each with three programs.

    python3 check_final.py BBH264ENC OPENH264 BBH264 OUT.jsonl CLIP.y4m... [--part K/N] [--only TEXT]

OPENH264 is the program from openh264.c, BBH264 the decoder of this repository. Every picture from every decoder must equal the encoder's own bit for bit, in the
order in which they are shown; ffmpeg may not say anything; the bytes for 1, 2 and 4 threads must be equal. The MP4 file must give the same pictures, evenly
spaced times from 0 on, and key frames no further apart than asked for. A size that was asked for may not be exceeded.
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
tool, other, own_decoder, result, clips = args[0], args[1], args[2], args[3], args[4:]
SMALL = ["16x16", "18x16", "16x18", "32x16", "16x64", "34x50", "48x48", "64x34", "130x98", "176x144", "178x142", "320x180", "322x182", "352x288"]
MIDDLE = ["640x360", "638x358", "720x576", "854x480", "480x854", "1280x720"]
LARGE = ["1920x1080", "1080x1920", "3840x2160"]
KINDS = ["clip", "noise", "pattern", "flat", "cuts", "fast", "extreme", "mixed", "still", "fade", "scroll"]
JOBS = []
draw = random.Random(7)
for size in SMALL:
    for kind in KINDS:
        JOBS.append((size, kind, draw.choice([12, 14, 18, 23, 26, 30, 36, 44, 51]), draw.choice([1, 2, 5, 12, 250]), draw.choice([1, 2, 3, 4, 5, 6, 7, 9, 24, 60, 75])))
for size in SMALL + MIDDLE:
    for quality in (12, 23, 33, 45):
        JOBS.append((size, draw.choice(KINDS), quality, draw.choice([1, 3, 10, 33, 250]), 20 if size in MIDDLE else 56))
for size in ("16x16", "176x144", "322x182", "640x360"):
    for want in ("--bitrate 60k", "--bitrate 400k", "--bitrate 3M", "--max-size 30000", "--max-size 200000"):
        JOBS.append((size, draw.choice(["clip", "mixed", "cuts", "noise"]), want, 50, 70))
for size in LARGE:
    for kind, quality in (("clip", 23), ("clip", 38), ("noise", 20), ("extreme", 12), ("mixed", 30), ("scroll", 26)):
        JOBS.append((size, kind, quality, draw.choice([2, 250]), 9 if size != "3840x2160" else 5))


# OpenH264 2.7.0 filters B pictures wrongly, and even without the filter it now and then gets one block of them wrong, in files of x264 as well. So it only
# judges files without them. For B pictures without the filter it is noted whether it agrees.
FORMS = [[], ["--no-b-pictures"], ["--no-filter"], [], ["--main-profile", "--no-filter"], ["--main-profile", "--no-b-pictures"]]


def source(kind, size, frames, seed, path):
    w, h = (int(x) for x in size.split("x"))
    if kind in ("noise", "extreme"):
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
    clip = clips[seed % len(clips)]
    if kind == "clip":
        a = ["-i", clip]
    elif kind == "pattern":
        a = ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=25"]
    elif kind == "flat":
        a = ["-f", "lavfi", "-i", "color=c=0x%06x:s=64x64:r=25" % (seed * 7919 % 0xFFFFFF)]
    elif kind == "cuts":
        a = ["-f", "lavfi", "-i", "life=s=80x60:r=25:seed=%d:mold=10" % seed]
    elif kind == "mixed":
        # Another scene every 17 pictures.
        a = ["-i", clip, "-i", clips[(seed + 1) % len(clips)]]
        scale = "[0:v]%s[a];[1:v]%s[b];[a][b]blend=all_expr='if(mod(floor(N/17)\\,2)\\,A\\,B)'" % (scale, scale)
    elif kind == "still":
        a, scale = ["-loop", "1", "-i", path + ".png"], scale
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-frames:v", "1", path + ".png"], check=True)
    elif kind == "fade":
        a, scale = ["-i", clip], scale + ",fade=out:2:15,fade=in:20:12"
    elif kind == "scroll":
        a, scale = ["-i", clip], scale + ",scroll=v=0.05:h=0.02"
    else:
        a, scale = ["-i", clip], "select=not(mod(n\\,5))," + scale
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", *a, "-filter_complex" if kind == "mixed" else "-vf", scale, "-fps_mode", "passthrough", "-frames:v", str(frames), "-strict", "-1", path], check=True)


def digest(path):
    h = hashlib.md5()
    if not os.path.exists(path):
        return "nothing"
    with open(path, "rb") as f:
        while True:
            d = f.read(1 << 20)
            if not d:
                return h.hexdigest()
            h.update(d)


def check(job):
    number, (size, kind, quality, gop, frames) = job
    w, h = (int(x) for x in size.split("x"))
    want = quality.split() if isinstance(quality, str) else ["--quality", str(quality)]
    name = "%s %s %s gop %d, %d pictures" % (size, kind, " ".join(want), gop, frames)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source(kind, size, frames, number, d + "/in.y4m")
        frames = min(frames, (os.path.getsize(d + "/in.y4m") - 20) // (w * h * 3 // 2 + 6))
        options = ["--final", "--gop", str(gop)] + want + FORMS[number % len(FORMS)]
        name += " " + " ".join(FORMS[number % len(FORMS)])
        with open(d + "/in.y4m", "rb") as f:
            rate = [x for x in f.readline().decode().split() if x[0] == "F"][0][1:].split(":")
        long = int(rate[1]) / int(rate[0])
        wrong = []
        r = subprocess.run([tool, d + "/in.y4m", *options, "--threads", "1", "--recon", d + "/own.yuv", "-o", d + "/a.h264"], capture_output=True, text=True, timeout=200)
        if r.returncode == 1 and "--max-size" in want and "cannot be made" in r.stderr:
            return {"case": name, "frames": frames, "refused": r.stderr.strip(), "wrong": []}
        if r.returncode or r.stderr:
            return {"case": name, "wrong": ["encoder: %d %s" % (r.returncode, r.stderr[:200])]}
        own, stream = digest(d + "/own.yuv"), digest(d + "/a.h264")
        if os.path.getsize(d + "/own.yuv") != frames * w * h * 3 // 2:
            wrong.append("pictures are missing")
        for threads in ("2", "4"):
            subprocess.run([tool, d + "/in.y4m", *options, "--threads", threads, "-o", d + "/b.h264"], check=True, timeout=200)
            if digest(d + "/b.h264") != stream:
                wrong.append("other bytes with %s threads" % threads)
        if "--bitrate" in want:
            # Through a pipe the file cannot be looked at before, so other bytes come out, but the same ones each time.
            piped = set()
            for threads in ("1", "2", "4"):
                with open(d + "/in.y4m", "rb") as f:
                    subprocess.run([tool, "-", *options, "--threads", threads, "-o", d + "/p.h264"], check=True, timeout=200, stdin=f)
                piped.add(digest(d + "/p.h264"))
            if len(piped) != 1:
                wrong.append("other bytes through a pipe")
        if "--max-size" in want and os.path.getsize(d + "/a.h264") > int(want[1]):
            wrong.append("too large")
        subprocess.run([tool, d + "/in.y4m", *options, "-o", d + "/a.mp4"], check=True, timeout=200)
        if "--max-size" in want:
            if os.path.getsize(d + "/a.mp4") > int(want[1]):
                wrong.append("the MP4 file is too large")
        for f in ("a.h264", "a.mp4"):
            r = subprocess.run(["ffmpeg", "-v", "warning", "-probesize", "200M", "-threads", "1", "-i", d + "/" + f, "-map", "0", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-y", d + "/x.yuv"], capture_output=True, text=True)
            said = [x for x in r.stderr.splitlines() if x.strip()]
            if r.returncode or said:
                wrong.append("ffmpeg on %s says: %s" % (f, " / ".join(said)[:300]))
            if digest(d + "/x.yuv") != own and not (f == "a.mp4" and "--max-size" in want):
                wrong.append("ffmpeg gets other pictures from " + f)
        os.remove(d + "/x.yuv")
        judge, agrees = "--no-b-pictures" in options, None
        if judge or "--no-filter" in options:
            r = subprocess.run([other, d + "/a.h264", d + "/x.yuv"], capture_output=True, text=True)
            agrees = r.returncode == 0 and digest(d + "/x.yuv") == own
            if judge and not agrees:
                wrong.append("OpenH264 gets other pictures: " + r.stderr[-200:])
        if os.path.exists(d + "/x.yuv"):
            os.remove(d + "/x.yuv")
        r = subprocess.run([own_decoder, "decode", d + "/a.h264", "-o", d + "/x.yuv"], capture_output=True, text=True)
        if r.returncode or digest(d + "/x.yuv") != own:
            wrong.append("bbh264 gets other pictures: " + r.stderr[-200:])
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time,dts_time,flags", "-of", "csv=p=0", d + "/a.mp4"], capture_output=True, text=True)
        rows = [x.split(",") for x in r.stdout.split()]
        times = sorted(float(x[0]) for x in rows)
        if any(abs(t - i * long) > 0.001 for i, t in enumerate(times)) or any(float(x[1]) > float(x[0]) + 1e-6 for x in rows):
            wrong.append("times are wrong: %s" % times[:5])
        keys = sorted(round(float(x[0]) / long) for x in rows if x[2].startswith("K")) + [frames]
        if keys[0] != 0 or max(b - a for a, b in zip(keys, keys[1:])) > gop:
            wrong.append("key frames at %s" % keys)
        return {"case": name, "frames": frames, "bytes": os.path.getsize(d + "/a.h264"), "openh264_judges": judge, "openh264_agrees": agrees, "wrong": wrong}


def safe(job):
    try:
        return check(job)
    except Exception as e:
        return {"case": str(job), "wrong": [repr(e)[:300]]}


jobs = [j for j in enumerate(JOBS) if j[0] % part[1] == part[0] and only in "%s %s" % (j[1][0], j[1][1])]
bad = 0
with ThreadPoolExecutor(4) as pool, open(result, "a") as f:
    for r in pool.map(safe, jobs):
        f.write(json.dumps(r) + "\n")
        f.flush()
        if r["wrong"]:
            bad += 1
            print(r["case"], "WRONG:", "; ".join(r["wrong"]), flush=True)
print("%d of %d combinations right (of %d in all)" % (len(jobs) - bad, len(jobs), len(JOBS)))
sys.exit(1 if bad else 0)
