#!/usr/bin/env python3
"""Checks what a recording shows, each part on an X server (Xvfb) or sound server of its own, all at the same time.

    python3 look.py BBCAPTURE [--only NAME,...] [--json OUT]

colours   coloured fields: each must come back within 3 steps, at two places of the screen (--at)
pointer   a still screen and a pointer that moves: the recording is compared with pictures that ffmpeg's x11grab takes with the pointer at the same places
still     nothing changes: how many pictures are encoded, and the processor time
cookie    a server that wants a secret from an authority file; without it bbcapture must be refused
resize    the screen becomes smaller during the recording: a clear message and a file that plays
stopped   SIGSTOP for 3 s and SIGCONT (Ctrl-Z and fg): the file goes on and keeps the time
pipewire  sound from a null device of PipeWire instead of PulseAudio
partial   a small window that changes 30 times a second on a large still screen, with --fps 60
"""
import argparse
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count

BIN = os.path.expanduser("~/work/bin")


class Server:
    def __init__(self, number, size, *more):
        self.name = f":{number}"
        self.p = subprocess.Popen(["Xvfb", self.name, "-screen", "0", size + "x24", "-nolisten", "tcp", *more], stderr=subprocess.DEVNULL)
        for _ in range(100):
            if os.path.exists(f"/tmp/.X11-unix/X{number}"):
                break
            time.sleep(0.05)
        time.sleep(0.3)
        self.env = dict(os.environ, DISPLAY=self.name)

    def run(self, *c, **k):
        return subprocess.run(c, env=self.env, capture_output=True, text=True, **k)

    def close(self):
        self.p.kill()
        self.p.wait()


