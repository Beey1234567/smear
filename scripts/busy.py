#!/usr/bin/env python3
"""Exporting while the Mac is busy: timing harness for docs/busy-mac.md.

  busy.py prepare        two seconds of raw 1080p video for the heavy job
  busy.py round ROUND    one round: the heavy job alone, with each export, each export alone
                         (case names behind it finish a round that was interrupted)
  busy.py halves OUT     job 1 by ffmpeg on VideoToolbox in two halves
  busy.py show           medians, ranges and the numbers for the verdict

The heavy job is a libx264 encode of a fixed number of generated frames on all cores. An
export starts one second after it. "Added time" of an export is the
heavy job's time next to that export minus its time alone in the same round. Commands of the
exports are those of docs/benchmark-mac.md (bench.py). BUSY_SET=light and BUSY_LOG=... select
the second set with ffmpeg commands made for low load. Round 0 is the warm-up.
"""
import json, os, re, statistics, subprocess, sys, threading, time
import bench
from bench import CMD, FF, OUT, ROOT

LOG = os.environ.get("BUSY_LOG", f"{OUT}/busy.jsonl")
RAW = f"{ROOT}/media/heavy.yuv"
LOOPS = int(os.environ.get("BUSY_LOOPS", "5"))
HEAVY = [FF, "-v", "error", "-nostdin", "-y", "-stream_loop", str(LOOPS - 1), "-f", "rawvideo", "-pix_fmt", "yuv420p",
         "-s", "1920x1080", "-r", "30", "-i", RAW, "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-f", "null", "-"]
EXPORTS = {"ours1": CMD["ours1"], "B1": CMD["1sw"], "ours3": CMD["ours3"], "B3": CMD["3vt_sws"]}
# ffmpeg commands chosen for low load instead of speed: everything on VideoToolbox, the same in
# two halves, B with the lowest priority, B confined to background work by macOS; and smear
# confined in the same way
LIGHT = {"vt1": CMD["1hw"], "half1": [sys.executable, __file__, "halves"], "nice1": ["nice", "-n", "19", *CMD["1sw"]],
         "back1": ["taskpolicy", "-b", *CMD["1sw"]],
         "vt3": CMD["3vt_tag"], "nice3": ["nice", "-n", "19", *CMD["3vt_sws"]], "back3": ["taskpolicy", "-b", *CMD["3vt_sws"]],
         "oursb1": ["taskpolicy", "-b", *CMD["ours1"]], "oursb3": ["taskpolicy", "-b", *CMD["ours3"]]}
SETS = {"fast": list(EXPORTS), "light": os.environ.get("BUSY_LIGHT", "ours1 vt1 back1 oursb1 ours3 vt3 back3 oursb3").split()}
SET = os.environ.get("BUSY_SET", "fast")
EXPORTS |= LIGHT
# with nice or taskpolicy an export alone is not measured
CASES = ["heavy", *("heavy+" + n for n in SETS[SET]), *(n for n in SETS[SET] if n[:4] not in ("nice", "back") and n[:5] != "oursb")]
LEAD = 1.0


def start(cmd):
    return time.monotonic(), subprocess.Popen(["/usr/bin/time", "-l", *cmd], stderr=subprocess.PIPE, text=True)


def finish(started, p):
    # communicate() returns when the process has closed its error output, that is at its end
    err = p.communicate()[1]
    wall = time.monotonic() - started
    if p.returncode:
        sys.exit(f"failed: {err[:600]}")
    return dict(wall=round(wall, 3), cpu=sum(float(re.search(rf"([\d.]+) {k}", err)[1]) for k in ("user", "sys")))


