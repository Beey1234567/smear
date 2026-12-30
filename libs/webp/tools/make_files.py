#!/usr/bin/env python3
"""Makes several hundred WebP files with cwebp, img2webp and webpmux, all generated, for comparing decoders.

    python3 -I make_files.py CWEBP_DIR OUT_DIR [FILM.mp4 ...]

CWEBP_DIR holds the programs of libwebp. Pictures come from generators of ffmpeg, from numbers made here, and from the films if
some are named. The files are the same in every run.
"""
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

tools, out, films = sys.argv[1], sys.argv[2], sys.argv[3:]
src = os.path.join(out, "sources")
os.makedirs(src, exist_ok=True)
rnd = random.Random(33)


def ff(args, name):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args, "-frames:v", "1", name], check=True)
    return name


def pam(name, w, h, px):
    with open(name, "wb") as f:
        f.write(b"P7\nWIDTH %d\nHEIGHT %d\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n" % (w, h))
        f.write(bytes(px))
    return name


pictures = []
sizes = [(1, 1), (2, 3), (15, 17), (16, 16), (17, 15), (33, 100), (175, 143), (320, 180), (641, 361)]
for i, (w, h) in enumerate(sizes):
    pictures.append(ff(["-f", "lavfi", "-i", f"testsrc2=s={max(w + w % 2, 64)}x{max(h + h % 2, 64)}", "-vf", f"crop={w}:{h}:0:0:exact=1,format=rgb24"], f"{src}/pattern{i}.png"))
    pictures.append(ff(["-f", "lavfi", "-i", f"mandelbrot=s={max(w + w % 2, 16)}x{max(h + h % 2, 16)}", "-vf", f"crop={w}:{h}:0:0:exact=1,format=rgb24"], f"{src}/fractal{i}.png"))
    px = bytearray()
    for y in range(h):
        for x in range(w):
            px += bytes((x * 255 // w, y * 255 // h, rnd.randrange(256), max(0, min(255, (x + y) * 400 // (w + h) - 50))))
    pictures.append(pam(f"{src}/clear{i}.pam", w, h, px))
    colours = [bytes(rnd.randrange(256) for _ in range(3)) + b"\xff" for _ in range([2, 3, 4, 5, 16, 17, 100, 256, 12][i])]
    pictures.append(pam(f"{src}/few{i}.pam", w, h, b"".join(colours[(x // 3 * 7 + y // 2 * 5 + (x * y) // 50) % len(colours)] for y in range(h) for x in range(w))))
for i, film in enumerate(films):
    for k, size in enumerate(["scale=480:270", "crop=333:221:600:300", "crop=800:450:500:200"]):
        pictures.append(ff(["-ss", str(2 + k), "-i", film, "-vf", size + ",format=rgb24"], f"{src}/film{i}{k}.png"))

ways = [["-lossless", "-m", "0"], ["-lossless", "-m", "3", "-q", "50"], ["-lossless", "-m", "6", "-q", "100"], ["-near_lossless", "40"]]
ways += [["-q", str(q), "-m", str(m)] for q, m in [(0, 0), (5, 1), (20, 2), (40, 3), (75, 4), (90, 5), (100, 6)]]
ways += [["-nostrong", "-f", "60"], ["-f", "0"], ["-f", "100", "-sharpness", "7"], ["-sharpness", "3", "-sns", "100"], ["-segments", "1"], ["-segments", "2", "-q", "30"],
         ["-low_memory", "-q", "85"], ["-pass", "4", "-size", "3000"], ["-alpha_q", "30"], ["-alpha_method", "0"], ["-alpha_filter", "best"], ["-alpha_filter", "none"],
         ["-preset", "text", "-q", "60"], ["-pre", "2"], ["-exact", "-lossless"], ["-sharp_yuv"]]

jobs = []
for i, p in enumerate(pictures):
    for k, way in enumerate(ways):
        # Every way with every third picture, so each kind of picture meets each way.
        if (i + k) % 3 == 0:
            jobs.append(([f"{tools}/cwebp", "-quiet", *way, p, "-o"], f"{out}/p{i:02}w{k:02}.webp"))
# Animations: pictures of the same size, lossy, lossless and mixed, laid over each other or replacing what is there.
for i in range(12):
    w, h = [(64, 48), (175, 143), (33, 100)][i % 3]
    frames = []
    for k in range(5):
        px = bytearray()
        for y in range(h):
            for x in range(w):
                inside = abs(x - (k * 9 + 10)) < 12 and abs(y - 25) < 15
                px += bytes((x * 3 & 255, y * 5 & 255, k * 40, 255)) if inside else bytes((40, 80, 120, [255, 0, (x * 2 + k * 30) & 255][i // 4]))
        frames.append(pam(f"{src}/move{i}_{k}.pam", w, h, px))
    each = [[], ["-lossy"], ["-lossless"], ["-lossy", "-q", "30"], ["-lossless"]]
    head = [["-mixed"], ["-lossy"], ["-lossless"]][i % 3] if i % 2 else []
    args = [f"{tools}/img2webp", "-loop", "2", *head, "-d", "70"]
    for k in range(5):
        args += (each[k] if not head else []) + [frames[k]]
    jobs.append(([*args, "-o"], f"{out}/a{i:02}.webp"))


def make(job):
    r = subprocess.run(job[0] + [job[1]], capture_output=True, text=True)
    return "" if r.returncode == 0 else f"{job[1]}: {r.stderr.strip()[-200:]}"


with ThreadPoolExecutor(4) as pool:
    bad = [m for m in pool.map(make, jobs) if m]
print(f"{len(jobs) - len(bad)} files, {len(bad)} not made")
for m in bad[:10]:
    print(m)