def frames(path, w, h, n=None):
    c = ["ffmpeg", "-v", "error", "-i", path] + (["-frames:v", str(n)] if n else []) + ["-fps_mode", "passthrough", "-sws_flags", "accurate_rnd+full_chroma_int", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    return np.frombuffer(subprocess.run(c, capture_output=True).stdout, np.uint8).reshape(-1, h, w, 3)


def record(o, s, out, *more, seconds=2, wait=True, env=None):
    p = subprocess.Popen([o.tool, "screen", "--fps", "30", "--time", str(seconds), "-o", out, *more], env=env or s.env, stderr=subprocess.PIPE, text=True)
    if not wait:
        return p
    said = p.communicate(timeout=30)[1]
    return p.returncode, said


def colours(o, d):
    s = Server(81, "800x600")
    try:
        os.environ.setdefault("X", "")
        want = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 255, 255), (0, 0, 0), (17, 130, 200), (200, 100, 30)]
        ps = [subprocess.Popen(["ffplay", "-v", "error", "-noborder"], env=s.env, stderr=subprocess.DEVNULL) for _ in range(0)]
        raw = np.zeros((600, 800, 4), np.uint8)
        for i, (r, g, b) in enumerate(want):
            raw[(i // 4) * 300:(i // 4) * 300 + 300, (i % 4) * 200:(i % 4) * 200 + 200] = (b, g, r, 0)
        # screen.c needs a wider screen, so the picture is put up with xsetroot's bigger brother: an XWD file and xwud.
        import struct
        head = struct.pack(">25I", 100 + 8, 7, 2, 24, 800, 600, 0, 0, 32, 0, 32, 32, 3200, 4, 0xFF0000, 0xFF00, 0xFF, 8, 256, 0, 800, 600, 0, 0, 0) + b"colours\0"
        open(d + "/c.xwd", "wb").write(head + raw.tobytes())
        q = subprocess.Popen(["xwud", "-in", d + "/c.xwd", "-geometry", "800x600+0+0"], env=s.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(1)
        worst = 0
        for at, size in ((0, 0), (800, 600)), ((150, 200), (500, 260)):
            code, said = record(o, s, d + "/c.mp4", "--no-pointer", "--quality", "12", "--size", f"{size[0]}x{size[1]}", "--at", f"{at[0]},{at[1]}", seconds=0.5)
            if code:
                return False, said
            f = frames(d + "/c.mp4", *size, 1)[0]
            for i, c in enumerate(want):
                x, y = (i % 4) * 200 + 100 - at[0], (i // 4) * 300 + 150 - at[1]
                if 0 <= x < size[0] and 0 <= y < size[1]:
                    worst = max(worst, int(np.abs(f[y, x].astype(int) - np.array(c)).max()))
        q.kill()
        return worst <= 3, f"largest difference {worst}"
    finally:
        s.close()


def pointer(o, d):
    s = Server(82, "640x480")
    try:
        s.run("xsetroot", "-solid", "#306090", "-cursor_name", "left_ptr")
        places = [(100, 100), (301, 203), (0, 0), (639, 479), (320, 5)]
        s.run("xdotool", "mousemove", "20", "300")
        p = record(o, s, d + "/p.mp4", "--quality", "12", seconds=4, wait=False)
        time.sleep(0.5)
        want = []
        for x, y in places:
            s.run("xdotool", "mousemove", str(x), str(y))
            time.sleep(0.2)
            s.run("ffmpeg", "-v", "error", "-y", "-f", "x11grab", "-video_size", "640x480", "-i", s.name, "-frames:v", "1", d + "/w.png")
            want.append(np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", d + "/w.png", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout, np.uint8).reshape(480, 640, 3))
        said = p.communicate(timeout=20)[1]
        f = frames(d + "/p.mp4", 640, 480)
        off = []
        for w in want:
            # Brightness, as colours are halved; the best picture must be close everywhere.
            g = w.astype(float) @ [0.299, 0.587, 0.114]
            off.append(min(float(np.abs(x.astype(float) @ [0.299, 0.587, 0.114] - g).max()) for x in f))
        plain = max(float(np.abs(w.astype(float) - want[0]).max()) for w in want[1:])
        return p.returncode == 0 and max(off) < 40 and plain > 60, f"largest difference of a pixel for each place {[round(x) for x in off]}, pictures {len(f)}; the pointer itself changes pixels by {plain:.0f}"
    finally:
        s.close()


def still(o, d):
    s = Server(83, "1920x1080")
    try:
        p = record(o, s, d + "/s.mp4", "--fps", "60", seconds=6, wait=False)
        said = p.stderr.read()
        _, status, use = os.wait4(p.pid, 0)
        p.returncode = 0
        n = int(re.search(r", (\d+) pictures in", said).group(1))
        end = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", d + "/s.mp4"], capture_output=True, text=True).stdout)
        return status == 0 and n <= 8 and abs(end - 6) < 0.05, f"{n} pictures in 6 s, {use.ru_utime + use.ru_stime:.2f} s of processor time, file {os.path.getsize(d + '/s.mp4')} bytes and {end} s long"
    finally:
        s.close()


def cookie(o, d):
    secret = secrets.token_hex(16)
    host = open("/proc/sys/kernel/hostname").read().strip()
    a = d + "/auth"
    subprocess.run(["xauth", "-f", a, "add", f"{host}/unix:84", "MIT-MAGIC-COOKIE-1", secret], capture_output=True)
    s = Server(84, "640x480", "-auth", a)
    try:
        good, said = record(o, s, d + "/a.mp4", seconds=0.5, env=dict(s.env, XAUTHORITY=a))
        none, words = record(o, s, d + "/b.mp4", seconds=0.5, env=dict(s.env, XAUTHORITY="/nonexistent"))
        return good == 0 and none == 1 and not os.path.exists(d + "/b.mp4"), f"with the secret status {good}, without {none}: {words.strip()}"
    finally:
        s.close()


def resize(o, d):
    s = Server(85, "1280x720")
    try:
        p = record(o, s, d + "/r.mp4", "--every", seconds=5, wait=False)
        time.sleep(1.5)
        x = s.run("xrandr", "--fb", "640x480")
        said = p.communicate(timeout=20)[1]
        n = len(frames(d + "/r.mp4", 1280, 720))
        return p.returncode == 1 and n > 20 and "no longer on it" in said, f"{x.stderr.strip()} status {p.returncode}, {n} pictures: {said.strip().splitlines()[-1]}"
    finally:
        s.close()


def stopped(o, d):
    s = Server(86, "1280x720")
    try:
        q = subprocess.Popen([BIN + "/screen", "1280", "720", "30", "9"], env=s.env, stdout=subprocess.DEVNULL)
        time.sleep(1)
        p = record(o, s, d + "/z.mp4", seconds=6, wait=False)
        time.sleep(1.5)
        p.send_signal(signal.SIGSTOP)
        time.sleep(3)
        p.send_signal(signal.SIGCONT)
        said = p.communicate(timeout=20)[1]
        q.kill()
        above = np.concatenate([x[0] for x in count.strips(d + "/z.mp4", "ffmpeg", 1280, 720)])
        n, t = count.numbers(above), count.times(d + "/z.mp4")
        e = (t - n / 30) * 1000
        gap = float(np.diff(t).max())
        return p.returncode == 0 and 2.8 < gap < 3.3 and abs(e - np.median(e)).max() < 60, f"longest gap {gap:.2f} s, times of the pictures off by at most {abs(e - np.median(e)).max():.0f} ms"
    finally:
        s.close()


PIPES = """
pipewire 2>/dev/null & A=$!; sleep .7; wireplumber >/dev/null 2>&1 & B=$!; sleep 1; pipewire-pulse 2>/dev/null & C=$!; sleep 1
export PULSE_SERVER=unix:$XDG_RUNTIME_DIR/pulse/native
pactl load-module module-null-sink sink_name=bbpipe >/dev/null; sleep .5
paplay --device=bbpipe $1/beeps.wav & P=$!; sleep 1
timeout 9 $2 sound --sound-device bbpipe.monitor --time 5 -o $1/w.m4a; $2 list
kill $P $C $B $A
"""


def pipewire(o, d):
    import wave
    t = np.arange(48000 * 8)
    x = (np.where(t % 48000 < 4800, 0.5 * np.sin(2 * np.pi * 1000 * t / 48000), 0) * 32767).astype("<i2")
    with wave.open(d + "/beeps.wav", "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(48000), w.writeframes(x.tobytes())
    env = dict(os.environ, XDG_RUNTIME_DIR=d, PULSE_RUNTIME_PATH=d + "/pulse")
    env.pop("PULSE_SERVER", None)
    with open(d + "/log", "w") as log:
        subprocess.run(["timeout", "-k", "1", "25", "dbus-run-session", "--", "bash", "-c", PIPES, "pipes", d, o.tool], env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    said = open(d + "/log").read()
    if not os.path.exists(d + "/w.m4a"):
        return False, said[-400:]
    step = np.diff(count.beeps(d + "/w.m4a", "ffmpeg"))
    return len(step) >= 3 and abs(step - 1).max() < 0.009 and "bbpipe.monitor" in said, f"beeps {[round(float(x), 4) for x in step]} s apart; " + [x for x in said.splitlines() if x.startswith("bbcapture:")][-1]


def partial(o, d):
    s = Server(87, "1920x1080")
    try:
        q = subprocess.Popen([BIN + "/screen", "1024", "256", "30", "9"], env=s.env, stdout=subprocess.DEVNULL)
        time.sleep(1)
        p = record(o, s, d + "/q.mp4", "--fps", "60", seconds=5, wait=False)
        said = p.stderr.read()
        _, status, use = os.wait4(p.pid, 0)
        p.returncode = 0
        q.kill()
        n = int(re.search(r", (\d+) pictures in", said).group(1))
        above = np.concatenate([x[0] for x in count.strips(d + "/q.mp4", "ffmpeg", 1920, 1080)])
        u = np.unique(count.numbers(above))
        lost = int(u[-1] - u[0] + 1 - len(u))
        return status == 0 and n < 175 and lost == 0, f"{n} pictures in 5 s, {lost} lost, {use.ru_utime + use.ru_stime:.2f} s of processor time"
    finally:
        s.close()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("--only", default="colours,pointer,still,cookie,resize,stopped,pipewire,partial")
    a.add_argument("--json")
    o = a.parse_args()
    out = {}

    def go(name):
        with tempfile.TemporaryDirectory(prefix="bblook-", dir="/dev/shm") as d:
            try:
                out[name] = globals()[name](o, d)
            except Exception as e:
                out[name] = (False, repr(e))

    t = [threading.Thread(target=go, args=(n,)) for n in o.only.split(",")]
    [x.start() for x in t]
    [x.join() for x in t]
    for n in o.only.split(","):
        print("ok   " if out[n][0] else "WRONG", n + ":", out[n][1])
    if o.json:
        json.dump({k: {"ok": bool(v[0]), "said": v[1]} for k, v in out.items()}, open(o.json, "w"), indent=1)


if __name__ == "__main__":
    main()
