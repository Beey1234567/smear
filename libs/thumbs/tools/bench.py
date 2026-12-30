#!/usr/bin/env python3
"""Times bbthumbs against ffmpeg: whole programs, from a film in memory to small PNG files in memory.

    python3 -I bench.py BBTHUMBS OUT.json FILM... [--runs N] [--cases NAME,NAME] [--count N] [--width N] [--work DIR]

Every case makes COUNT (20) pictures WIDTH (320) wide at the middles of equal parts of the film. The films stay where they are; a run
to warm up brings what is read into the page cache. The pictures go to DIR (default /dev/shm/bbthumbs-bench), and the old ones are
removed first. All cases of a film are run in turn, once for warming up and then N times (10). A case is one shell script, so that
several processes are possible; processor time counts all of them, and memory is that of the largest process and, sampled, of all
together. Nothing else may run on the machine. Before each run the script waits while a snapshot of the sandbox (ascii-capture) is
being taken, and it notes the time that the host took away (steal).
"""
import argparse
import json
import os
import platform
import shlex
import shutil
import statistics as st
import subprocess
import threading
import time

HEAD = "ffmpeg -v fatal -nostdin -y "
KEY = "-skip_frame nokey "
AREA = "area"


def times(o):
    return [(i + 0.5) * o.seconds / o.count for i in range(o.count)]


def group(o, ts, first, threads=1, before="-noaccurate_seek " + KEY, flags=AREA, png="", more=""):
    """One process that opens the film once for each time."""
    ins = "".join("%s-threads %d -ss %.3f -i %s " % (before, threads, t, o.film) for t in ts)
    outs = "".join("-map %d:v:0 -frames:v 1 -vf scale=%d:-2:flags=%s %s%s/f%03d.png " % (i, o.width, flags, png, o.out, first + i) for i in range(len(ts)))
    return HEAD + more + ins + outs


def processes(n, **k):
    def make(o):
        ts, lines, at = times(o), [], 0
        for p in range(n):
            size = len(ts) // n + (p < len(ts) % n)
            if size:
                lines.append(group(o, ts[at:at + size], at + 1, **k) + "&")
            at += size
        return "\n".join(lines + ["wait"])
    return make


def singles(at_once, **k):
    """A process for each picture, AT_ONCE at the same time."""
    def make(o):
        lines = [group(o, [t], i + 1, **k) for i, t in enumerate(times(o))]
        with open(o.work + "/list", "w") as f:
            f.write("\n".join(lines) + "\n")
        return "xargs -P %d -d '\\n' -n 1 sh -c 'exec $0' < %s/list" % (at_once, o.work)
    return make


def whole(before, threads=0):
    """One process that decodes all key frames and picks those behind the times."""
    def make(o):
        step = o.seconds / o.count
        pick = "select='gte(t\\,%.3f+selected_n*%.3f)'" % (step / 2, step)
        return HEAD + "%s-threads %d -i %s -map 0:v:0 -vf \"%s,scale=%d:-2:flags=area\" -fps_mode passthrough -frames:v %d %s/f%%03d.png" % (before, threads, o.film, pick, o.width, o.count, o.out)
    return make


def repeated(threads=1, more="", png=""):
    """One process that decodes all key frames once and repeats them at an even rate; for short films."""
    def make(o):
        return HEAD + more + "-skip_frame nokey -threads %d -i %s -map 0:v:0 -vf \"scale=%d:-2:flags=area,fps=%d/%.6f:start_time=0:eof_action=pass,tpad=stop=-1:stop_mode=clone\" -frames:v %d %s%s/f%%03d.png" % (threads, o.film, o.width, o.count, o.seconds, o.count, png, o.out)
    return make


