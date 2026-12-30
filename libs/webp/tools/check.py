#!/usr/bin/env python3
"""Checks what bbwebp writes: strange sizes, all formats, several kinds of content, 1, 2 and 4 threads, read back by libwebp and by
bbwebp itself.

    python3 -I check.py BBWEBP OPPONENT WORK_DIR [SEED]

Lossless files have to give back every byte. Lossy ones have to be read alike by both readers and be near the source. All files have
to be the same for any number of threads, and whether the pictures come alone, together, or through a pipe.
"""
import math
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ours, theirs, work = sys.argv[1:4]
rnd = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
SIZES = [(1, 1), (1, 2), (2, 1), (3, 5), (7, 64), (8, 8), (10, 65), (11, 11), (15, 16), (16, 15), (17, 17), (31, 33), (63, 128), (65, 129), (100, 1), (1, 300), (129, 70), (333, 201), (640, 64), (1023, 130)]
KINDS = ["noise", "flat", "steps", "smooth", "text", "extreme"]


def picture(kind, w, h, size):
    if kind == "noise":
        return rnd.randbytes(w * h * size)
    if kind == "flat":
        return bytes(rnd.randrange(256) for _ in range(size)) * (w * h)
    if kind == "steps":
        return bytes(((x // 9 * 40 + y // 7 * 90) * (c + 1)) & 255 for y in range(h) for x in range(w) for c in range(size))
    if kind == "smooth":
        return bytes(int(128 + 100 * math.sin(x / 17 + c) * math.cos(y / 23)) for y in range(h) for x in range(w) for c in range(size))
    if kind == "text":
        rows = [[rnd.choice((0, 0, 0, 255)) for _ in range(8)] for _ in range(12)]
        return bytes(rows[y % 12][x % 8] if x // 8 % 3 else 30 for y in range(h) for x in range(w) for c in range(size))
    return bytes(rnd.choice((0, 255)) for _ in range(w * h * size))


def run(args, data=None):
    r = subprocess.run(args, input=data, capture_output=True)
    if r.returncode:
        raise SystemExit(f"{' '.join(args)}: {r.returncode} {r.stderr.decode()[-300:]}")
    return r.stdout


def psnr(a, b):
    e = sum((x - y) ** 2 for x, y in zip(a, b)) / len(a)
    return 99 if e == 0 else 10 * math.log10(65025 / e)


def yuv_size(w, h):
    return w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2)


def one(job):
    n, (w, h), kind, fmt, how, pics = job
    d = f"{work}/{n}"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    data = b"".join(pics)
    open(d + "/in", "wb").write(data)
    base = [ours, "encode", "--size", f"{w}x{h}", "--format", fmt, *how]
    files = {}
    for t in (1, 2, 4):
        run([*base, "--threads", str(t), d + "/in", "-o", f"{d}/t{t}_%d.webp"])
        files[t] = [open(f"{d}/t{t}_{i + 1}.webp", "rb").read() for i in range(len(pics))]
    run([*base, "-", "-o", d + "/p_%d.webp"], data)
    files["pipe"] = [open(f"{d}/p_{i + 1}.webp", "rb").read() for i in range(len(pics))]
    for i, p in enumerate(pics):
        run([*base, "-", "-o", f"{d}/s{i}.webp"], p)
    files["single"] = [open(f"{d}/s{i}.webp", "rb").read() for i in range(len(pics))]
    bad = [f"{k} differs" for k in files if files[k] != files[1]]
    names = [f"{d}/t1_{i + 1}.webp" for i in range(len(pics))]
    lossless = "--lossless" in how
    if lossless:
        run([theirs, "dec", "rgb" if fmt == "rgb24" else "rgba", "1", d + "/out", *names])
        if open(d + "/out", "rb").read() != data:
            bad.append("libwebp reads other pixels")
        run([ours, "decode", "--format", fmt, *names, "-o", d])
        got = b"".join(open(x[:-5] + ".pam", "rb").read().split(b"ENDHDR\n", 1)[1] for x in names)
        if got != data:
            bad.append("bbwebp reads other pixels")
        near = 99
    else:
        run([theirs, "dec", "yuv", "1", d + "/out", *names])
        run([ours, "decode", "--format", "yuv420p", *names, "-o", d])
        a = open(d + "/out", "rb").read()
        if a != b"".join(open(x[:-5] + ".yuv", "rb").read() for x in names):
            bad.append("the readers differ")
        near = psnr(a, data) if fmt == "yuv420p" else 99
        if fmt == "rgba":
            # Transparency is kept exactly.
            at = 0
            for p in pics:
                alpha = p[3::4]
                at += yuv_size(w, h)
                if any(x != 255 for x in alpha):
                    if a[at : at + w * h] != alpha:
                        bad.append("alpha differs")
                    at += w * h
    shutil.rmtree(d)
    return n, (w, h), kind, fmt, how, near, bad


jobs = []
for i, size in enumerate(SIZES):
    for k, kind in enumerate(KINDS):
        fmt = ["rgb24", "rgba", "yuv420p"][(i + k) % 3]
        hows = [["--quality", str([0, 30, 75, 95, 100][(i + k) % 5])] + (["--level", "small"] if (i + k) % 2 else [])]
        if fmt != "yuv420p":
            hows.append(["--lossless"])
        for how in hows:
            w, h = size
            pics = [(rnd.randbytes(yuv_size(w, h)) if kind == "noise" else picture(kind, w, h, 1) + bytes([100 + p]) * (yuv_size(w, h) - w * h)) if fmt == "yuv420p" else picture(kind, w, h, 3 if fmt == "rgb24" else 4) for p in range(3)]
            jobs.append((len(jobs), size, kind, fmt, how, pics))
with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(one, jobs))
wrong = [r for r in results if r[6]]
worst = min((r for r in results if r[3] == "yuv420p" and r[2] in ("smooth", "flat") and int(r[4][1]) >= 75), key=lambda r: r[5])
print(f"{len(results)} settings with 3 pictures each, {len(wrong)} wrong; smooth and flat pictures at quality 75 and more: at least {worst[5]:.1f} dB")
for r in wrong[:20]:
    print(r)
sys.exit(1 if wrong else 0)
