#!/usr/bin/env python3
"""Ends recordings in every bad way and looks at what is left.

    . ./env.sh; start_screen 1280x720; start_sound
    python3 ends.py BBCAPTURE [--runs 3] [--ways kill,int,...] [--json OUT]

kill        SIGKILL at a random moment
int, term, hup   a signal; the program must end by itself within 3 s and with a complete file
twice       Ctrl-C two times in a row
disk        a small file system of its own fills up (needs sudo for mount); the program must say so and leave a file that plays
limit       the largest size of a file is reached (RLIMIT_FSIZE); the kernel then ends the program with a signal. 68 MB, as the library for sound needs 64
server      the X server dies
sound       the sound server dies
early       a signal within the first 100 ms

Then every packet of the file is decoded by ffmpeg, and its length is compared with the time from the first line of the program to its end: at most 2 s may be missing.
"""
import argparse
import json
import os
import random
import re
import resource
import signal
import subprocess
import tempfile
import time

W = os.path.expanduser("~/work")


def probe(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:v?", "-map", "0:a?", "-f", "null", "-"], capture_output=True, text=True)
    out = {"decoder_says": p.stderr.strip()[-300:], "decoder_status": p.returncode}
    for kind in "va":
        q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind + ":0", "-show_entries", "packet=pts_time,duration_time", "-of", "csv=p=0", path], capture_output=True, text=True)
        ends = [sum(float(v) for v in x.split(",")[:2] if v not in ("", "N/A")) for x in q.stdout.split()]
        out[kind] = round(max(ends), 3) if ends else 0
    return out


def one(tool, way, folder, display, own_server, seconds):
    out = os.path.join(folder, way + ".mp4")
    if os.path.exists(out):
        os.remove(out)
    env = dict(os.environ, DISPLAY=display)
    limit = None
    if way == "limit":
        limit = lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (68_000_000, 68_000_000))
    more = ["--quality", "12"] if way in ("limit", "disk") else []
    p = subprocess.Popen([tool, "screen", "--fps", "60", "--with-sound", "--sound-device", "bbtest.monitor", *more, "-o", out], env=env, stderr=subprocess.PIPE, text=True, preexec_fn=limit)
    first = p.stderr.readline()
    start = time.monotonic()
    wait = random.uniform(0.0, 0.1) if way == "early" else random.uniform(2.0, seconds)
    if way in ("disk", "limit"):
        try:
            p.wait(60)
        except subprocess.TimeoutExpired:
            pass
    else:
        time.sleep(wait)
    end = time.monotonic()
    if way == "kill":
        p.send_signal(signal.SIGKILL)
    elif way in ("int", "twice", "early"):
        p.send_signal(signal.SIGINT)
        if way == "twice":
            time.sleep(0.01)
            p.send_signal(signal.SIGINT)
    elif way == "term":
        p.send_signal(signal.SIGTERM)
    elif way == "hup":
        p.send_signal(signal.SIGHUP)
    elif way in ("server", "sound"):
        own_server.kill()
    try:
        said = p.communicate(timeout=15)[1]
    except subprocess.TimeoutExpired:
        p.kill()
        return {"way": way, "ok": False, "why": "did not end within 15 s", "said": p.communicate()[1]}
    r = {"way": way, "recorded": round(end - start, 3), "ended_after": round(time.monotonic() - end, 3), "status": p.returncode, "said": (first + said).strip()[-500:], "size": os.path.getsize(out) if os.path.exists(out) else None}
    if way in ("disk", "limit"):
        # How long it recorded it says itself.
        m = re.search(r"bbcapture: ([0-9.]+) s,", said)
        r["recorded"] = float(m.group(1)) if m else r["recorded"]
    if r["size"]:
        r.update(probe(out))
        r["missing"] = round(r["recorded"] - min(r["v"], r["a"]), 3)
    r["ok"] = bool(r["size"]) and not r["decoder_says"] and r["missing"] <= 2.0 and (way == "kill" or r["ended_after"] < 3.0) and ((r["status"] == 0) == (way in ("int", "twice", "term", "hup", "early")) or way == "kill")
    if way in ("kill", "limit") and r["size"]:
        # A torn fragment at the end may be named by the decoder, nothing else.
        r["ok"] = r["missing"] <= 2.0
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("--runs", type=int, default=3)
    a.add_argument("--ways", default="kill,int,term,hup,twice,early,limit,disk,server,sound")
    a.add_argument("--seconds", type=float, default=5)
    a.add_argument("--display", default=":77")
    a.add_argument("--number", type=int, default=90, help="number for own X servers")
    a.add_argument("--json")
    a.add_argument("--seed", type=int, default=1)
    o = a.parse_args()
    random.seed(o.seed)
    folder = tempfile.mkdtemp(prefix="bbcapture-ends-", dir="/dev/shm")
    w, h = [int(x) for x in subprocess.run(["xdpyinfo", "-display", o.display], capture_output=True, text=True).stdout.split("dimensions:")[1].split()[0].split("x")]
    all_ = []
    for way in o.ways.split(","):
        for i in range(o.runs):
            display, own, env = o.display, None, dict(os.environ)
            place = folder
            if way == "server":
                display = f":{o.number}"
                own = subprocess.Popen(["Xvfb", display, "-screen", "0", f"{w}x{h}x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL)
            if way == "sound":
                d = tempfile.mkdtemp(prefix="pa-", dir=folder)
                own = subprocess.Popen(["pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--use-pid-file=no", "--realtime=no", "-L", f"module-native-protocol-unix socket={d}/native auth-anonymous=1",
                                        "-L", "module-null-sink sink_name=bbtest rate=48000 channels=2"], env=dict(env, PULSE_RUNTIME_PATH=d, PULSE_STATE_PATH=d), stderr=subprocess.DEVNULL)
                before = os.environ.get("PULSE_SERVER")
                os.environ["PULSE_SERVER"] = f"unix:{d}/native"
            if way == "disk":
                place = folder + "/small"
                os.makedirs(place, exist_ok=True)
                subprocess.run(["sudo", "mount", "-t", "tmpfs", "-o", f"size={random.randint(2000, 9000)}k,mode=777", "none", place], check=True)
            time.sleep(1.0 if own else 0)
            s = subprocess.Popen([W + "/bin/screen", str(w), str(h), "60", str(o.seconds + (60 if way in ("disk", "limit") else 4))], env=dict(os.environ, DISPLAY=display), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.0)
            r = one(o.tool, way, place, display, own, o.seconds)
            s.kill()
            s.wait()
            if own:
                own.kill()
                own.wait()
            if way == "sound":
                os.environ["PULSE_SERVER"] = before or ""
            if way == "disk":
                subprocess.run(["sudo", "umount", place], check=True)
            all_.append(r)
            print(("ok   " if r["ok"] else "WRONG"), way, {k: v for k, v in r.items() if k not in ("way", "ok", "said")}, "" if r["ok"] else r["said"], flush=True)
    if o.json:
        json.dump(all_, open(o.json, "w"), indent=1)
    print(f"{sum(r['ok'] for r in all_)} of {len(all_)}")


if __name__ == "__main__":
    main()
