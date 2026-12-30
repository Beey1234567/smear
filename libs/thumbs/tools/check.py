#!/usr/bin/env python3
"""Checks times and pictures of bbthumbs against ffprobe and ffmpeg.

    python3 -I check.py BBTHUMBS FILM... [--jobs N]

ffprobe lists all pictures of a film with their times and says which are key frames; ffmpeg gives a checksum of each decoded picture.
For the times that bbthumbs was asked for, the nearest key frame and, with --exact, the last picture that begins at or before the time are
looked up in that list. bbthumbs must tell the same time and save the same picture (planar, before it is made smaller). ffprobe moves
the start of an edit to a picture, and films with negative composition offsets as a whole; docs/mp4.md has the rules. In such films all
times may be off by one constant, which is found by the pictures themselves and printed. Then PNG
files in the size of the film are compared with ffmpeg's rgb24, turned as ffmpeg turns them, and small ones, exact ones, a sheet and JPEG files between 1, 2 and 4 threads.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import random
import subprocess
import tempfile

LIMIT = 0.0000015


def out(*a):
    p = subprocess.run([str(x) for x in a], capture_output=True)
    return p.stdout, p.returncode, p.stderr.decode(errors="replace").strip()


def frames(film):
    text = out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts,duration,key_frame:stream=time_base,pix_fmt,width,height", "-of", "json", film)[0]
    d = json.loads(text)
    s = d["streams"][0]
    n, m = map(int, s["time_base"].split("/"))
    grey = s["pix_fmt"] == "gray"
    raw, _, why = out("ffmpeg", "-v", "error", "-nostdin", "-copyts", "-noautorotate", "-i", film, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "rawvideo", "-")
    w, h = s["width"], s["height"]
    size = w * h if grey else w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2)
    got = [hashlib.md5(raw[i:i + size]).hexdigest() for i in range(0, len(raw), size)]
    f = [(x["pts"] * n / m, x.get("duration", 1) * n / m, x["key_frame"] == 1) for x in d["frames"]]
    if len(got) != len(f):
        raise ValueError("ffmpeg gives %d pictures and ffprobe %d %s" % (len(got), len(f), why))
    return sorted((a + (b,) for a, b in zip(f, got)), key=lambda x: x[0]), w * h if grey else size, n / m


def moved(tool, film, d, list_, size):
    """The list with the times that the edit list gives, and by how much they differ from ffprobe's."""
    mid = list_[len(list_) // 2]
    if sum(x[3] == mid[3] for x in list_) > 1:
        return list_, 0
    end = max(x[0] + x[1] for x in list_) - 0.001
    for g in lines(tool, film, d + "/%03d.yuv", "--at", ",".join("%.6f" % max(min(mid[0] + k * mid[1] / 4, end), 0) for k in range(-12, 13)), "--exact"):
        if hashlib.md5(open(g["file"], "rb").read()[:size]).hexdigest() == mid[3]:
            c = g["time"] - mid[0]
            if abs(c) <= LIMIT:
                return list_, 0
            before = []
            if c > 0:
                # The edit begins inside a picture, which ffprobe leaves out. Without the edit list ffmpeg shows it.
                raw = out("ffmpeg", "-v", "error", "-nostdin", "-ignore_editlist", 1, "-i", film, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "rawvideo", "-")[0]
                all_ = [hashlib.md5(raw[i:i + size]).hexdigest() for i in range(0, len(raw), size)]
                before = [(0, c, False, all_[all_.index(list_[0][3]) - 1])]
            return before + [(max(t + c, 0), n, k, s) for t, n, k, s in list_], c
    raise ValueError("the picture in the middle was not found near its time")


def lines(tool, film, name, *more):
    text, code, why = out(tool, film, *more, "-o", name)
    if code:
        raise ValueError("%s: status %d, %s" % (" ".join(map(str, more)), code, why))
    return [json.loads(x) for x in text.decode().splitlines()]


def check(tool, film):
    list_, size, tick = frames(film)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        list_, shift = moved(tool, film, d, list_, size)
    keys = [x for x in list_ if x[2]]
    # Packets that are marked as key frames and are none: near them the picture at the very time is right.
    marked = out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags", "-of", "csv=p=0", film)[0].decode().split()
    weak = sum("K" in x and "D" not in x for x in marked) > len(keys)
    start, end = list_[0][0], max(x[0] + x[1] for x in list_)
    dice = random.Random(os.path.basename(film))
    some = sorted(dice.uniform(max(start, 0), end - 0.002) for _ in range(6)) + [max(x[0], 0) for x in dice.sample(list_, min(5, len(list_)))] + [max(start, 0)]
    done = 0
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for exact in ([], ["--exact"]):
            for ask in (["--count", 9], ["--every", "%.6f" % ((end - start) / 5.3)], ["--at", ",".join("%.6f" % x for x in some)]):
                got = lines(tool, film, d + "/%03d.yuv", *ask, *exact)
                if ask[0] == "--count":
                    want = [start + (2 * i + 1) * (end - start) / 18 for i in range(9)]
                    # A time counts in units of the film's time scale and is rounded down to one.
                    if any(not -tick - LIMIT - abs(shift) <= a["asked"] - b <= LIMIT + abs(shift) for a, b in zip(got, want)) or len(got) != 9:
                        raise ValueError("--count asks for %s, not %s" % ([a["asked"] for a in got], want))
                for g in got:
                    t = g["asked"]
                    if exact or not keys:
                        # At the edge of two pictures the six digits of the output leave both possible.
                        good = [([x for x in list_ if x[0] <= t + e] or list_[:1])[-1] for e in (-LIMIT, LIMIT)]
                    else:
                        near = min(abs(x[0] - t) for x in keys)
                        good = [x for x in keys if abs(x[0] - t) <= near + LIMIT]
                        if weak:
                            good.append([x for x in list_ if x[0] <= t + LIMIT][-1])
                    sums = hashlib.md5(open(g["file"], "rb").read()[:size]).hexdigest()
                    if not any(abs(x[0] - g["time"]) <= LIMIT for x in good):
                        raise ValueError("%s %s: at %.6f the picture of %.6f is right, not of %.6f" % (ask, exact, t, good[0][0], g["time"]))
                    if not any(x[3] == sums and abs(x[0] - g["time"]) <= LIMIT for x in good):
                        raise ValueError("%s %s: the picture at %.6f differs" % (ask, exact, g["time"]))
                    done += 1
        # The colours and the way it is turned.
        t = keys[len(keys) // 2][0] if keys else list_[0][0]
        lines(tool, film, d + "/full%d.png", "--at", "%.6f" % max(t, 0), "--width", 0, "--plain", "--exact")
        a = out("ffmpeg", "-v", "error", "-i", d + "/full1.png", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")[0]
        k = [x[0] for x in list_].index(t) - (shift > 0)
        b = out("ffmpeg", "-v", "error", "-nostdin", "-copyts", "-i", film, "-map", "0:v:0", "-vf", "select=eq(n\\,%d)" % k, "-frames:v", 1, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")[0]
        note = "" if a == b else " (rgb24: %s)" % ("sizes %d and %d" % (len(a), len(b)) if len(a) != len(b) else "largest difference %d" % max(abs(x - y) for x, y in zip(a, b)))
        # The same bytes for all numbers of threads.
        sums = []
        for n in (1, 2, 4):
            for more in ([], ["--exact"], ["--sheet", "3x3"], ["--quality", 80]):
                name = d + ("/sheet.png" if more[:1] == ["--sheet"] else "/%d.jpg" if more[:1] == ["--quality"] else "/%d.png")
                for f in os.listdir(d):
                    os.remove(d + "/" + f)
                j = lines(tool, film, name, "--count", 9, "--width", 90, "--threads", n, *more)
                sums.append((n, hashlib.md5(repr(j).encode() + b"".join(open(d + "/" + f, "rb").read() for f in sorted(os.listdir(d)))).hexdigest()))
        for i in range(4):
            if len({sums[i][1], sums[i + 4][1], sums[i + 8][1]}) != 1:
                raise ValueError("the output depends on the number of threads")
    return "equal: %d pictures of %d, %d key frames%s%s" % (done, len(list_), len(keys), ", times %+.6f s from ffprobe's" % shift if shift else "", note)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("films", nargs="+")
    a.add_argument("--jobs", type=int, default=os.cpu_count())
    o = a.parse_args()
    bad = 0

    def one(film):
        try:
            return film, check(o.tool, film)
        except (ValueError, KeyError, IndexError) as e:
            return film, "WRONG: %s" % e
    with concurrent.futures.ThreadPoolExecutor(o.jobs) as pool:
        for film, said in pool.map(one, sorted(o.films)):
            bad += said.startswith("WRONG")
            print("%-24s %s" % (os.path.basename(film), said), flush=True)
    print("%d films, %d wrong" % (len(o.films), bad))
    raise SystemExit(bad > 0)


main()
