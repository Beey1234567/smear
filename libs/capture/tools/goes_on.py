#!/usr/bin/env python3
"""Does harmless things to a running recording. None may end it: the status must be 0, the file must play and have the length that was asked for.

    python3 goes_on.py BBCAPTURE [--only NAME,...] [--pause 60] [--json OUT]        # the camera needs /dev/video10, see camera.py

server      the X server is stopped (SIGSTOP) for --pause s, and goes on; with sound
sound       the sound server is stopped as long
program     bbcapture itself is stopped as long, with sound
machine     all three and the programs that draw and play are stopped, as when a virtual machine is paused
flicker     bbcapture gets SIGSTOP and SIGCONT 200 times
idle        sound of a loudspeaker on which nothing plays
suspended   the sound device is suspended for 5 s and comes back
moved       the default device of the sound server is another one all of a sudden
nopointer   a screen without a pointer
refuses     an X server that refuses every third picture with an error, though the screen is there, and has no pointer (made up)
late        an X server that answers each request after 0.3 s, and once after 6 s (made up)
silent      the camera stops for 10 s and goes on
never       the camera sends nothing for 7 s at first
damaged     the camera sends 150 JPEG images in a row that are no images, then good ones again
And these must end it, within 3 s and with a file that plays:
dead        the X server is killed
"""
import argparse
import json
import os
import random
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ends
import hostile

BIN = os.path.expanduser("~/work/bin")
QUIET = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


class Place:
    """A screen and a sound server of its own."""

    def __init__(self, d, number, beep=True, draw=True, sinks=1, seconds=100, x=()):
        self.d, self.ps = d, []
        os.makedirs(d + "/pa", exist_ok=True)
        self.env = dict(os.environ, DISPLAY=f":{number}", PULSE_SERVER=f"unix:{d}/pa/native", PULSE_RUNTIME_PATH=d + "/pa", PULSE_STATE_PATH=d + "/pa", XDG_RUNTIME_DIR=d)
        self.x = subprocess.Popen(["Xvfb", f":{number}", *(() if "-screen" in x else ("-screen", "0", "1280x720x24")), "-nolisten", "tcp", *x], **QUIET)
        sink = [y for i in range(sinks) for y in ("-L", f"module-null-sink sink_name=bbtest{i or ''} rate=48000 channels=2")]
        self.pa = subprocess.Popen(["pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--use-pid-file=no", "--realtime=no", "-L", f"module-native-protocol-unix socket={d}/pa/native auth-anonymous=1", *sink], env=self.env, **QUIET)
        for _ in range(100):
            if os.path.exists(f"/tmp/.X11-unix/X{number}") and os.path.exists(d + "/pa/native"):
                break
            time.sleep(0.05)
        time.sleep(0.5)
        self.ps = [self.x, self.pa]
        self.others = []
        if draw:
            self.others.append(subprocess.Popen([BIN + "/screen", "1280", "720", "60", str(seconds)], env=self.env, **QUIET))
        if beep:
            self.others.append(subprocess.Popen([BIN + "/beep", "bbtest", str(seconds)], env=self.env, **QUIET))
        time.sleep(0.7)

    def record(self, o, seconds, *more, what="screen"):
        self.out = self.d + "/out.mp4"
        self.p = subprocess.Popen([o.tool, what, "--fps", "60", "--time", str(seconds), "-o", self.out, *more], env=self.env, stderr=subprocess.PIPE, text=True)
        self.start = time.monotonic()
        return self.p

    def close(self):
        for p in self.others + self.ps:
            p.kill()
            p.wait()


def judge(place, seconds, sound=True, more=20):
    try:
        said = place.p.communicate(timeout=seconds + more)[1]
    except subprocess.TimeoutExpired:
        place.p.kill()
        return False, "did not end: " + place.p.communicate()[1][-300:]
    r = ends.probe(place.out) if os.path.exists(place.out) else {"v": 0, "a": 0, "decoder_says": "no file"}
    ok = place.p.returncode == 0 and not r["decoder_says"] and abs(r["v"] - seconds) < 0.1 and (not sound or abs(r["a"] - seconds) < 0.1)
    return ok, f"status {place.p.returncode}, picture {r['v']} s, sound {r['a']} s, {r['decoder_says'][:200]} | {said.strip().splitlines()[-1][:330]}"


