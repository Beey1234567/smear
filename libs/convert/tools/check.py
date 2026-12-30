#!/usr/bin/env python3
"""Converts every file that make_files.py made and compares the result with the input: python3 -I check.py BBCONVERT FILES_DIR OUT.json [NAME...]

ffmpeg's view of both files is compared: it has to decode the new one without a message; the number of pictures, the time of each one and the end must be
the same (to 1 ms), as must be colours, range, the shape of the picture on the screen and how it is turned; the pictures must show the same
(PSNR against ffmpeg's own resizing, for each picture); every packet of the sound has to be one of the input, at the same time to within one packet of
1024 samples, and none that is heard may be missing. Samples are not compared, because ffmpeg's decoder makes up noise that depends on where it began. The bytes must be the same for 1, 2 and 4 threads. For a part (--start, --end) the pictures and times wanted are worked out from those of
the whole input.
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

tool, top, result = sys.argv[1:4]
jobs = json.load(open(os.path.join(top, "jobs.json")))
if len(sys.argv) > 4:
    jobs = [j for j in jobs if any(n in j["name"] for n in sys.argv[4:])]


def text(*a):
    return subprocess.run(a, capture_output=True, text=True)


def probe(path):
    p = json.loads(text("ffprobe", "-v", "quiet", "-show_streams", "-show_format", "-of", "json", path).stdout or "{}")
    return p.get("streams", []), p.get("format", {})


def first(streams, kind):
    return next((s for s in streams if s["codec_type"] == kind and not s.get("disposition", {}).get("attached_pic")), None)


def frames(path):
    p = text("ffprobe", "-v", "quiet", "-select_streams", "v:0", "-show_entries", "frame=pts_time,duration_time", "-of", "csv=p=0", path).stdout
    return [(float(a), float(b) if b not in ("N/A", "") else 0.0) for a, b in (x.split(",")[:2] for x in p.split("\n") if x and not x.startswith("N/A"))]


def packets(path):
    p = text("ffprobe", "-v", "quiet", "-select_streams", "a:0", "-show_entries", "packet=pts_time,duration_time,data_hash", "-show_data_hash", "MD5", "-of", "csv=p=0", path).stdout
    return [(float(a), float(b) if b not in ("N/A", "") else 0.0, c) for a, b, c in (x.split(",")[:3] for x in p.split("\n") if x.count(",") >= 2 and not x.startswith("N/A"))]


def turn(s):
    return next((x.get("rotation") for x in s.get("side_data_list", []) if "rotation" in x), 0)


def seconds(x):
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(x.split(":"))))


def check(job):
    path = os.path.join(top, job["name"])
    faults = []
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        new = d + "/new.mp4"
        r = text(tool, path, *job["convert"], "-o", new)
        if job["says"] not in r.stderr:
            faults.append("says %r" % r.stderr[:200])
        if job["expect"] == "refused":
            if r.returncode != 1 or os.path.exists(new) or os.path.exists(new + ".part"):
                faults.append("not refused")
            return job["name"], faults, r.stderr.strip()
        if r.returncode:
            return job["name"], ["refused: " + r.stderr.strip()], ""
        for t in ("1", "2"):
            text(tool, path, *job["convert"], "--threads", t, "-o", d + "/other.mp4")
            if open(new, "rb").read() != open(d + "/other.mp4", "rb").read():
                faults.append("other bytes with %s threads" % t)
        said, before = (set(x.split("] ", 1)[-1] for x in text("ffmpeg", "-v", "warning", "-i", f, "-f", "null", "-").stderr.strip().split("\n") if x) for f in (new, path))
        # What it says about the input as well, such as about a picture in the user data, is not new.
        if said - before:
            faults.append("ffmpeg says: " + "; ".join(said - before)[:200])
        (a, _), (b, _) = probe(path), probe(new)
        va, vb, sa, sb = first(a, "video"), first(b, "video"), first(a, "audio"), first(b, "audio")
        opt = dict(zip(job["convert"][::2], job["convert"][1::2])) if "--no-sound" not in job["convert"] else {}
        start, end = seconds(opt.get("--start", "0")), seconds(opt["--end"]) if "--end" in opt else 1e9
        # Times.
        fa, fb = frames(path), frames(new)
        last = [t2 - t1 for (t1, _), (t2, _) in zip(fa, fa[1:])]
        fa = [(t, (last[i] if i < len(last) else x)) for i, (t, x) in enumerate(fa)]
        # ffmpeg drops a picture that an edit list cuts in two, and moves the others to the front by what was left of it. It belongs to the presentation,
        # so here it is there with the part behind the cut, and the others keep their times.
        cut = 0
        if start == 0 and fa and len(fb) == len(fa) + 1 and fa[0][0] == 0 and 0 < fb[1][0] < fb[2][0] - fb[1][0] + 0.0005:
            cut, left = 1, fb[1][0]
            fb = [(t - left, x) for t, x in fb[1:]]
        # The last picture of ffmpeg's own files can have a wrong duration; the length of the track is right then.
        ends = [fa[-1][0] + fa[-1][1], float(va["start_time"]) + float(va.get("duration", 0))] if fa else [0]
        keep = [i for i, (t, x) in enumerate(fa) if t + x > start + 0.0005 and t < end - 0.0005]
        fa = [(max(t, start) - start, min(t + x, end) - max(t, start)) for t, x in (fa[i] for i in keep)]
        if len(fa) != len(fb):
            faults.append("%d pictures instead of %d" % (len(fb), len(fa)))
        else:
            far = max(abs(x[0] - y[0]) for x, y in zip(fa, fb))
            if far > 0.001:
                faults.append("times differ by %.4f s" % far)
            if min(abs(min(e, end) - start - float(vb["start_time"]) - float(vb["duration"]) + (left if cut else 0)) for e in ends) > 0.0015:
                faults.append("ends at %.4f instead of %.4f" % (float(vb["start_time"]) + float(vb["duration"]), sum(fa[-1])))
        # How it looks.
        for k in ("color_space", "color_transfer", "color_primaries", "color_range"):
            x, y = va.get(k, "unknown"), vb.get(k, "unknown")
            if x != y and x != "unknown":
                faults.append("%s is %s instead of %s" % (k, y, x))
        if turn(va) != turn(vb):
            faults.append("turned by %s instead of %s" % (turn(vb), turn(va)))

        def shape(s):
            n, m = (int(x) for x in s.get("sample_aspect_ratio", "1:1").split(":"))
            return s["width"] * (n or 1) / (s["height"] * (m or 1))
        if abs(shape(va) / shape(vb) - 1) > 0.02:
            faults.append("shape %.4f instead of %.4f" % (shape(vb), shape(va)))
        low = None
        if len(fa) == len(fb) and fa:
            log = d + "/psnr"
            graph = "[0:v]select=between(n\\,%d\\,%d),settb=1/25,setpts=N,scale=%d:%d:flags=bicubic,setsar=1,format=yuv420p[a];[1:v]select=gte(n\\,%d),settb=1/25,setpts=N,setsar=1,format=yuv420p[b];[a][b]psnr=stats_file=%s" % (
                keep[0], keep[-1], vb["width"], vb["height"], cut, log)
            text("ffmpeg", "-v", "quiet", "-noautorotate", "-i", path, "-noautorotate", "-i", new, "-lavfi", graph, "-fps_mode", "passthrough", "-f", "null", "-")
            each = [float(x.split("psnr_avg:")[1].split()[0].replace("inf", "99")) for x in open(log)] if os.path.exists(log) else []
            low = min(each) if each else 0
            if len(each) != len(fb) or low < 26:
                faults.append("PSNR of a picture is %.1f, %d compared" % (low, len(each)))
        # Sound.
        if (sa is None or "--no-sound" in job["convert"]) != (sb is None):
            faults.append("sound is there: %s, %s" % (sa is not None, sb is not None))
        elif sb is not None:
            step = 1024 / int(sb["sample_rate"]) + 0.0005
            x, y = packets(path), packets(new)
            heard = [p for p in x if p[0] + p[1] > max(start, 0) + 0.0005 and p[0] < end - 0.0005]
            if "--sound-bitrate" in opt:
                until = min(heard[-1][0] + heard[-1][1], end) - start
                if abs(y[-1][0] + y[-1][1] - until) > step or abs(max(y[0][0] + y[0][1], 0) - max(heard[0][0] - start, 0)) > step:
                    faults.append("sound from %.4f to %.4f instead of %.4f" % (y[0][0], y[-1][0] + y[-1][1], until))
            else:
                names = [p[2] for p in y]
                missing = [p for p in heard if p[2] not in names]
                if "cut-off" in job["name"] and missing == heard[-1:]:
                    # Only the first part of it is in the file.
                    missing = []
                if missing:
                    faults.append("%d packets of the sound are missing, the first at %.4f" % (len(missing), missing[0][0]))
                else:
                    # The new packets are a stretch of the old ones.
                    k = next(i for i, p in enumerate(x) if [q[2] for q in x[i:i + len(y)]] == names)
                    far = max(abs(p[0] - start - q[0]) for p, q in zip(x[k:], y))
                    if far > step:
                        faults.append("sound is off by %.4f s" % far)
        return job["name"], faults, "%d pictures, lowest PSNR %.1f%s" % (len(fb), low or 0, "; " + r.stderr.strip().replace("bbconvert: ", "") if r.stderr.strip() else "")


found = {}
with ThreadPoolExecutor(4) as pool:
    for name, faults, note in pool.map(check, jobs):
        found[name] = {"faults": faults, "note": note}
        if faults:
            print("%-28s %s" % (name, "; ".join(faults)), flush=True)
print("%d files, %d with faults" % (len(found), sum(bool(x["faults"]) for x in found.values())))
json.dump(found, open(result, "w"), indent=1)
