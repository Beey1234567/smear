#!/usr/bin/env python3
"""JPEG and WebP files of smear and ffmpeg against the picture that was asked for: distance and size.

jpeg_quality.py SMEAR FILM TIME,TIME,... [--webp] [--usual]
The pictures are put into a short film first, each a key picture of nearly full quality, so that every one is quickly found again. What a file is compared
with is that picture as PNG, which is exact with both. Numbers: PSNR of luma and of all colours in dB, bytes.
"""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

tool, film, times = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
webp = "--webp" in sys.argv
FF = os.environ.get("FFMPEG", "ffmpeg")
d = tempfile.mkdtemp(dir="/dev/shm")


def key(i):
    subprocess.run([FF, "-v", "error", "-y", "-ss", times[i], "-i", film, "-frames:v", "1", "-an", "-map_chapters", "-1", "-c:v", "libx264", "-preset", "veryfast", "-qp", "6", "-pix_fmt", "yuv420p", f"{d}/k{i}.mp4"], check=True)


with ThreadPoolExecutor(4) as e:
    list(e.map(key, range(len(times))))


def db(a, b):
    m = np.mean((a.astype(float) - b) ** 2)
    return 99.0 if m == 0 else 10 * np.log10(65025 / m)


def look(path, ref):
    x, y = Image.open(path).convert("RGB"), Image.open(ref).convert("RGB")
    return db(np.asarray(x.convert("L")), np.asarray(y.convert("L"))), db(np.asarray(x), np.asarray(y)), os.path.getsize(path)


def one(j):
    i, size, q = j
    t, clip = str(i), f"{d}/k{i}.mp4"
    n = f"{d}/{t}_{size.replace(':', 'x')}_{q}"
    ref = n + ".png"
    vf = ["-vf", "scale=" + size + ":flags=bicubic+full_chroma_int"] if size else []
    subprocess.run([FF, "-v", "error", "-y", "-i", clip, "-frames:v", "1", *vf, ref], check=True)
    out = []
    for i, x in enumerate((tool, FF)):
        env = {**os.environ, "SMEAR_USE": "ours"}
        if webp:
            a = ["-i", ref, *(["-q:v", q] if q else []), f"{n}_{i}.webp"]
        else:
            a = ["-i", clip, "-frames:v", "1", *(["-vf", "scale=" + size] if size else []), *(["-q:v", q] if q else []), f"{n}_{i}.jpg"]
        subprocess.run([x, "-v", "error", "-y", *a], check=True, env=env)
        out.append(look(a[-1], ref))
        os.remove(a[-1])
    os.remove(ref)
    return size, q, out


qs = [""] if "--usual" in sys.argv else ["", "50", "75", "90"] if webp else ["", "2", "3", "5", "10", "31"]
SIZES = ("", "1280:720", "640:360", "320:180")
jobs = [(t, s, q) for s in SIZES for q in qs for t in range(len(times))]
with ThreadPoolExecutor(4) as e:
    rows = list(e.map(one, jobs))
print("size      q     luma dB: ours ffmpeg, worst difference | colours: ours ffmpeg, worst | bytes ours/ffmpeg: median, range")
for s in SIZES:
    for q in qs:
        r = [o for a, b, o in rows if a == s and b == q]
        l = [(o[0][0], o[1][0]) for o in r]
        c = [(o[0][1], o[1][1]) for o in r]
        z = sorted(o[0][2] / o[1][2] for o in r)
        med = lambda v: float(np.median(v))
        print(f"{s or 'full':9} {q or '-':4} {med([a for a, _ in l]):6.2f} {med([b for _, b in l]):6.2f} {min(a - b for a, b in l):+6.2f} | {med([a for a, _ in c]):6.2f} {med([b for _, b in c]):6.2f} {min(a - b for a, b in c):+6.2f} | {med(z):.3f} ({z[0]:.3f} to {z[-1]:.3f})")
import shutil
shutil.rmtree(d)
