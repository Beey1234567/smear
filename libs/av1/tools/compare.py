#!/usr/bin/env python3
"""Compares the pictures of bbav1 with those of another decoder, or with the public sums of libaom's test vectors.

    python3 -I compare.py BBAV1 [--threads 1,2,4] [--by aomdec|dav1d|ffmpeg] [--jobs N] FILE...

For a file with FILE.md5 beside it, which has the MD5 sum of each picture (as `aomdec --i420 --md5` of single pictures gives it), those sums are
used. Otherwise both programs write raw pictures, which have to be the same byte for byte. Prints one line for each file: equal, refused
with the reason, wrong with the first byte that differs, or not compared because the other program failed. The exit status is 1 when something
is wrong or not compared.
"""
import argparse
import concurrent.futures
import hashlib
import os
import re
import subprocess
import tempfile


def reference(tool, path, out):
    if tool == "aomdec":
        cmd = ["aomdec", "--rawvideo", "-o", out, path] + (["--annexb"] if "annexb" in path else [])
    elif tool == "dav1d":
        cmd = ["dav1d", "-q", "-i", path, "--muxer", "yuv", "-o", out]
    else:
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-c:v", "libdav1d", "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "rawvideo", "-y", out]
    return subprocess.run(cmd, capture_output=True, text=True)


def frame_size(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    return tuple(int(x) for x in p.stdout.strip().split(",")[:2])


def sums(path):
    """Pairs of the bytes of a picture and its sum."""
    r = []
    for line in open(path):
        m = re.match(r"([0-9a-f]{32})\s+\S*?-(\d+)x(\d+)-\d+\.i420", line)
        if not m:
            return None
        w, h = int(m.group(2)), int(m.group(3))
        r.append((w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2), m.group(1)))
    return r


def check(job):
    tool, path, threads, by = job
    name = os.path.basename(path)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        mine, other = os.path.join(d, "mine"), os.path.join(d, "other")
        lines, first = [], None
        for t in threads:
            p = subprocess.run([tool, "decode", path, "--threads", t, "-o", mine], capture_output=True, text=True, timeout=600)
            said = p.stderr.strip().replace("\n", " ")
            whole = hashlib.md5(open(mine, "rb").read()).hexdigest() if os.path.exists(mine) else ""
            if first is None:
                first = (p.returncode, said, whole)
            elif first != (p.returncode, said, whole):
                return name, "WRONG", "%s threads give something else than %s: %s" % (t, threads[0], said)
        code, said, _ = first
        if code not in (0, 1):
            return name, "WRONG", "ended with status %d: %s" % (code, said[-200:])
        size = os.path.getsize(mine) if os.path.exists(mine) else 0
        if code and size == 0:
            return name, "refused", said
        want = sums(path + ".md5") if os.path.exists(path + ".md5") else None
        if want:
            with open(mine, "rb") as f:
                # Pictures with more than 8 bits have two bytes for each sample.
                total = sum(n for n, _ in want)
                by = 2 if size == 2 * total else 1
                for i, (n, sum_) in enumerate(want):
                    if hashlib.md5(f.read(n * by)).hexdigest() != sum_:
                        return name, "WRONG", "picture %d differs (%d of %d bytes) %s" % (i, size, total * by, said)
                if f.read(1):
                    return name, "WRONG", "more than %d pictures" % len(want)
            return name, "equal", "%d pictures, public sums" % len(want)
        p = reference(by, path, other)
        if p.returncode or not os.path.exists(other):
            # Also when there was no room for its output.
            return name, "not compared", "%s failed: %s" % (by, p.stderr.strip()[-200:])
        if size * 2 == os.path.getsize(other) * 3:
            # Video without colour: the others write only luma, and bbav1 planes of grey besides.
            wide, high = frame_size(path)
            a, b = open(mine, "rb").read(), open(other, "rb").read()
            n = wide * high * (2 if "ten" in name or "b10" in name else 1)
            grey = (b"\x00\x02" if n > wide * high else b"\x80") * (wide * high // 2)
            same = all(a[i * n * 3 // 2:(i + 1) * n * 3 // 2] == b[i * n:(i + 1) * n] + grey for i in range(len(b) // n))
            return name, "equal" if same else "WRONG", "%d bytes, %s, no colour" % (size, by)
        with open(mine, "rb") as f, open(other, "rb") as g:
            at = 0
            while True:
                a, b = f.read(1 << 20), g.read(1 << 20)
                if a != b:
                    k = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
                    return name, "WRONG", "byte %d of %d and %d differs from %s; %s" % (at + k, size, os.path.getsize(other), by, said)
                if not a:
                    break
                at += len(a)
        return name, "equal", "%d bytes, %s" % (size, by) + (" (" + said + ")" if said else "")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("files", nargs="+")
    a.add_argument("--threads", default="1")
    a.add_argument("--by", default="aomdec")
    a.add_argument("--jobs", type=int, default=4)
    a.add_argument("--quiet", action="store_true", help="only what is not equal, and the count")
    o = a.parse_args()
    count = {}
    with concurrent.futures.ThreadPoolExecutor(o.jobs) as e:
        for name, what, why in e.map(check, [(o.tool, f, o.threads.split(","), o.by) for f in o.files]):
            count[what] = count.get(what, 0) + 1
            if not o.quiet or what != "equal":
                print("%s\t%s\t%s" % (name, what, why), flush=True)
    print(", ".join("%d %s" % (n, k) for k, n in sorted(count.items())))
    raise SystemExit(1 if "WRONG" in count or "not compared" in count else 0)


main()
