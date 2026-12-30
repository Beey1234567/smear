#!/usr/bin/env python3
"""Decodes test vectors of libvpx and compares every picture with the sums that come with them.

    python3 -I conformance.py BBVP9 DIR [--threads N] [--jobs N] [--only PATTERN] [--skip PATTERN] > conformance.tsv

DIR has the files vp9*.webm and vp9*.ivf with their .md5 files, from https://storage.googleapis.com/downloads.webmproject.org/test_data/libvpx/
(names and sums of the files: test/test-data.sha1 in libvpx). A line of an .md5 file has the sum of one picture and its size. One line is
printed for each vector: name, result, pictures, message.
"""
import argparse
import concurrent.futures as cf
import hashlib
import os
import re
import subprocess
import threading


# Sums without a size, or with a wrong one: the size that ffprobe reports for the video.
SIZES = {"vp90-2-19-skip.webm": (208, 144), "vp90-2-19-skip-01.webm": (208, 144), "vp90-2-15-segkey_adpq.webm": (852, 480)}
# Vectors with other samples than 4:2:0. They have to be refused.
FOREIGN = re.compile(r"yuv4(22|40|44)")


def expected(path):
    """The sum, width and height of each picture."""
    out = []
    size = SIZES.get(os.path.basename(path)[:-4])
    for line in open(path):
        if size:
            out.append((line.split()[0],) + size)
            continue
        m = re.match(r"([0-9a-f]{32})\s+\S*?-(\d+)x(\d+)-\d+\.i420", line)
        if not m:
            return None
        out.append((m.group(1), int(m.group(2)), int(m.group(3))))
    return out


def check(tool, path, threads, limit):
    name = os.path.basename(path)
    if FOREIGN.search(name):
        p = subprocess.run([tool, "decode", path, "--threads", str(threads), "-o", "-"], capture_output=True)
        right = p.returncode == 1 and not p.stdout
        return name, "refused" if right else "NOT REFUSED", 0, p.stderr.decode().strip()
    want = expected(path + ".md5")
    if want is None:
        return name, "no sums", 0, ""
    p = subprocess.Popen([tool, "decode", path, "--threads", str(threads), "-o", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # No vector may take longer than this; a decoder that hangs is stopped.
    clock = threading.Timer(limit, p.kill)
    clock.start()
    wrong, count = None, 0
    for md5, w, h in want:
        n = w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2)
        d = p.stdout.read(n)
        if not d:
            break
        if hashlib.md5(d).hexdigest() != md5 and wrong is None:
            wrong = count
        count += 1
    more = p.stdout.read(1)
    p.stdout.close()
    message = p.stderr.read().decode().strip().replace("\n", "; ")
    status = p.wait()
    clock.cancel()
    if wrong is not None:
        return name, "WRONG", count, "picture %d of %d differs; %s" % (wrong, len(want), message)
    if status == 0 and count == len(want) and not more:
        return name, "equal", count, message
    if status == 1 and count == 0:
        return name, "refused", 0, message
    return name, "INCOMPLETE", count, "%d expected, status %d%s; %s" % (len(want), status, ", too many" if more else "", message)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("dir")
    a.add_argument("--threads", type=int, default=1)
    a.add_argument("--jobs", type=int, default=4)
    a.add_argument("--limit", type=float, default=60, help="seconds for one vector; the whole films need more")
    a.add_argument("--only", default=".")
    a.add_argument("--skip", default="^$")
    o = a.parse_args()
    names = sorted(f for f in os.listdir(o.dir) if re.match(r"vp9\d-.*\.(webm|ivf)$", f) and re.search(o.only, f) and not re.search(o.skip, f) and os.path.exists(os.path.join(o.dir, f + ".md5")))
    # The largest first, so that none is left alone at the end.
    names.sort(key=lambda f: -os.path.getsize(os.path.join(o.dir, f)))
    total = {}
    with cf.ThreadPoolExecutor(o.jobs) as pool:
        for r in pool.map(lambda f: check(o.tool, os.path.join(o.dir, f), o.threads, o.limit), names):
            print("\t".join(map(str, r)), flush=True)
            total[r[1]] = total.get(r[1], 0) + 1
    print("# " + ", ".join("%d %s" % (v, k) for k, v in sorted(total.items())))


main()
