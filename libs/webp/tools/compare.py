#!/usr/bin/env python3
"""Compares what bbwebp reads with what libwebp reads.

    python3 -I compare.py BBWEBP OPPONENT ANIM_DUMP WORK_DIR DIR_WITH_WEBP_FILES...

OPPONENT is bench/opponent.c, ANIM_DUMP the program of libwebp. Lossless pictures are compared as RGBA, lossy ones as YUV with
alpha before any conversion of colours; all of these have to be equal. Two things are only measured, because rounding is left open:
the RGB of lossy pictures, and animations as they are seen, colours times alpha.
"""
import glob
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ours, theirs, dump, work, dirs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
files = sorted(f for d in dirs for f in glob.glob(d + "/*.webp"))
kinds = {"yuv": [], "rgba": [], "animation": []}
for f in files:
    d = open(f, "rb").read()
    kinds["animation" if d[12:16] == b"VP8X" and d[20] & 2 else "rgba" if b"VP8L" in (d[12:16], d[30:34]) else "yuv"].append(f)


def body(name):
    """The bytes of a PAM file behind its header."""
    d = open(name, "rb").read()
    return d[d.index(b"ENDHDR\n") + 7:]


def far(a, b):
    """The largest difference between two strings of bytes, and how many differ."""
    n = [abs(x - y) for x, y in zip(a, b) if x != y]
    return (max(n), len(n)) if n else (0, 0)


def seen(d):
    """RGBA as it is seen: colours times alpha. What is hidden under a clear pixel is nobody's business."""
    o = bytearray(d)
    for i in range(0, len(d), 4):
        a = d[i + 3]
        if a != 255:
            for k in range(3):
                o[i + k] = (d[i + k] * a + 127) // 255
    return bytes(o)


def still(kind):
    """Decodes all files of a kind with both and compares them."""
    same, wrong = 0, []
    for part, names in enumerate([kinds[kind][i::2] for i in range(2)]):
        a, b = f"{work}/{kind}{part}a", f"{work}/{kind}{part}b"
        for d in (a, b):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
        # A name may be there in several folders.
        links = []
        for i, f in enumerate(names):
            links.append(f"{b}/{i:04}.webp")
            os.symlink(os.path.abspath(f), links[-1])
        x = subprocess.run([theirs, "list", kind, a], input="\n".join(links) + "\n", text=True, capture_output=True)
        y = subprocess.run([ours, "decode", *links, "--format", "yuv420p" if kind == "yuv" else "rgba", "-o", b], text=True, capture_output=True)
        for i, f in enumerate(names):
            p, q = f"{a}/{i:04}.webp.raw", f"{b}/{i:04}.yuv" if kind == "yuv" else f"{b}/{i:04}.pam"
            left = open(p, "rb").read() if os.path.exists(p) else None
            right = None if not os.path.exists(q) else open(q, "rb").read() if kind == "yuv" else body(q)
            if left is not None and left == right:
                same += 1
            else:
                wrong.append(f"{f}: libwebp {'reads it' if left is not None else 'refuses it'}, bbwebp {'reads it' if right is not None else 'refuses it'}")
        if y.stderr:
            print(y.stderr.strip())
        shutil.rmtree(a)
        shutil.rmtree(b)
    return same, wrong


def colours(f):
    """The RGB of a lossy picture against libwebp's default."""
    d = f"{work}/rgb{os.path.basename(f)}"
    subprocess.run([theirs, "dec", "rgb", "1", d + ".raw", f], check=True)
    subprocess.run([ours, "decode", "--format", "rgb24", "--threads", "1", f, "-o", d + ".pam"], check=True)
    r = far(open(d + ".raw", "rb").read(), body(d + ".pam"))
    size = os.path.getsize(d + ".raw")
    os.remove(d + ".raw")
    os.remove(d + ".pam")
    return (*r, size)


def moving(f):
    """The pictures of an animation as they are shown, against anim_dump."""
    d = f"{work}/an{os.path.basename(f)}"
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run([dump, "-pam", "-folder", d, "-prefix", "t_", f], check=True, capture_output=True)
    subprocess.run([ours, "decode", "--format", "rgba", f, "-o", d + "/%04d.pam", "--start", "0"], check=True)
    a = sorted(glob.glob(d + "/t_*"))
    b = sorted(glob.glob(d + "/[0-9]*.pam"))
    worst = (0, 0)
    for x, y in zip(a, b):
        worst = max(worst, far(seen(body(x)), seen(body(y))))
    shutil.rmtree(d)
    return len(a), len(b), worst


bad = 0
with ThreadPoolExecutor(4) as pool:
    two = {k: pool.submit(still, k) for k in ("yuv", "rgba")}
    rgb = list(pool.map(colours, kinds["yuv"]))
    anim = list(pool.map(moving, kinds["animation"]))
    for k, what in (("yuv", "lossy, YUV and alpha"), ("rgba", "lossless, RGBA")):
        same, wrong = two[k].result()
        bad += len(wrong)
        print(f"{what}: {same} equal, {len(wrong)} different")
        for w in wrong:
            print("  " + w)
print(f"lossy as RGB, {len(rgb)} files: {sum(1 for r in rgb if r[0] == 0)} equal, largest difference {max(r[0] for r in rgb)}, {sum(r[1] for r in rgb)} of {sum(r[2] for r in rgb)} bytes differ")
for f, (n, m, (most, count)) in zip(kinds["animation"], anim):
    print(f"animation {os.path.basename(f)}: {n} and {m} pictures, largest difference {most}, bytes in the worst picture {count}")
    bad += n != m
sys.exit(1 if bad else 0)