def joined(n, threads, before=KEY, png="", flags=AREA, options=()):
    """The concat demuxer with a short piece at each time."""
    def make(o):
        ts, lines, at = times(o), [], 0
        for p in range(n):
            size = len(ts) // n + (p < len(ts) % n)
            name = "%s/pieces%d" % (o.work, p)
            with open(name, "w") as f:
                f.write("ffconcat version 1.0\n" + "".join("file '%s'\n%sinpoint %.3f\noutpoint %.3f\n" % (os.path.realpath(o.film), "".join("option %s\n" % x for x in options), t, t + 0.001) for t in ts[at:at + size]))
            lines.append(HEAD + "%s-threads %d -safe 0 -f concat -i %s -map 0:v:0 -vf scale=%d:-2:flags=%s -fps_mode passthrough %s-start_number %d %s/f%%03d.png &" % (before, threads, name, o.width, flags, png, at + 1, o.out))
            at += size
        return "\n".join(lines + ["wait"])
    return make


def joined_inputs(n, length, before=KEY, png=""):
    """Several inputs in each process, as in `group`, but each is a list for the concat demuxer with a single piece."""
    def make(o):
        ts, lines, at = times(o), [], 0
        for p in range(n):
            size = len(ts) // n + (p < len(ts) % n)
            ins, outs = "", ""
            for i in range(size):
                name = "%s/piece%d" % (o.work, at + i)
                with open(name, "w") as f:
                    f.write("ffconcat version 1.0\nfile '%s'\ninpoint %.3f\noutpoint %.3f\n" % (os.path.realpath(o.film), ts[at + i], ts[at + i] + length))
                ins += "%s-threads 1 -safe 0 -f concat -i %s " % (before, name)
                outs += "-map %d:v:0 -frames:v 1 -vf scale=%d:-2:flags=area %s%s/f%03d.png " % (i, o.width, png, o.out, at + i + 1)
            lines.append(HEAD + ins + outs + "&")
            at += size
        return "\n".join(lines + ["wait"])
    return make


def ours(*more):
    return lambda o: "%s %s --count %d --width %d %s -o %s/f%%03d.png > /dev/null" % (o.tool, o.film, o.count, o.width, " ".join(more), o.out)


