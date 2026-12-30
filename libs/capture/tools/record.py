#!/usr/bin/env python3
"""Records the test picture with ffmpeg and with bbcapture, in turns, and counts lost pictures, processor time and memory.

    . ./env.sh; start_screen 1920x1080; start_sound
    python3 record.py OUT.json --cases "ff usual,bb" [--clips drawn,wiki] [--seconds 12] [--runs 1] [--tool bbcapture] [--ffmpeg PATH]

For each run screen.c and beep.c start first and end last; the recorder runs in between and is stopped by its own --time. Processor time is that of the
recorder's process with all its children; that of the X server in the same time is given beside it, because a recorder makes it work too.
Nothing else may run on the machine.
"""
import argparse
import json
import os
import statistics as st
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TICK = os.sysconf("SC_CLK_TCK")


def grab(o, *more):
    return [o.ffmpeg, "-v", "error", "-nostdin", *more, "-f", "x11grab", "-framerate", str(o.fps), "-video_size", o.size, "-i", o.display]


def pulse(o):
    return ["-f", "pulse", "-i", o.sound] if o.sound else []


def x264(*video, before=(), sound=(), queue=False):
    q = ["-thread_queue_size", "512"] if queue else []

    def command(o, out):
        return grab(o, *before, *q) + (q + pulse(o) if o.sound else []) + ["-c:v", "libx264", "-preset", "ultrafast", *video] + (["-c:a", "aac", "-b:a", "128k", *sound] if o.sound else []) + ["-t", str(o.seconds), "-y", out]
    return command


def own(*more):
    def command(o, out):
        return [o.tool, "screen", "--display", o.display, "--fps", str(o.fps), "--time", str(o.seconds), *(["--with-sound", "--sound-device", o.sound] if o.sound else []), *more, "-o", out]
    return command


CASES = {
    "ff usual": x264(),
    "ff qp": x264("-qp", "26"),
    "ff qp nv12": x264("-qp", "26", "-pix_fmt", "nv12"),
    "ff qp queue": x264("-qp", "26", queue=True),
    "ff qp 4 threads": x264("-qp", "26", "-threads", "4"),
    "ff qp 5 threads": x264("-qp", "26", "-threads", "5"),
    "ff qp fast colour": x264("-qp", "26", "-sws_flags", "fast_bilinear"),
    "ff qp nv12 fast": x264("-qp", "26", "-pix_fmt", "nv12", "-sws_flags", "fast_bilinear"),
    "ff qp zerolatency": x264("-qp", "26", "-tune", "zerolatency"),
    "ff qp no lookahead": x264("-qp", "26", "-x264-params", "rc-lookahead=0:sync-lookahead=0"),
    "ff qp fast aac": x264("-qp", "26", sound=("-aac_coder", "fast")),
    "ff qp all fast": x264("-qp", "26", "-pix_fmt", "nv12", "-sws_flags", "fast_bilinear", sound=("-aac_coder", "fast")),
    "ff qp rgb": lambda o, out: [("libx264rgb" if x == "libx264" else x) for x in x264("-qp", "26")(o, out)],
    "bb": own(),
    "bb before": lambda o, out: [o.before if x == o.tool else x for x in own()(o, out)],
    "bb 1 thread": own("--threads", "1"),
    "bb 2 threads": own("--threads", "2"),
    "bb 3 threads": own("--threads", "3"),
}


