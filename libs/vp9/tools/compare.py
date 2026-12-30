#!/usr/bin/env python3
"""Compares every picture of bbvp9 with those of another decoder.

    python3 -I compare.py BBVP9 FILE... [--against ffmpeg|libvpx] [--threads N,N] [--jobs N] [--frames N] > compare.tsv

A file with 10bit or 12bit in its name has that many bits. Both programs run at the same time and write to pipes, so the length of a film does not matter. One line is printed for each file: name, result, bytes.
"""
import argparse
import concurrent.futures as cf
import os
import re
import subprocess

BLOCK = 1 << 20


def other(kind, path, frames):
    if kind == "libvpx":
        return ["vpxdec", "--codec=vp9", "--rawvideo", "-t", "2", "--row-mt=1"] + (["--limit=%d" % frames] if frames else []) + ["-o", "-", path]
    bits = re.search(r"1[02]bit", os.path.basename(path))
    form = "yuv420p%sle" % bits.group()[:2] if bits else "yuv420p"
    return ["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-i", path, "-map", "0:v:0"] + (["-frames:v", str(frames)] if frames else []) + ["-fps_mode", "passthrough", "-pix_fmt", form, "-f", "rawvideo", "-"]


def check(tool, path, threads, kind, frames):
    mine = [subprocess.Popen([tool, "decode", path, "--threads", str(t)] + (["--frames", str(frames)] if frames else []) + ["-o", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for t in threads]
    theirs = subprocess.Popen(other(kind, path, frames), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    total, result = 0, "equal"
    while result == "equal":
        want = theirs.stdout.read(BLOCK)
        got = [p.stdout.read(BLOCK) for p in mine]
        for t, g in zip(threads, got):
            if g != want:
                at = next((i for i, (a, b) in enumerate(zip(g, want)) if a != b), min(len(g), len(want)))
                result = "DIFFERENT with %d threads from byte %d on" % (t, total + at)
                break
        total += len(want)
        if not want:
            break
    for p in mine + [theirs]:
        if result != "equal":
            p.kill()
        p.stdout.close()
    notes = [p.stderr.read().decode().strip() for p in mine]
    for p in mine + [theirs]:
        p.wait()
    if result == "equal" and total == 0:
        result = "nothing"
    return os.path.basename(path), result, total, "; ".join(sorted(set(n for n in notes if n)))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("files", nargs="+")
    a.add_argument("--against", default="libvpx", choices=["ffmpeg", "libvpx"])
    a.add_argument("--threads", default="4")
    a.add_argument("--jobs", type=int, default=2)
    a.add_argument("--frames", type=int, default=0)
    o = a.parse_args()
    threads = [int(t) for t in o.threads.split(",")]
    count = {}
    with cf.ThreadPoolExecutor(o.jobs) as pool:
        for r in pool.map(lambda f: check(o.tool, f, threads, o.against, o.frames), sorted(o.files, key=lambda f: -os.path.getsize(f))):
            print("\t".join(map(str, r)), flush=True)
            k = r[1].split()[0]
            count[k] = count.get(k, 0) + 1
    print("# against %s, threads %s: %s" % (o.against, o.threads, ", ".join("%d %s" % (v, k) for k, v in sorted(count.items()))))


main()