def stopping(o, d, number, who):
    s = Place(d, number, seconds=o.pause + 14)
    try:
        s.record(o, o.pause + 8, "--with-sound", "--sound-device", "bbtest.monitor")
        time.sleep(3)
        them = who(s)
        for p in them:
            p.send_signal(signal.SIGSTOP)
        time.sleep(o.pause)
        for p in them:
            p.send_signal(signal.SIGCONT)
        return judge(s, o.pause + 8)
    finally:
        s.close()


def server(o, d):
    return stopping(o, d, 31, lambda s: [s.x])


def sound(o, d):
    return stopping(o, d, 32, lambda s: [s.pa])


def program(o, d):
    return stopping(o, d, 33, lambda s: [s.p])


def machine(o, d):
    return stopping(o, d, 34, lambda s: [s.p, s.x, s.pa] + s.others)


def flicker(o, d):
    s = Place(d, 35, seconds=20)
    try:
        p = s.record(o, 8, "--with-sound", "--sound-device", "bbtest.monitor")
        time.sleep(0.5)
        for _ in range(200):
            p.send_signal(signal.SIGSTOP)
            time.sleep(random.uniform(0, 0.02))
            p.send_signal(signal.SIGCONT)
            time.sleep(random.uniform(0, 0.02))
        return judge(s, 8)
    finally:
        s.close()


def idle(o, d):
    s = Place(d, 36, beep=False, seconds=12)
    try:
        s.record(o, 6, "--with-sound", "--sound-device", "bbtest.monitor")
        return judge(s, 6)
    finally:
        s.close()


def suspended(o, d):
    s = Place(d, 37, seconds=16)
    try:
        s.record(o, 11, "--with-sound", "--sound-device", "bbtest.monitor")
        time.sleep(2)
        for state in "1", "0":
            subprocess.run(["pactl", "suspend-sink", "bbtest", state], env=s.env, **QUIET)
            subprocess.run(["pactl", "suspend-source", "bbtest.monitor", state], env=s.env, **QUIET)
            time.sleep(5 if state == "1" else 0)
        return judge(s, 11)
    finally:
        s.close()


def moved(o, d):
    s = Place(d, 38, sinks=2, seconds=12)
    try:
        subprocess.run(["pactl", "set-default-sink", "bbtest"], env=s.env, **QUIET)
        s.record(o, 6, "--with-sound")
        time.sleep(2)
        subprocess.run(["pactl", "set-default-sink", "bbtest1"], env=s.env, **QUIET)
        n = subprocess.run(["pactl", "list", "short", "source-outputs"], env=s.env, capture_output=True, text=True).stdout.split()
        q = subprocess.run(["pactl", "move-source-output", n[0], "bbtest1.monitor"], env=s.env, capture_output=True, text=True)
        ok, words = judge(s, 6)
        return ok and q.returncode == 0, words
    finally:
        s.close()


def nopointer(o, d):
    s = Place(d, 39, seconds=8, x=("-nocursor",))
    try:
        s.record(o, 3)
        return judge(s, 3, sound=False)
    finally:
        s.close()