def cpu_of(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            x = f.read().rsplit(")", 1)[1].split()
        return (int(x[11]) + int(x[12])) / TICK
    except OSError:
        return 0.0


def server_pid(display):
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                c = open(f"/proc/{p}/cmdline").read().split("\0")
            except OSError:
                continue
            if os.path.basename(c[0]) == "Xvfb" and display in c:
                return int(p)
    return 0


def steal():
    with open("/proc/stat") as f:
        return int(f.readline().split()[8]) / TICK


def run(o, case, clip, out):
    if os.path.exists(out):
        os.remove(out)
    w, h = o.size.split("x")
    env = dict(os.environ, DISPLAY=o.display)
    source = [o.screen, w, h, str(o.rate), str(o.seconds + 3)] + ([f"{o.media}/{clip}.bgrx"] if clip != "drawn" else [])
    s = subprocess.Popen(source, env=env, stdout=subprocess.PIPE, text=True)
    b = subprocess.Popen([o.beep, o.sound.replace(".monitor", ""), str(o.seconds + 3)], env=env) if o.sound else None
    time.sleep(1.5)
    server, taken = server_pid(o.display), steal()
    before, start = cpu_of(server), time.perf_counter()
    p = subprocess.Popen(CASES[case](o, out), stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env)
    said = p.stderr.read().decode(errors="replace")
    _, status, use = os.wait4(p.pid, 0)
    took = time.perf_counter() - start
    r = {"case": case, "clip": clip, "status": status, "wall": round(took, 2), "cpu": round(use.ru_utime + use.ru_stime, 2), "server_cpu": round(cpu_of(server) - before, 2),
         "rss_mb": round(use.ru_maxrss / 1024), "steal": round(steal() - taken, 2), "bytes": os.path.getsize(out) if os.path.exists(out) else 0}
    r["cpu_per_second"] = round(r["cpu"] / o.seconds, 4)
    shown, _ = s.communicate()
    r["shown"] = shown.strip()
    if b:
        b.wait()
    if status or "bb" in case:
        r["said"] = said.strip()[-400:]
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("--cases", default="ff usual,ff qp")
    a.add_argument("--clips", default="drawn")
    a.add_argument("--seconds", type=int, default=12)
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--warm", type=int, default=0)
    a.add_argument("--fps", type=int, default=60)
    a.add_argument("--rate", type=float, default=60)
    a.add_argument("--size", default="1920x1080")
    a.add_argument("--display", default=":77")
    a.add_argument("--sound", default="bbtest.monitor")
    a.add_argument("--tool", default="bbcapture")
    a.add_argument("--before", default="", help="an earlier version, for the case 'bb before'")
    a.add_argument("--ffmpeg", default="ffmpeg")
    a.add_argument("--bin", default=os.path.expanduser("~/work/bin"))
    a.add_argument("--media", default=os.path.expanduser("~/work/media"))
    a.add_argument("--work", default="/dev/shm")
    a.add_argument("--keep", action="store_true")
    o = a.parse_args()
    o.screen, o.beep = o.bin + "/screen", o.bin + "/beep"
    all_ = []
    for i in range(-o.warm, o.runs):
        for clip in o.clips.split(","):
            cases = o.cases.split(",")
            for case in cases[i % len(cases):] + cases[:i % len(cases)]:
                out = f"{o.work}/bbcapture-{case.replace(' ', '_')}-{clip}{'-' + str(i) if o.keep else ''}.mp4"
                r = run(o, case, clip, out)
                c = subprocess.run([sys.executable, HERE + "/count.py", out, "--rate", str(o.rate)] + (["--sound", "--start", r["shown"].split()[1]] if o.sound and r["shown"] else []), capture_output=True, text=True)
                r["count"] = json.loads(c.stdout) if c.stdout.strip() else {"failed": c.stderr[-300:]}
                r["run"] = i
                if not o.keep and os.path.exists(out):
                    os.remove(out)
                print(json.dumps(r), flush=True)
                if i >= 0:
                    all_.append(r)
    with open(o.out, "w") as f:
        json.dump(all_, f, indent=1)
    print(f"{'case':22}{'clip':10}{'cpu s/s':>9}{'server':>8}{'lost %':>8}{'MB':>6}")
    for case in o.cases.split(","):
        for clip in o.clips.split(","):
            x = [r for r in all_ if r["case"] == case and r["clip"] == clip]
            print(f"{case:22}{clip:10}{st.median(r['cpu_per_second'] for r in x):9.3f}{st.median(r['server_cpu'] / o.seconds for r in x):8.3f}"
                  f"{st.median(r['count'].get('lost_percent', 100) for r in x):8.2f}{st.median(r['rss_mb'] for r in x):6.0f}")


if __name__ == "__main__":
    main()