def run(case, round_no):
    waited, load, therm = bench.wait_calm(), os.getloadavg()[0], bench.sh("pmset", "-g", "therm")
    busy = bench.busy_seconds()
    row = dict(case=case, round=round_no, load=round(load, 2), waited=waited)
    heavy, done = None, {}
    if case.startswith("heavy"):
        heavy = start(HEAVY)
        watcher = threading.Thread(target=lambda: done.update(finish(*heavy)))
        watcher.start()
    name = case.removeprefix("heavy").removeprefix("+")
    if name:
        if heavy:
            time.sleep(LEAD)
        row["export"] = finish(*start([*EXPORTS[name], f"{OUT}/busy-{name}.mp4"]))
        # then the end of the export did not run under load
        row["outlived"] = bool(heavy) and heavy[1].poll() is not None
    if heavy:
        watcher.join()
        row["heavy"] = done
    row["machine_cpu"] = round(bench.busy_seconds() - busy, 1)
    after = bench.sh("pmset", "-g", "therm")
    row["therm"] = "ok" if therm == after and therm.count("No ") >= 3 else [therm, after]
    row["at"] = time.strftime("%H:%M:%S")
    with open(LOG, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def halves(out):
    """Job 1 on VideoToolbox in two halves at the same time, joined without encoding again."""
    vt = [*bench.HW, "-i", bench.SDR, "-an", "-vf", "scale_vt=1920:1080", *bench.VT[:-2]]
    parts = [f"{out}.0.mp4", f"{out}.1.mp4"]
    jobs = [subprocess.Popen([FF, "-v", "error", "-nostdin", "-y", *t, *vt, *n, p])
            for t, n, p in zip((["-ss", "0"], ["-ss", "30"]), (["-frames:v", "900"], []), parts)]
    if any([p.wait() for p in jobs]):
        sys.exit("a half failed")
    with open(out + ".txt", "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    subprocess.run([FF, "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", out + ".txt", "-i", bench.SDR,
                    "-map", "0:v", "-map", "1:a", "-c", "copy", out], check=True)
    for p in (*parts, out + ".txt"):
        os.remove(p)


def show():
    rows = [json.loads(l) for l in open(LOG)]
    rows = [r for r in rows if r["round"] > 0]
    med = {}
    for case in CASES:
        rs = [r for r in rows if r["case"] == case]
        for part in ("heavy", "export"):
            w = [r[part]["wall"] for r in rs if part in r]
            if not w:
                continue
            med[case, part] = statistics.median(w)
            cpu = statistics.median(r[part]["cpu"] for r in rs)
            print(f"{case:12} {part:6} n={len(w)} median {med[case, part]:6.2f} s ({min(w):.2f}-{max(w):.2f}) "
                  f"first/last {abs(w[-1] / w[0] - 1) * 100:.1f}% cpu {cpu:.1f} machine {statistics.median(r['machine_cpu'] for r in rs):.1f}")
    alone = {r["round"]: r["heavy"]["wall"] for r in rows if r["case"] == "heavy"}
    added = {}
    for name in SETS[SET]:
        # a round that was cut short has no run alone: the median of the others stands in
        d = [r["heavy"]["wall"] - alone.get(r["round"], med["heavy", "heavy"]) for r in rows if r["case"] == "heavy+" + name]
        added[name] = statistics.median(d)
        print(f"added by {name}: median of rounds {added[name]:.2f} s ({min(d):.2f} to {max(d):.2f}), "
              f"difference of medians {med['heavy+' + name, 'heavy'] - med['heavy', 'heavy']:.2f} s")
    for o, b in ((o, b) for o in SETS[SET] if o.startswith("ours") for b in SETS[SET] if b[-1] == o[-1] and b != o):
        slower = lambda n: f"{med['heavy+' + n, 'export'] / med[n, 'export']:.2f}" if (n, "export") in med else "-"
        print(f"{o} and {b}: added time {added[o]:.2f} and {added[b]:.2f} s, ratio {added[o] / added[b]:.2f}; "
              f"export under load/alone: {slower(o)} and {slower(b)}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    os.makedirs(OUT, exist_ok=True)
    if what == "prepare":
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30,noise=alls=12:allf=t",
                        "-frames:v", "60", "-pix_fmt", "yuv420p", "-f", "rawvideo", RAW], check=True)
        t, p = start(HEAVY)
        print("heavy job alone:", finish(t, p))
    elif what == "round":
        r = int(sys.argv[2])
        for case in sys.argv[3:] or CASES[r % len(CASES):] + CASES[:r % len(CASES)]:
            run(case, r)
    elif what == "halves":
        halves(sys.argv[2])
    elif what == "show":
        show()
    else:
        sys.exit(__doc__)