def made_up(o, d, number, seconds, refuse, wait):
    """A server like that of hostile.py that tells no lies, but refuses or takes its time."""
    path = f"/tmp/.X11-unix/X{number}"
    if os.path.exists(path):
        os.remove(path)
    r = random.Random(number)
    liar = hostile.Liar(path, r, 0.0)
    state = {"pictures": 0}

    def send(self, c, code, minor, seq, d):
        if code == 130 and minor == 4:
            state["pictures"] += 1
            time.sleep(wait(state["pictures"]))
            if refuse and state["pictures"] % 3 == 0:
                d = struct.pack("<BBHIHB21x", 0, r.choice([8, 10, 11]), seq & 0xFFFF, 0, 4, 130)
        if refuse and code == 138 and minor == 4:
            d = struct.pack("<BBHIHB21x", 0, 6, seq & 0xFFFF, 0, 4, 138)
        c.sendall(d)

    hostile_send = send

    def serve():
        c, _ = liar.s.accept()

        def read(n):
            b = b""
            while len(b) < n:
                x = c.recv(n - len(b))
                if not x:
                    raise OSError
                b += x
            return b
        h = read(12)
        a, b = struct.unpack("<HH", h[6:10])
        read((a + 3) // 4 * 4 + (b + 3) // 4 * 4)
        c.sendall(hostile.welcome())
        seq = 0
        while True:
            h = read(4)
            body = read(struct.unpack("<H", h[2:])[0] * 4 - 4)
            seq += 1
            code, minor = h[0], h[1]
            plain = lambda rest: struct.pack("<BBHI", 1, 24, seq & 0xFFFF, max(0, len(rest) - 24 + 3) // 4) + rest.ljust(24, b"\0")
            if code == 98:
                x = hostile.CODES.get(body[4:4 + struct.unpack("<H", body[:2])[0]])
                hostile_send(liar, c, code, minor, seq, plain(bytes([1, x[0], x[1], 0]) if x else bytes(4)))
            elif code == 14:
                hostile_send(liar, c, code, minor, seq, plain(struct.pack("<IhhHH", 700, 0, 0, hostile.W, hostile.H)))
            elif code == 130 and minor in (0, 4) or code in (138, 143) and minor == 0:
                hostile_send(liar, c, code, minor, seq, plain(struct.pack("<II", 1, 6)))
            elif code == 138 and minor == 4:
                hostile_send(liar, c, code, minor, seq, plain(struct.pack("<hhHHHHI8x", 5, 5, 8, 8, 0, 0, 1) + b"\xff" * 256))
            elif code == 143 and minor in (1, 3):
                hostile_send(liar, c, code, minor, seq, struct.pack("<BBHIIIHHHHHHHH", 91, 3, seq & 0xFFFF, 700, 1, 1, 0, 0, hostile.W, hostile.H, 0, 0, hostile.W, hostile.H))

    def run():
        try:
            serve()
        except OSError:
            pass
    threading.Thread(target=run, daemon=True).start()
    out = d + "/out.mp4"
    p = subprocess.run([o.tool, "screen", "--display", f":{number}", "--fps", "60", "--time", str(seconds), "-o", out], capture_output=True, text=True, timeout=seconds + 20)
    liar.s.close()
    q = ends.probe(out)
    n = int(re.search(r", (\d+) pictures in", p.stderr).group(1)) if p.returncode == 0 else 0
    return p.returncode == 0 and not q["decoder_says"] and abs(q["v"] - seconds) < 0.1 and n > 3, f"status {p.returncode}, {n} pictures of {state['pictures']} asked for, {q['v']} s | {p.stderr.strip().splitlines()[-1][:300]}"


def refuses(o, d):
    return made_up(o, d, 40, 4, True, lambda n: 0)


def late(o, d):
    return made_up(o, d, 41, 12, False, lambda n: 6 if n == 6 else 0.3)


def feeder(kind="yuyv422", w=1280, h=720):
    codec = ["-c:v", "mjpeg", "-q:v", "3", "-pix_fmt", "yuvj420p"] if kind == "mjpeg" else ["-pix_fmt", kind]
    return subprocess.Popen(["ffmpeg", "-v", "error", "-re", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30", *codec, "-f", "v4l2", "/dev/video10"], stdin=subprocess.DEVNULL, **QUIET)


def camera(o, d, seconds, act, first=None, kind="yuyv422"):
    class S:
        pass
    s = S()
    s.f = first() if first else feeder(kind)
    time.sleep(1.2)
    s.out = d + "/out.mp4"
    s.p = subprocess.Popen([o.tool, "camera", "--device", "/dev/video10", "--fps", "30", "--time", str(seconds), "-o", s.out], stderr=subprocess.PIPE, text=True)
    try:
        act(s)
        return judge(s, seconds, sound=False)
    finally:
        s.f.kill()
        s.f.wait()


CAMERA = threading.Lock()


def silent(o, d):
    def act(s):
        time.sleep(3)
        s.f.send_signal(signal.SIGSTOP)
        time.sleep(10)
        s.f.send_signal(signal.SIGCONT)
    with CAMERA:
        return camera(o, d, 16, act)


def never(o, d):
    def first():
        f = feeder()
        time.sleep(1)
        f.send_signal(signal.SIGSTOP)
        return f

    def act(s):
        time.sleep(7)
        s.f.send_signal(signal.SIGCONT)
    with CAMERA:
        ok, words = camera(o, d, 12, act, first)
        # The file begins at the first picture's time, so only its end counts.
        return ok, words


def damaged(o, d):
    good = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x480:r=30", "-frames:v", "1", "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-f", "image2pipe", "-"], capture_output=True).stdout

    def first():
        code = """
import fcntl, os, struct, sys, time
good = open(sys.argv[1], 'rb').read()
f = os.open('/dev/video10', os.O_RDWR)
b = bytearray(208); struct.pack_into('<I', b, 0, 2); struct.pack_into('<IIIIII', b, 8, 640, 480, 0x47504A4D, 1, 0, 640 * 480 * 2)
fcntl.ioctl(f, 0xC0D05605, b)
for n in range(600):
    d = good if n < 90 or n >= 240 else b'\\xff\\xd8' + os.urandom(5000)
    os.write(f, d + bytes(640 * 480 * 2 - len(d)) if len(d) < 640 * 480 * 2 else d)
    time.sleep(1 / 30)
"""
        open(d + "/w.py", "w").write(code)
        open(d + "/good.jpg", "wb").write(good)
        return subprocess.Popen([sys.executable, d + "/w.py", d + "/good.jpg"], stdin=subprocess.DEVNULL, **QUIET)
    with CAMERA:
        return camera(o, d, 9, lambda s: None, first)


def dead(o, d):
    s = Place(d, 42, seconds=12)
    try:
        p = s.record(o, 10, "--with-sound", "--sound-device", "bbtest.monitor")
        time.sleep(3)
        s.x.kill()
        t = time.monotonic()
        said = p.communicate(timeout=15)[1]
        took, r = time.monotonic() - t, ends.probe(s.out)
        return p.returncode == 1 and took < 3 and r["v"] > 2.5 and not r["decoder_says"], f"status {p.returncode} after {took:.2f} s, {r['v']} s | {said.strip().splitlines()[-1]}"
    finally:
        s.close()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("--only", default="server,sound,program,machine,flicker,idle,suspended,moved,nopointer,refuses,late,silent,never,damaged,dead")
    a.add_argument("--pause", type=float, default=60)
    a.add_argument("--jobs", type=int, default=3)
    a.add_argument("--json")
    o = a.parse_args()
    names, out, gate = o.only.split(","), {}, threading.Semaphore(o.jobs)

    def go(name):
        with gate, tempfile.TemporaryDirectory(prefix="bbgoes-", dir="/dev/shm") as d:
            try:
                out[name] = globals()[name](o, d)
            except Exception as e:
                out[name] = (False, repr(e))
        print("ok   " if out[name][0] else "WRONG", name + ":", out[name][1], flush=True)

    t = [threading.Thread(target=go, args=(n,)) for n in names]
    [x.start() for x in t]
    [x.join() for x in t]
    print(f"{sum(bool(v[0]) for v in out.values())} of {len(names)}")
    if o.json:
        json.dump({k: {"ok": bool(v[0]), "said": v[1]} for k, v in out.items()}, open(o.json, "w"), indent=1)


if __name__ == "__main__":
    main()