FAST = "-compression_level 1 "
CASES = {
    "bbthumbs": ours(),
    "bbthumbs 1 thread": ours("--threads", "1"),
    "bbthumbs 2 threads": ours("--threads", "2"),
    "bbthumbs exact": ours("--exact"),
    "1 process": processes(1),
    "1 process, 4 threads": processes(1, threads=4),
    "2 processes": processes(2),
    "4 processes": processes(4),
    "4 processes, fast png": processes(4, png=FAST),
    "4 processes, discard": processes(4, before="-noaccurate_seek -discard nokey "),
    "4 processes, -t": processes(4, before="-noaccurate_seek -t 0.001 " + KEY),
    "4 processes, -t, discard": processes(4, before="-noaccurate_seek -t 0.001 -discard nokey " + KEY),
    "4 processes, low_delay": processes(4, before="-noaccurate_seek -flags low_delay " + KEY),
    "4 processes, low_delay, discard": processes(4, before="-noaccurate_seek -flags low_delay -discard nokey "),
    "4 processes, low_delay, no probe": processes(4, before="-noaccurate_seek -flags low_delay -fflags nobuffer -analyzeduration 0 -probesize 32 " + KEY),
    "5 processes, low_delay": processes(5, before="-noaccurate_seek -flags low_delay " + KEY),
    "6 processes, low_delay": processes(6, before="-noaccurate_seek -flags low_delay " + KEY),
    "10 processes, low_delay": processes(10, before="-noaccurate_seek -flags low_delay " + KEY),
    "20 processes, low_delay": processes(20, before="-noaccurate_seek -flags low_delay " + KEY),
    "20 singles, 4 at once, low_delay": singles(4, before="-noaccurate_seek -flags low_delay " + KEY),
    "4 processes, no probe": processes(4, before="-noaccurate_seek -skip_frame nokey -analyzeduration 0 -probesize 32 "),
    "4 processes, bicubic": processes(4, flags="bicubic"),
    "4 processes, fast_bilinear": processes(4, flags="fast_bilinear"),
    "4 processes, no loop filter": processes(4, before="-noaccurate_seek -skip_frame nokey -skip_loop_filter all "),
    "5 processes": processes(5),
    "8 processes": processes(8),
    "10 processes": processes(10),
    "20 processes": processes(20),
    "20 singles, 4 at once": singles(4),
    "20 singles, 8 at once": singles(8),
    "all key frames, skip_frame": whole("-skip_frame nokey "),
    "all key frames, discard": whole("-discard nokey "),
    "key frames repeated": repeated(),
    "key frames repeated, 4 threads": repeated(4),
    "key frames repeated, tuned": repeated(more="-analyzeduration 0 -probesize 32 ", png=FAST),
    "concat, 1 process, 4 threads": joined(1, 4),
    "concat, 4 processes": joined(4, 1),
    "concat, 2 processes, 2 threads": joined(2, 2),
    "concat, 4 processes, 2 threads": joined(4, 2),
    "concat, 5 processes": joined(5, 1),
    "concat, 6 processes": joined(6, 1),
    "concat, 8 processes": joined(8, 1),
    "concat inputs, 4 processes": joined_inputs(4, 0.001),
    "concat inputs, 4 processes, longer": joined_inputs(4, 1),
    "concat inputs, 6 processes": joined_inputs(6, 0.001),
    "concat inputs, 20 processes": joined_inputs(20, 0.001),
    "concat, fast png": joined(4, 1, png=FAST),
    "concat, no probe": joined(4, 1, before="-analyzeduration 0 -probesize 32 " + KEY),
    "concat, fast_bilinear": joined(4, 1, flags="fast_bilinear"),
    "concat, 4 processes, tuned": joined(4, 1, before="-analyzeduration 0 -probesize 32 " + KEY, png=FAST),
    "concat, 6 processes, tuned": joined(6, 1, before="-analyzeduration 0 -probesize 32 " + KEY, png=FAST),
    "concat inputs, 4 processes, tuned": joined_inputs(4, 0.001, before="-analyzeduration 0 -probesize 32 " + KEY, png=FAST),
    "4 processes, discard, fast png": processes(4, before="-noaccurate_seek -discard nokey ", png=FAST),
    "concat, no loop filter": joined(4, 1, before=KEY + "-skip_loop_filter all "),
    "concat, no edit list": joined(4, 1, options=["ignore_editlist 1"]),
    "exact, 1 process": processes(1, before=""),
    "exact, 4 processes": processes(4, before=""),
    "exact, 4 processes, 2 threads": processes(4, threads=2, before=""),
    "exact, 4 processes, 4 threads": processes(4, threads=4, before=""),
    "exact, 20 processes": processes(20, before=""),
}


class Failed(Exception):
    pass


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / os.sysconf("SC_CLK_TCK")


def memory_of_group(pgid):
    total = 0
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open("/proc/%s/stat" % p) as f:
                rest = f.read().rsplit(")", 1)[1].split()
            if int(rest[2]) == pgid:
                total += int(rest[21]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, IndexError):
            pass
    return total


