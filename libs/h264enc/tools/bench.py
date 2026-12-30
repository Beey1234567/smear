#!/usr/bin/env python3
"""Times bbh264enc against ffmpeg: whole programs, from raw pictures in memory to a file in memory.

    python3 bench.py BBH264ENC OUT.json CLIP.y4m... [--runs N] [--cases NAME,NAME] [--ffmpeg PATH] [--frames N] [--quality Q]

Each clip is made longer by repeating it until it has at least --frames pictures (360, or 96 for 4K), so that starting a program counts little.
It lies in /dev/shm, and so does every new file; the old one is removed before each run. All cases of a clip take turns, once for warming up and then
N times (10). The table gives the median with the range, processor time, and the most memory. Nothing else may run on the machine.
"""
import argparse
import json
import os
import platform
import re
import shutil
import statistics as st
import subprocess
import time

WORK = "/dev/shm/bbh264enc-bench"


def x264(preset, threads=None, *more, qp=False):
    def command(o, clip, out):
        return [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libx264", "-preset", preset] + (["-qp", str(o.qp)] if qp else ["-crf", str(o.crf)]) + (["-threads", str(threads)] if threads else []) + list(more) + ["-y", out]
    return command


def own(threads):
    return lambda o, clip, out: [o.tool, clip, "--quality", str(o.quality), "--threads", str(threads), "-o", out]


CASES = {
    "bb": own(4), "bb 1 thread": own(1), "bb 2 threads": own(2),
    "ultrafast": x264("ultrafast"), "ultrafast 1 thread": x264("ultrafast", 1), "ultrafast 4 threads": x264("ultrafast", 4),
    "ultrafast 6 threads": x264("ultrafast", 6), "ultrafast 8 threads": x264("ultrafast", 8),
    "ultrafast fastdecode": x264("ultrafast", None, "-tune", "fastdecode"),
    "ultrafast qp": x264("ultrafast", qp=True), "ultrafast qp 4 threads": x264("ultrafast", 4, qp=True), "ultrafast qp 5 threads": x264("ultrafast", 5, qp=True),
    "ultrafast qp 6 threads": x264("ultrafast", 6, qp=True), "ultrafast qp 1 thread": x264("ultrafast", 1, qp=True),
    "ultrafast qp plain": x264("ultrafast", None, "-x264-params", "rc-lookahead=0:sync-lookahead=0", "-tune", "fastdecode", qp=True),
    "superfast": x264("superfast"), "superfast 1 thread": x264("superfast", 1), "veryfast": x264("veryfast"), "veryfast 1 thread": x264("veryfast", 1),
    "openh264": lambda o, clip, out: [o.ffmpeg, "-v", "error", "-nostdin", "-i", clip, "-c:v", "libopenh264", "-b:v", "12M", "-threads", "4", "-y", out],
}


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def run(command, out):
    if os.path.exists(out):
        os.remove(out)
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(command, stdin=subprocess.DEVNULL)
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if status:
        raise SystemExit("failed: " + " ".join(command))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "rss_mb": use.ru_maxrss / 1024, "bytes": os.path.getsize(out), "steal": steal() - taken}


def longer(source, target, least):
    """Repeats a Y4M clip; returns how many pictures the result has."""
    with open(source, "rb") as f, open(target, "wb") as o:
        head = f.readline()
        w, h = (int(re.search(rb" %s(\d+)" % k, head)[1]) for k in (b"W", b"H"))
        o.write(head)
        size = w * h * 3 // 2 + 6
        count = (os.path.getsize(source) - len(head)) // size
        least = least or (96 if w * h > 4000000 else 360)
        done = 0
        while done < least:
            f.seek(len(head))
            for _ in range(count):
                o.write(f.read(size))
            done += count
    return done


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("clips", nargs="+")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--cases", default="ultrafast,bb")
    a.add_argument("--ffmpeg", default="ffmpeg")
    a.add_argument("--frames", type=int, default=0)
    a.add_argument("--quality", type=int, default=28)
    a.add_argument("--crf", type=int, default=23)
    a.add_argument("--qp", type=int, default=26)
    o = a.parse_args()
    names = o.cases.split(",")
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    clip = WORK + "/in.y4m"
    result = {"clips": {}}
    if os.path.exists(o.result):
        with open(o.result) as f:
            result = json.load(f)
    version = subprocess.run([o.ffmpeg, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    result.update({"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": version, "runs": o.runs, "quality": o.quality, "crf": o.crf, "qp": o.qp})
    for path in o.clips:
        name = os.path.basename(path).replace(".y4m", "")
        frames = longer(path, clip, o.frames)
        got = {n: [] for n in names}
        for i in range(o.runs + 1):
            for n in names:
                r = run(CASES[n](o, clip, WORK + "/out.mp4"), WORK + "/out.mp4")
                if i:
                    got[n].append(r)
        entry = {"frames": frames}
        line = "%-14s" % name
        for n in names:
            walls = [r["wall"] for r in got[n]]
            command = " ".join(CASES[n](o, "IN.y4m", "OUT.mp4")).replace(o.tool, "bbh264enc").replace(o.ffmpeg, "ffmpeg")
            e = {"command": command, "median": st.median(walls), "min": min(walls), "max": max(walls), "cpu": st.median(r["cpu"] for r in got[n]), "rss_mb": max(r["rss_mb"] for r in got[n]), "bytes": got[n][0]["bytes"], "runs": got[n]}
            entry[n] = e
            line += "  | %s %.3f s (%.3f to %.3f) cpu %.2f, %d MB, %.1f MB file" % (n, e["median"], e["min"], e["max"], e["cpu"], e["rss_mb"], e["bytes"] / 1e6)
        for n in names[:-1]:
            line += "  | %s takes %.2f times as long as %s" % (n, entry[n]["median"] / entry[names[-1]]["median"], names[-1])
        print(line, flush=True)
        result["clips"].setdefault(name, {}).update(entry)
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    shutil.rmtree(WORK)


main()
