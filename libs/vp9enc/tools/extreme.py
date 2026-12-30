#!/usr/bin/env python3
"""Looks for files that decoders disagree about. The format demands that the way back from coefficients stays within 16 bits; what a decoder does beyond is its own affair, so only pictures
that are as hard as possible show a mistake there.

    python3 extreme.py BBVP9ENC MINUTES DECODER... [--seed N] [--jobs N]

Each DECODER is ffmpeg:PATH, vpxdec:PATH or bbvp9:PATH. Pictures have samples of 0 and 255, or nearly, in noise, stripes, boards, blocks and waves of all sizes, often another one in each picture; qualities
are mostly coarse. All decoders must give the pictures of the encoder.
"""
import argparse
import math
import os
import random
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("minutes", type=float)
a.add_argument("decoders", nargs="+")
a.add_argument("--seed", type=int, default=1)
a.add_argument("--jobs", type=int, default=4)
o = a.parse_args()
lock = threading.Lock()
count, faults = [0], []


def plane(r, w, h):
    kind = r.randrange(9)
    lo, hi = r.choice([(0, 255), (0, 255), (0, 255), (16, 235), (0, 128), (100, 255)])
    pick = bytes([lo, hi])
    if kind == 0:
        d = r.randbytes(w * h)
        return bytes(pick[x & 1] for x in d)
    if kind == 1:
        n = r.randrange(1, 40)
        return bytes(pick[(x // n) & 1] for x in range(w)) * h
    if kind == 2:
        n = r.randrange(1, 40)
        return b"".join(bytes([pick[(y // n) & 1]]) * w for y in range(h))
    if kind == 3:
        n, m = r.randrange(1, 40), r.randrange(1, 40)
        return bytes(pick[((x // n) ^ (y // m)) & 1] for y in range(h) for x in range(w))
    if kind == 4:
        n = r.choice([2, 4, 8, 16, 32])
        t = {}
        return bytes(t.setdefault((x // n, y // n), pick[r.randrange(2)]) for y in range(h) for x in range(w))
    if kind == 5:
        # One wave, as the transforms have them, cut to the limits.
        n = r.choice([4, 8, 16, 32])
        u, v, g = r.randrange(n), r.randrange(n), r.choice([1, 4, 1000])
        cx = [math.cos((2 * (x % n) + 1) * u * math.pi / (2 * n)) for x in range(w)]
        cy = [math.cos((2 * (y % n) + 1) * v * math.pi / (2 * n)) for y in range(h)]
        return bytes(max(0, min(255, int(128 + 127 * g * a * b))) for b in cy for a in cx)
    if kind == 6:
        d = r.randbytes(w * h)
        p = r.randrange(1, 255)
        return bytes(hi if x < p else lo for x in d)
    if kind == 7:
        return r.randbytes(w * h)
    n = r.randrange(3, 60)
    return bytes(pick[((x + y) // n) & 1] for y in range(h) for x in range(w))


def once(seed):
    r = random.Random(seed)
    w, h = r.choice([(64, 64), (96, 64), (128, 72), (72, 130), (40, 40)])
    many = r.randrange(1, 7)
    kinds = [plane(r, w, h) for _ in range(r.randrange(1, 4))]
    chroma = [plane(r, w // 2, h // 2) for _ in range(4)]
    data = b"".join(r.choice(kinds) + r.choice(chroma) + r.choice(chroma) for _ in range(many))
    args = ["--size", "%dx%d" % (w, h), "--fps", "25", "--quality", str(r.choice([r.randrange(1, 64), r.randrange(30, 64)])), "--speed", str(r.randrange(10)), "--threads", "1"]
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        with open(d + "/in", "wb") as f:
            f.write(data)
        subprocess.run([o.tool, *args, d + "/in", "-o", d + "/o.ivf", "--recon", d + "/own"], check=True)
        with open(d + "/own", "rb") as f:
            own = f.read()
        bad = []
        for x in o.decoders:
            kind, path = x.split(":", 1)
            c = {"ffmpeg": [path, "-v", "error", "-nostdin", "-threads", "1", "-i", d + "/o.ivf", "-fps_mode", "passthrough", "-f", "rawvideo", "-y", d + "/x"], "vpxdec": [path, "--i420", "-o", d + "/x", d + "/o.ivf"], "bbvp9": [path, "decode", d + "/o.ivf", "--threads", "1", "-o", d + "/x"]}[kind]
            subprocess.run(c, capture_output=True)
            with open(d + "/x", "rb") as f:
                if f.read() != own:
                    bad.append(x)
        with lock:
            count[0] += 1
            if bad:
                faults.append(seed)
                if len(faults) < 20:
                    print("seed %d: %s | %s" % (seed, " ".join(args), " ".join(bad)), flush=True)


def worker(k):
    n = 0
    while time.time() < end:
        once(o.seed * 1000000007 + k * 100000007 + n)
        n += 1


end = time.time() + o.minutes * 60
with ThreadPoolExecutor(o.jobs) as pool:
    list(pool.map(worker, range(o.jobs)))
print("%d files, %d of them differ somewhere" % (count[0], len(faults)))
