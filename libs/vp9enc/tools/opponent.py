#!/usr/bin/env python3
"""Looks for the best way to use libvpx-vp9: times variants of its settings in turns and measures size and quality of what they give.

    python3 opponent.py OUT.txt RUNS CRF FFMPEG[,FFMPEG...] NAMES CLIP.y4m...

NAMES as in commands.py. The size at equal quality is a guess from one point: half as many bits are taken for 3 dB of SSIM, which only serves to compare variants of the same speed.
"""
import math
import os
import statistics as st
import subprocess
import sys

from bench import run
from commands import commands
from quality import quality, size_of

path, runs, crf, ffmpegs, names, *clips = sys.argv[1:]
work = "/dev/shm/bbvp9enc-opponent"
os.makedirs(work, exist_ok=True)
with open(path, "a") as f:
    for clip in clips:
        subprocess.run(["cp", clip, work + "/in.y4m"], check=True)
        cases = [(k, n) for k in range(len(ffmpegs.split(","))) for n in names.split(",")]
        got = {c: [] for c in cases}
        for i in range(int(runs) + 1):
            for c in cases:
                r = run(commands("", ffmpegs.split(",")[c[0]], c[1], work + "/in.y4m", crf, work + "/o%d.webm" % cases.index(c), work + "/pass"), work + "/o%d.webm" % cases.index(c))
                if i:
                    got[c].append(r)
        first = None
        for c in cases:
            out = work + "/o%d.webm" % cases.index(c)
            v = quality(ffmpegs.split(",")[0], clip, out, 4)
            n = size_of(out) * 2 ** ((10 * math.log10(1 - v[1])) / 3)
            first = first or n
            w = [r["wall"] for r in got[c]]
            line = "%-14s ffmpeg %d  %-28s %6.2f s (%.2f to %.2f)  processor %6.2f s  %8d bytes  VMAF %.2f  SSIM %.4f  about %+.0f %%" % (
                os.path.basename(clip)[:-4], c[0] + 1, c[1], st.median(w), min(w), max(w), st.median(r["cpu"] for r in got[c]), size_of(out), v[0], v[1], 100 * (n / first - 1))
            print(line, flush=True)
            f.write(line + "\n")
            f.flush()
subprocess.run(["rm", "-r", work])