def peak(script):
    """The memory of the largest process in MB. A child of this script would count the script's own memory, so /usr/bin/time does it."""
    p = subprocess.run(["/usr/bin/time", "-q", "-f", "%M", "sh", "-c", script], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return int(p.stderr.split()[-1]) / 1024


def run(script, o, watch=False):
    while subprocess.run(["pgrep", "-x", "ascii-capture|assembler"], capture_output=True).returncode == 0:
        time.sleep(0.3)
    shutil.rmtree(o.out, ignore_errors=True)
    os.makedirs(o.out)
    most, over = [0], threading.Event()
    taken, start = steal(), time.perf_counter()
    p = subprocess.Popen(["timeout", str(o.limit), "sh", "-c", script], stdin=subprocess.DEVNULL, start_new_session=True)
    if watch:
        def look():
            while not over.is_set():
                most[0] = max(most[0], memory_of_group(p.pid))
                time.sleep(0.004)
        t = threading.Thread(target=look)
        t.start()
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    if watch:
        over.set()
        t.join()
    made = len(os.listdir(o.out))
    if status:
        try:
            os.killpg(p.pid, 9)
        except ProcessLookupError:
            pass
        time.sleep(0.2)
        raise Failed("failed (%d): %s" % (status, script))
    return {"wall": took, "cpu": use.ru_utime + use.ru_stime, "all_mb": most[0] / 1048576, "pictures": made, "steal": steal() - taken}


def pictures(o):
    return {n: open(o.out + "/" + n, "rb").read() for n in sorted(os.listdir(o.out))}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("films", nargs="+")
    a.add_argument("--runs", type=int, default=10)
    a.add_argument("--count", type=int, default=20)
    a.add_argument("--width", type=int, default=320)
    a.add_argument("--cases", default="4 processes;bbthumbs", help="names with ; between them, the opponent first; 'opponents' is all of ffmpeg's that take key frames")
    a.add_argument("--limit", type=float, default=60, help="seconds; a case that takes longer is left out")
    a.add_argument("--work", default="/dev/shm/bbthumbs-bench")
    o = a.parse_args()
    os.makedirs(o.work, exist_ok=True)
    o.out = o.work + "/out"
    if o.tool != "-":
        shutil.copy(o.tool, o.work + "/bbthumbs")
    o.tool = o.work + "/bbthumbs"
    wanted = o.cases.split(";")
    if wanted == ["opponents"]:
        wanted = [n for n in CASES if not n.startswith(("bbthumbs", "exact"))]
    result = {"machine": platform.platform(), "cores": os.cpu_count(), "ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0], "runs": o.runs, "count": o.count, "width": o.width, "films": {}}
    for path in o.films:
        o.film = shlex.quote(path)
        o.seconds = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.split(",")[0])
        names = list(wanted)
        got, entry = {n: [] for n in names}, {}
        scripts = {}
        # What every command of ffmpeg should give: the key frame before each time, asked for one by one. Some commands give the
        # one behind the time in a few places, which is as good; some give too few or too many, which is not.
        run(CASES["20 singles, 4 at once"](o), o)
        right = pictures(o)
        for i in range(o.runs + 1):
            for n in list(names):
                scripts[n] = CASES[n](o)
                try:
                    r = run(scripts[n], o, watch=i == 0)
                except Failed as e:
                    if i or n.startswith("bbthumbs"):
                        raise
                    print("  %s is left out: %s" % (n, str(e)[:100]))
                    names.remove(n)
                    continue
                if i:
                    got[n].append(r)
                else:
                    got_now = pictures(o)
                    entry[n] = {"all_mb": r["all_mb"], "right": n.startswith("bbthumbs") or sum(got_now.get(x) == y for x, y in right.items())}
        name = os.path.basename(path)
        print("%s, %.1f s, %d MB" % (name, o.seconds, os.path.getsize(path) // 10**6), flush=True)
        for n in names:
            entry[n]["peak_mb"] = peak(scripts[n])
            w = [r["wall"] for r in got[n]]
            entry[n].update({"script": scripts[n].replace(o.film, "IN").replace(o.out, "OUT").replace(o.work + "/", ""), "median": st.median(w), "min": min(w), "max": max(w), "cpu": st.median(r["cpu"] for r in got[n]), "pictures": got[n][0]["pictures"], "runs": got[n]})
            e = entry[n]
            print("  %-30s %.3f s (%.3f to %.3f), cpu %.2f s, %d MB (all %d MB), %d pictures%s, %.2f of the first" % (n, e["median"], e["min"], e["max"], e["cpu"], e["peak_mb"], e["all_mb"], e["pictures"], "" if e["right"] is True or e["right"] == len(right) else " (%s)" % ("WRONG NUMBER" if e["pictures"] != o.count else "%d as asked for one by one" % e["right"]), e["median"] / entry[names[0]]["median"]), flush=True)
        result["films"][name] = {"seconds": o.seconds, "bytes": os.path.getsize(path), "cases": entry}
        with open(o.result, "w") as f:
            json.dump(result, f, indent=1)
    shutil.rmtree(o.out, ignore_errors=True)


main()
