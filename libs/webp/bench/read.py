#!/usr/bin/env python3
"""Compares the time for reading files with that of libwebp. There is no mark for it.

    python3 -I read.py BBWEBP OPPONENT RAW_DIR CLIP...

Ten pictures of each clip, written by libwebp (-m 4 at quality 75, and -z 2), everything in memory; one run to warm up and ten that
count, taking turns; with 1 and 4 threads.
"""
import glob
import os
import shutil
import statistics
import subprocess
import sys
import time

bb, op, raw, clips = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
W = "/dev/shm/webp-read"
SIZES = {"steel": "1920x800", "steel2": "1920x800", "sintel": "1920x818"}
print("| clip | kind | threads | bbwebp | libwebp | libwebp's time / bbwebp's |\n|---|---|---|---|---|---|")
for clip in clips:
    size = SIZES.get(clip, "1920x1080")
    w, h = map(int, size.split("x"))
    for kind, ext, n, fmt, how, back, own in (("lossy", "yuv", w * h * 3 // 2, "yuv420p", "m=4,q=75", "yuv", "yuv420p"), ("lossless", "rgb", w * h * 3, "rgb24", "z=2", "rgb", "rgb24")):
        shutil.rmtree(W, ignore_errors=True)
        os.makedirs(W + "/in")
        with open(f"{raw}/{clip}.{ext}", "rb") as f, open(W + "/raw", "wb") as o:
            o.write(f.read(n * 10))
        subprocess.run([op, "enc", size, fmt, "4", how, W + "/raw", W + "/in"], check=True, stdout=subprocess.DEVNULL)
        files = sorted(glob.glob(W + "/in/*.webp"))
        for t in (1, 4):
            sides = ([bb, "decode", "--threads", str(t), "--format", own, "-o", W + "/out", *files], [op, "dec", back, str(t), W + "/out/all", *files])
            runs = ([], [])
            for k in range(11):
                for cmd, r in zip(sides, runs):
                    shutil.rmtree(W + "/out", ignore_errors=True)
                    os.mkdir(W + "/out")
                    s = time.perf_counter()
                    subprocess.run(cmd, check=True)
                    r.append((time.perf_counter() - s) * 1000 / len(files))
            a, b = (r[1:] for r in runs)
            show = lambda r: f"{statistics.median(r):.2f} ({min(r):.2f} to {max(r):.2f})"
            print(f"| {clip} | {kind} | {t} | {show(a)} | {show(b)} | {statistics.median(b) / statistics.median(a):.2f} |", flush=True)
shutil.rmtree(W)
