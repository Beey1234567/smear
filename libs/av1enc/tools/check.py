#!/usr/bin/env python3
"""Checks that files of bbav1enc are valid and decode to the very pictures that the encoder keeps.

    python3 -I check.py BBAV1ENC BBAV1 FFMPEG OUT.json [CLIP.y4m...] [--count N] [--seed S] [--from I] [--jobs N]

Each combination takes a size, a content, a length and options by chance from a seed. The content is made here (noise, flat areas, gradients, moving squares, text-like
strokes, cuts), or is a piece of a clip at a random place. The file is decoded by dav1d and by libaom inside ffmpeg and by our own decoder; all samples of all pictures must
be equal to what --recon has written. The same with 1, 2 and 4 threads, and from a pipe, must give the same file byte for byte.
"""
import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

SIZES = [(16, 16), (16, 64), (64, 16), (18, 34), (30, 22), (64, 64), (66, 66), (72, 40), (98, 130), (128, 128), (130, 98), (176, 144), (190, 194), (256, 64), (322, 182), (352, 288),
         (426, 240), (640, 360), (854, 480), (1280, 720), (1472, 64), (1474, 80), (1920, 1080), (2306, 70), (4096, 128), (64, 2304), (34, 4096)]


def made(kind, w, h, n, r):
    """Pictures as planar bytes."""
    g = np.random.default_rng(r.randrange(1 << 32))
    y, x = np.mgrid[0:h, 0:w]
    cy, cx = np.mgrid[0:h // 2, 0:w // 2]
    dy, dx = r.uniform(-9, 9), r.uniform(-9, 9)
    still = g.integers(0, 256, (h + 64, w + 64), dtype=np.uint8)
    boxes = [(r.randrange(w), r.randrange(h), r.randrange(4, 80), r.randrange(4, 80), r.uniform(-12, 12), r.uniform(-12, 12), r.randrange(256), r.randrange(256)) for _ in range(12)]
    for i in range(n):
        u, v = np.full((h // 2, w // 2), 128, np.uint8), np.full((h // 2, w // 2), 128, np.uint8)
        if kind == "noise":
            l = g.integers(0, 256, (h, w), dtype=np.uint8)
            u, v = g.integers(0, 256, u.shape, dtype=np.uint8), g.integers(0, 256, v.shape, dtype=np.uint8)
        elif kind == "extremes":
            l = (g.integers(0, 2, (h, w)) * 255).astype(np.uint8)
            u, v = (g.integers(0, 2, u.shape) * 255).astype(np.uint8), (g.integers(0, 2, v.shape) * 255).astype(np.uint8)
        elif kind == "flat":
            l = np.full((h, w), (i * 3) % 256, np.uint8)
        elif kind == "gradient":
            l = ((x * 0.7 + y * 0.4 + i * dx) % 256).astype(np.uint8)
            u = ((cx + cy + i * 2) % 256).astype(np.uint8)
        elif kind == "pan":
            a, b = int(i * dy) % 64, int(i * dx) % 64
            l = still[a:a + h, b:b + w]
        elif kind == "waves":
            l = (128 + 100 * np.sin((x + i * dx) / 7.3) * np.cos((y + i * dy) / 11.1)).astype(np.uint8)
            v = (128 + 90 * np.sin((cx + cy + i) / 9.0)).astype(np.uint8)
        else:  # boxes, strokes, cuts
            shown = boxes if kind != "cuts" else [boxes[(i // 3 + k) % 12] for k in range(5)]
            l = np.full((h, w), 235 if kind == "strokes" else 40 + (i // 3 * 70 if kind == "cuts" else 0) % 200, np.uint8)
            for bx, by, bw, bh, mx, my, c, d in shown:
                px, py = int(bx + i * mx) % w, int(by + i * my) % h
                if kind == "strokes":
                    bw, bh, c = (2, bh, 16) if c & 1 else (bw, 1, 16)
                l[py:py + bh, px:px + bw] = c
                u[py // 2:(py + bh) // 2, px // 2:(px + bw) // 2] = d
        yield l.tobytes() + u.tobytes() + v.tobytes()


KINDS = ["noise", "extremes", "flat", "gradient", "pan", "waves", "boxes", "strokes", "cuts"]


def piece(clip, w, h, n, r):
    with open(clip, "rb") as f:
        head = f.readline().decode("latin-1")
        cw, ch = int(re.search(r" W(\d+)", head)[1]), int(re.search(r" H(\d+)", head)[1])
        size, at = cw * ch * 3 // 2 + 6, f.tell()
        count = (os.path.getsize(clip) - at) // size
        w, h = min(w, cw), min(h, ch)
        x, y, first = r.randrange((cw - w) // 2 + 1) * 2, r.randrange((ch - h) // 2 + 1) * 2, r.randrange(max(count - n, 0) + 1)
        out = []
        for i in range(first, min(first + n, count)):
            f.seek(at + i * size + 6)
            d = np.frombuffer(f.read(size - 6), np.uint8)
            l = d[:cw * ch].reshape(ch, cw)[y:y + h, x:x + w]
            c = d[cw * ch:].reshape(2, ch // 2, cw // 2)[:, y // 2:(y + h) // 2, x // 2:(x + w) // 2]
            out.append(l.tobytes() + c.tobytes())
    return w, h, out


def digest(command, **more):
    p = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300, **more)
    return hashlib.md5(p.stdout).hexdigest() if p.returncode == 0 else "failed: " + p.stderr.decode("utf-8", "replace")[-300:]


def one(o, i):
    r = random.Random("%s %d" % (o.seed, i))
    w, h = SIZES[i % len(SIZES)]
    large = w * h > 500_000
    n = r.choice([1, 2, 3, 5, 9, 17] if large else [1, 2, 3, 7, 16, 17, 18, 33, 40, 70])
    if o.clips and r.random() < 0.6:
        what = r.choice(o.clips)
        w, h, pictures = piece(what, w, h, n, r)
        what = os.path.basename(what)
    else:
        what = r.choice(KINDS)
        pictures = list(made(what, w, h, n, r))
    more = ["--quality", str(r.choice([1, 2, 10, 30, 60, 90, 120, 140, 165, 200, 240, 255])), "--speed", str(r.choice([1, 2])), "--gop", str(r.choice([1, 2, 7, 16, 30, 240])),
            "--group", str(r.choice([1, 2, 4, 8, 16, 16, 16, 32]))]
    if r.random() < 0.2:
        more.append("--full-range")
    end = r.choice([".ivf", ".mp4"])
    row = {"i": i, "size": "%dx%d" % (w, h), "content": what, "pictures": len(pictures), "options": " ".join(more), "file": end}
    with tempfile.TemporaryDirectory(prefix="bbcheck-", dir="/dev/shm") as d:
        y4m = "%s/in.y4m" % d
        with open(y4m, "wb") as f:
            f.write(b"YUV4MPEG2 W%d H%d F30:1 Ip A1:1 C420jpeg\n" % (w, h))
            for p in pictures:
                f.write(b"FRAME\n" + p)
        wrong = []
        files = []
        for t in (1, 2, 4):
            out = "%s/%d%s" % (d, t, end)
            p = subprocess.run([o.tool, y4m, "--threads", str(t), "--recon", "%s/%d.yuv" % (d, t), "-o", out] + more, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600)
            if p.returncode:
                wrong.append("the encoder failed with %d threads: %d %s" % (t, p.returncode, p.stderr.decode()[-200:]))
                return dict(row, wrong=wrong)
            files.append(open(out, "rb").read())
        if files[1] != files[0] or files[2] != files[0]:
            wrong.append("the files with 1, 2 and 4 threads differ")
        with open(y4m, "rb") as f:
            p = subprocess.run([o.tool, "-", "--threads", "3", "-o", d + "/pipe" + end] + more, stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=600)
        if p.returncode or open(d + "/pipe" + end, "rb").read() != files[0]:
            wrong.append("the file from a pipe differs")
        row["bytes"] = len(files[0])
        raw = open(d + "/1.yuv", "rb").read()
        if len(raw) != len(pictures) * w * h * 3 // 2:
            wrong.append("the encoder kept %d bytes of pictures" % len(raw))
        want = hashlib.md5(raw).hexdigest()
        a = np.frombuffer(raw, np.uint8).astype(np.int32) - np.frombuffer(b"".join(pictures), np.uint8)
        row["psnr"] = round(float(10 * np.log10(65025 / max(float(np.mean(a * a)), 1e-4))), 2)
        for name in ("libdav1d", "libaom-av1"):
            got = digest([o.ffmpeg, "-v", "error", "-nostdin", "-threads", "2", "-c:v", name, "-i", d + "/1" + end, "-fps_mode", "passthrough", "-f", "rawvideo", "-"])
            if got != want:
                wrong.append("%s: %s" % (name, got))
        got = digest([o.own, "decode", d + "/1" + end, "-o", "-"])
        if got != want:
            wrong.append("bbav1: " + got)
    return dict(row, wrong=wrong)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("own")
    a.add_argument("ffmpeg")
    a.add_argument("result")
    a.add_argument("clips", nargs="*")
    a.add_argument("--count", type=int, default=216)
    a.add_argument("--from", type=int, default=0, dest="start")
    a.add_argument("--seed", default="1")
    a.add_argument("--jobs", type=int, default=2)
    o = a.parse_intermixed_args()
    begun = time.time()
    with ThreadPoolExecutor(o.jobs) as pool:
        rows = list(pool.map(lambda i: one(o, i), range(o.start, o.start + o.count)))
    bad = [r for r in rows if r["wrong"]]
    old = json.load(open(o.result))["rows"] if os.path.exists(o.result) and o.start else []
    with open(o.result, "w") as f:
        json.dump({"seed": o.seed, "rows": old + rows}, f, indent=0)
    for r in bad:
        print(r)
    print("%d combinations, %d wrong, %.0f s" % (len(rows), len(bad), time.time() - begun))


main()
