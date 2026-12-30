#!/usr/bin/env python3
"""Like check.py for long films, of which only the chosen pictures are decoded.

    python3 -I check_films.py BBTHUMBS FILM... [--count N]

The key frames and their times come from ffprobe's list of packets. Every picture of bbthumbs, in the size of the film and planar, is
compared with the one that ffmpeg decodes for that time; with --exact this is the last picture at or before the time.
"""
import argparse
import concurrent.futures
import json
import os
import subprocess
import tempfile


def out(*a):
    return subprocess.run([str(x) for x in a], capture_output=True, check=True).stdout


def check(tool, film, count, o):
    packets = [x.split(",") for x in out("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", film).decode().split()]
    shown = sorted(float(p[0]) for p in packets if "D" not in p[1])
    keys = [float(p[0]) for p in packets if "K" in p[1] and "D" not in p[1]]
    same = 0
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        for exact in ([], ["--exact"]):
            for line in out(tool, film, "--count", count, *exact, "-o", d + "/%d.yuv").decode().splitlines():
                g = json.loads(line)
                t = g["asked"]
                if exact:
                    right = [x for x in shown if x <= t + 0.0000015][-1:]
                else:
                    near = min(abs(k - t) for k in keys)
                    right = [k for k in keys if abs(k - t) <= near + 0.0000015]
                if not any(abs(x - g["time"]) < 0.0000015 for x in right):
                    return "WRONG: at %s the picture of %s is right, not of %s" % (t, right, g["time"])
                # ffmpeg seeks by decoding times and can miss a picture that is asked for directly. So it begins some seconds before, and
                # the picture is found by its own time.
                begin = max(g["time"] - o.before, 0)
                want = out("ffmpeg", "-v", "error", "-nostdin", "-threads", 4, "-copyts", "-ss", "%.6f" % begin, "-i", film, "-map", "0:v:0", "-vf", "select='gte(t,%.6f)'" % (g["time"] - 0.002), "-fps_mode", "passthrough", "-frames:v", 1, "-f", "rawvideo", "-")
                with open(g["file"], "rb") as f:
                    if f.read() != want:
                        return "WRONG: the picture at %s differs %s" % (g["time"], exact)
                os.remove(g["file"])
                same += 1
    return "equal: %d pictures; the film has %d key frames in %d pictures" % (same, len(keys), len(shown))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("films", nargs="+")
    a.add_argument("--count", type=int, default=20)
    a.add_argument("--before", type=float, default=2, help="seconds")
    o = a.parse_args()
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for film, said in zip(o.films, pool.map(lambda f: check(o.tool, f, o.count, o), o.films)):
            bad += said.startswith("WRONG")
            print("%-22s %s" % (os.path.basename(film), said), flush=True)
    raise SystemExit(bad > 0)


main()
