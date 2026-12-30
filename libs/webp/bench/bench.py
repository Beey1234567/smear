#!/usr/bin/env python3
"""Compares the writers of bbwebp with libwebp and ffmpeg.

    python3 -I bench.py search BBWEBP OPPONENT RAW_DIR OUT.json CLIP...   finds the best command of the other side, clip by clip
    python3 -I bench.py speed  BBWEBP OPPONENT RAW_DIR OUT.json CLIP...   ten runs of each side after one to warm up, taking turns; speed1: one thread
    python3 -I bench.py report OUT.json...                                      tables

RAW_DIR has CLIP.yuv and CLIP.rgb. Everything lies in memory (/dev/shm). Three jobs: lossless files; lossy files; lossy files with
--level small. For lossy files the quality of the other side is set so that the likeness to the source (SSIM of ffmpeg, all planes) is
that of bbwebp. A command counts if its files are not more than 5 % (lossless) or 1/1.1 (lossy) smaller than those of bbwebp.
OUT.json is read first if it is there, and added to.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

SIZES = {"steel": (1920, 800), "steel2": (1920, 800), "sintel": (1920, 818)}
W = "/dev/shm/webp-bench"
RUNS = 10
# For repeating a part: KINDS=lossless,lossy,small and REFINE=1 for only those settings that came within 25 % of the best before.
KINDS = os.environ.get("KINDS", "lossless,lossy,small").split(",")
REFINE = "REFINE" in os.environ


def size_of(clip):
    return SIZES.get(clip, (1920, 1080))


def clear(d):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)


def run(args, shell=False):
    """Runs a command and returns seconds, processor seconds and peak memory in MB of the largest process."""
    t = time.perf_counter()
    p = subprocess.Popen(args, shell=shell, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = p.stdout.read(), p.stderr.read()
    _, status, use = os.wait4(p.pid, 0)
    t = time.perf_counter() - t
    p.returncode = status
    if status:
        raise SystemExit(f"{args}: {err.decode()[-400:]}")
    return t, use.ru_utime + use.ru_stime, use.ru_maxrss / 1024


def weight(d):
    return sum(os.path.getsize(f"{d}/{f}") for f in os.listdir(d) if f.endswith(".webp"))


class Job:
    """One clip in one format, with `count` pictures in memory."""

    def __init__(self, tools, clip, lossless, count, step=1):
        self.bb, self.op = tools
        self.clip, self.lossless, self.count = clip, lossless, count
        self.w, self.h = size_of(clip)
        self.fmt = "rgb24" if lossless else "yuv420p"
        self.bytes = self.w * self.h * 3 // (1 if lossless else 2)
        self.src = f"{W}/in"
        os.makedirs(W, exist_ok=True)
        with open(f"{RAW}/{clip}.{'rgb' if lossless else 'yuv'}", "rb") as f, open(self.src, "wb") as o:
            for i in range(count):
                f.seek(i * step * self.bytes)
                o.write(f.read(self.bytes))
        for i in range(4):
            a, b = count * i // 4, count * (i + 1) // 4
            with open(self.src, "rb") as f, open(f"{self.src}{i}", "wb") as o:
                f.seek(a * self.bytes)
                o.write(f.read((b - a) * self.bytes))

    def ours(self, small, out, threads=4):
        extra = ["--lossless"] if self.lossless else ["--quality", "75", "--level", "small" if small else "fast"]
        return [self.bb, "encode", "--threads", str(threads), "--size", f"{self.w}x{self.h}", "--format", self.fmt, *extra, self.src, "-o", out + "/%05d.webp"]

    def theirs(self, how, q, out, threads=4):
        """`how` is settings for the opponent program, or "ffmpeg ..." with its own options."""
        s = f"{self.w}x{self.h}"
        if how.startswith("ffmpeg"):
            more = how[7:] + ("" if self.lossless else f" -quality {q}")
            one = lambda i: f"ffmpeg -v error -nostdin -y -f rawvideo -pix_fmt {self.fmt} -s {s} -i {self.src}{i} -c:v libwebp {more} {out}/{i}_%05d.webp"
            return " & ".join(one(i) for i in range(4)) + " & wait"
        if not self.lossless:
            how += f",q={q}"
        return [self.op, "enc", s, self.fmt, str(threads), how, self.src, out]

    def likeness(self, out):
        """SSIM of the files in `out` against the source."""
        fs = sorted(f"{out}/{f}" for f in os.listdir(out) if f.endswith(".webp"))
        back = out + "/back"
        run([self.op, "dec", "yuv", "1", back] + fs)
        raw = ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{self.w}x{self.h}", "-i"]
        e = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-threads", "1", *raw, back, *raw, self.src, "-lavfi", "ssim", "-f", "null", "-"], capture_output=True, text=True).stderr
        os.remove(back)
        return float(re.search(r"All:([\d.]+)", e)[1])


LOSSLESS = ["lossless=1,m=0,q=0", "z=0", "lossless=1,m=0,q=0,mt=1", "lossless=1,m=0,q=30", "lossless=1,m=1,q=0", "z=1", "ffmpeg -lossless 1 -compression_level 0 -quality 0"]
LOSSY = ["m=0", "m=0,mt=1", "m=0,sns=0", "m=0,segments=1", "m=0,f=0", "m=0,strong=0", "m=0,partitions=3", "m=1", "m=2", "ffmpeg -compression_level 0"]
SMALL = ["m=0", "m=0,f=0", "m=1", "m=2", "m=3", "m=4"]


def same_likeness(job, how, goal, nth):
    """The quality that gives the likeness `goal`: eight halvings, then a straight line between the last two."""
    out = f"{W}/q{nth}"
    lo, hi, low, high = 0.0, 100.0, None, None
    for _ in range(8):
        q = (lo + hi) / 2
        clear(out)
        run(job.theirs(how, q, out, 1))
        s = job.likeness(out)
        if s < goal:
            lo, low = q, s
        else:
            hi, high = q, s
    shutil.rmtree(out)
    return round(hi if low is None or high is None or high == low else lo + (hi - lo) * (goal - low) / (high - low), 2)


def search(tools, clips, data):
    out = W + "/out"
    for clip in clips:
        for what, lossless, small, hows in (("lossless", True, False, LOSSLESS), ("lossy", False, False, LOSSY), ("small", False, True, SMALL)):
            if what not in KINDS:
                continue
            if REFINE:
                # Only what came near the best before.
                old = data["search"][what][clip]["rows"]
                hows = [h for h in hows if old[h]["seconds"] <= 1.25 * min(r["seconds"] for r in old.values())]
            rows = {}
            qs = {}
            if not lossless:
                # Ten pictures from the whole clip settle the quality.
                few = Job(tools, clip, False, 10, 6)
                clear(out)
                run(few.ours(small, out))
                goal = few.likeness(out)
                own_ones = [h for h in hows if not h.startswith("ffmpeg")]
                with ThreadPoolExecutor(4) as pool:
                    qs = dict(zip(own_ones, pool.map(lambda x: same_likeness(few, x[1], goal, x[0]), enumerate(own_ones))))
                qs.update({h: qs["m=0"] for h in hows if h.startswith("ffmpeg")})
            job = Job(tools, clip, lossless, 40)
            clear(out)
            run(job.ours(small, out))
            own = weight(out)
            for h in hows:
                ts = []
                for _ in range(2):
                    clear(out)
                    ts.append(run(job.theirs(h, qs.get(h, 0), out), h.startswith("ffmpeg"))[0])
                rows[h] = {"seconds": min(ts), "bytes": weight(out), "q": qs.get(h, 0)}
            least = 0.95 if lossless else 1 / 1.1
            allowed = {h: r for h, r in rows.items() if r["bytes"] >= least * own}
            best = min(allowed, key=lambda h: allowed[h]["seconds"])
            data.setdefault("search", {}).setdefault(what, {})[clip] = {"own_bytes": own, "best": best, "rows": rows}
            print(clip, what, "best:", best, "|", " ; ".join(f"{h}: {r['seconds']*25:.1f} ms {r['bytes']/own:.2f}" for h, r in rows.items()), flush=True)
            save(data)


def speed(tools, clips, data, threads):
    out = W + "/out"
    for clip in clips:
        for what, lossless, small in (("lossless", True, False), ("lossy", False, False), ("small", False, True)):
            if what not in KINDS:
                continue
            found = data["search"][what][clip]
            how, q = found["best"], found["rows"][found["best"]]["q"]
            job = Job(tools, clip, lossless, 60 if threads == 4 else 20)
            sides = {"bbwebp": (job.ours(small, out, threads), False), "other": (job.theirs(how, q, out, threads), how.startswith("ffmpeg"))}
            rows = {k: {"runs": []} for k in sides}
            for n in range(RUNS + 1):
                for k, (cmd, shell) in sides.items():
                    clear(out)
                    r = run(cmd, shell)
                    if n:
                        rows[k]["runs"].append(r)
                    else:
                        rows[k]["bytes"] = weight(out)
                        rows[k]["command"] = cmd if shell else " ".join(cmd)
                        if not lossless:
                            rows[k]["ssim"] = job.likeness(out)
            data.setdefault(f"speed{threads}", {}).setdefault(what, {})[clip] = {"pictures": job.count, "how": how, "q": q, **rows}
            m = {k: statistics.median(x[0] for x in rows[k]["runs"]) * 1000 / job.count for k in sides}
            print(f"{clip:8} {what:9} {threads} threads  bbwebp {m['bbwebp']:.2f}  {how} q {q}: {m['other']:.2f} ms/picture  ratio {m['other']/m['bbwebp']:.2f}  size {rows['bbwebp']['bytes']/rows['other']['bytes']:.3f}  ssim {rows['bbwebp'].get('ssim')} {rows['other'].get('ssim')}", flush=True)
            save(data)


def save(data):
    with open(OUT, "w") as f:
        json.dump(data, f, indent=1)


def report(names):
    data = {}
    for n in names:
        for k, v in json.load(open(n)).items():
            for what, clips in v.items():
                data.setdefault(k, {}).setdefault(what, {}).update(clips)
    for key in ("speed4", "speed1"):
        for what, clips in data.get(key, {}).items():
            print(f"\n{what}, {key[-1]} threads\n")
            print("| clip | bbwebp | other side | ratio | processor time | memory | size | SSIM | setting of the other side |\n|---|---|---|---|---|---|---|---|---|")
            ratios = []
            for clip, r in clips.items():
                n = r["pictures"]
                cell = {}
                for k in ("bbwebp", "other"):
                    t = [x[0] * 1000 / n for x in r[k]["runs"]]
                    cell[k] = (statistics.median(t), min(t), max(t), statistics.median(x[1] for x in r[k]["runs"]) * 1000 / n, max(x[2] for x in r[k]["runs"]), r[k]["bytes"] / n / 1000)
                a, b = cell["bbwebp"], cell["other"]
                ratios.append(b[0] / a[0])
                s = f"{r['bbwebp']['ssim']:.4f}, {r['other']['ssim']:.4f}" if "ssim" in r["bbwebp"] else "exact"
                print(f"| {clip} | {a[0]:.2f} ({a[1]:.2f} to {a[2]:.2f}) | {b[0]:.2f} ({b[1]:.2f} to {b[2]:.2f}) | {ratios[-1]:.2f} | {a[3]:.1f}, {b[3]:.1f} | {a[4]:.0f}, {b[4]:.0f} | {a[5]:.0f}, {b[5]:.0f} ({100*a[5]/b[5]-100:+.0f} %) | {s} | `{r['how']}`{'' if s == 'exact' else ' q ' + str(r['q'])} |")
            print(f"| median | | | **{statistics.median(ratios):.2f}** | | | | | |")


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(sys.argv[2:])
        sys.exit()
    tools, RAW, OUT, clips = sys.argv[2:4], sys.argv[4], sys.argv[5], sys.argv[6:]
    data = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if sys.argv[1] == "search":
        search(tools, clips, data)
    else:
        speed(tools, clips, data, 1 if sys.argv[1] == "speed1" else 4)
    shutil.rmtree(W, ignore_errors=True)
