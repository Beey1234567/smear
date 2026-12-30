#!/usr/bin/env python3
"""Finds, for each clip, how ffmpeg has to be asked for a file as large as that of bbconvert, and the VMAF of both. Nothing is timed here.

    python3 -I match.py BBCONVERT FFMPEG OUT.json CLIP... [--quality Q] [--smoothing noref|default|all]

x264 `ultrafast` with a constant QP is the fastest way to use it. For each of some of ffmpeg's scalers (bicubic comes closest in
quality, area is among the quickest) the two QPs are looked for whose files lie on both sides of
ours; the VMAF at our size is worked out between them, by the logarithm of the size. The QP with the nearest size is the one to be timed. Results are made
as large as the input again (bicubic) and compared with it; every fifth picture counts. Clips over 1200 lines become 1080 lines high, others 720.
"""
import argparse
import json
import math
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("ffmpeg")
a.add_argument("result")
a.add_argument("clips", nargs="+")
a.add_argument("--quality", default="28")
a.add_argument("--smoothing", default="noref")
a.add_argument("--jobs", type=int, default=2)
a.add_argument("--scalers", default="bicubic,area")
o = a.parse_args()
SCALERS = o.scalers.split(",")


def vmaf(path, clip, size):
    with tempfile.NamedTemporaryFile(suffix=".json") as log:
        graph = "[0:v]settb=1/25,setpts=N,scale=%d:%d:flags=bicubic[a];[1:v]settb=1/25,setpts=N[b];[a][b]libvmaf=n_threads=2:n_subsample=5:log_fmt=json:log_path=%s" % (*size, log.name)
        subprocess.run([o.ffmpeg, "-v", "fatal", "-nostdin", "-i", path, "-i", clip, "-lavfi", graph, "-f", "null", "-"], check=True)
        return json.load(open(log.name))["pooled_metrics"]["vmaf"]["mean"]


def one(clip):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", clip], capture_output=True, text=True, check=True)
    size = [int(x) for x in p.stdout.strip().strip(",").split(",")[:2]]
    height = 1080 if size[1] > 1200 else 720
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        ours = d + "/ours.mp4"
        subprocess.run([o.tool, clip, "--height", str(height), "--quality", o.quality, "-o", ours], check=True, stderr=subprocess.DEVNULL)
        want = os.path.getsize(ours)
        r = {"height": height, "size": want, "vmaf": vmaf(ours, clip, size), "scalers": {}}
        for flags in SCALERS:
            made = {}

            def make(qp):
                if qp not in made:
                    path = "%s/%s-%d.mp4" % (d, flags, qp)
                    subprocess.run([o.ffmpeg, "-v", "error", "-nostdin", "-skip_loop_filter", o.smoothing, "-i", clip, "-map", "0:v:0", "-map", "0:a:0", "-vf", "scale=-2:%d:flags=%s" % (height, flags),
                                    "-c:v", "libx264", "-preset", "ultrafast", "-qp", str(qp), "-c:a", "copy", "-y", path], check=True)
                    made[qp] = (os.path.getsize(path), path)
                return made[qp][0]

            low, high = 10, 45
            while high - low > 1:
                mid = (low + high) // 2
                if make(mid) > want:
                    low = mid
                else:
                    high = mid
            (sa, pa), (sb, pb) = (make(low), made[low][1]), (make(high), made[high][1])
            va, vb = vmaf(pa, clip, size), vmaf(pb, clip, size)
            part = math.log(sa / want) / math.log(sa / sb)
            r["scalers"][flags] = {"qp": low if sa / want < want / sb else high, "vmaf": va + (vb - va) * part, "sizes": {low: sa, high: sb}, "vmafs": {low: va, high: vb}}
    return os.path.basename(clip).replace(".mp4", ""), r


result = {}
with ThreadPoolExecutor(o.jobs) as pool:
    for name, r in pool.map(one, o.clips):
        result[name] = r
        print("%-16s %.2f MB, VMAF %.2f | %s" % (name, r["size"] / 1e6, r["vmaf"], "  ".join("%s qp %d %.2f" % (k, x["qp"], x["vmaf"]) for k, x in r["scalers"].items())), flush=True)
        json.dump({"quality": o.quality, "smoothing": o.smoothing, "clips": result}, open(o.result, "w"), indent=1)
