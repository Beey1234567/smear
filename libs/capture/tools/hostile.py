#!/usr/bin/env python3
"""An X server that lies, and strange command lines, for the whole program.

    python3 hostile.py BBCAPTURE SECONDS [--jobs 3] [--seed 1] [--json OUT]

Each run starts bbcapture on a socket of this script, which answers like a real server but damages some of its messages: wrong bytes, lengths that promise too
much or too little, wrong numbers, errors, events nobody asked for, silence, a closed connection. Every run must end by itself within 5 s (and the time
that was asked for) with status 0, 1 or 2, not by a signal and not with a trap of Blood (101), and use less than 400 MB. What it leaves must be no
file, or one that ffprobe can read. Other runs have odd arguments and no server at all.
"""
import argparse
import json
import os
import random
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time

W, H = 320, 200


def welcome():
    fmt = bytes([24, 32, 32, 0, 0, 0, 0, 0])
    visual = struct.pack("<IBBHIII4x", 33, 4, 8, 256, 0xFF0000, 0xFF00, 0xFF)
    depth = struct.pack("<BxH4x", 24, 1) + visual
    screen = struct.pack("<IIIIIHHHHHHIBBBB", 700, 32, 0xFFFFFF, 0, 0, W, H, 100, 60, 1, 1, 33, 0, 0, 24, 1) + depth
    body = struct.pack("<IIIIHHBBBBBBBB4x", 12101004, 0x200000, 0x1FFFFF, 256, 4, 65535, 1, 1, 0, 0, 32, 32, 8, 255) + b"Fake" + fmt + screen
    return struct.pack("<BBHHH", 1, 0, 11, 0, len(body) // 4) + body


CODES = {b"MIT-SHM": (130, 65), b"XFIXES": (138, 87), b"DAMAGE": (143, 91), b"RANDR": (140, 89)}


class Liar(threading.Thread):
    def __init__(self, path, rng, rate):
        super().__init__(daemon=True)
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.bind(path)
        self.s.listen(1)
        self.s.settimeout(8)
        self.r, self.rate = rng, rate

    def spoil(self, d):
        r = self.r
        if r.random() >= self.rate:
            return d
        d = bytearray(d)
        way = r.randrange(9)
        if way == 0:
            for _ in range(r.randrange(1, 5)):
                d[r.randrange(len(d))] = r.choice([0, 1, 127, 128, 255, r.randrange(256)])
        elif way == 1 and len(d) >= 8:
            d[4:8] = struct.pack("<I", r.choice([0xFFFFFFFF, 0x3FFFFFFF, 0x1FFFFF, 100000, 1, 0]))
        elif way == 2:
            d = d[:r.randrange(len(d))]
        elif way == 3:
            d += os.urandom(r.randrange(1, 200))
        elif way == 4 and len(d) >= 8:
            d[2:4] = os.urandom(2)
        elif way == 5:
            d = bytearray(struct.pack("<BBHIHB21x", 0, r.randrange(1, 18), r.randrange(65536), 0, 4, 130))
        elif way == 6:
            d = bytearray(os.urandom(32) * r.randrange(1, 100)) + d
        elif way == 7:
            return None
        else:
            time.sleep(r.random() * 0.5)
        return bytes(d)

    def run(self):
        try:
            self.serve()
        except OSError:
            pass

    def serve(self):
        c, _ = self.s.accept()
        c.settimeout(8)
        r, seq = self.r, 0

        def read(n):
            b = b""
            while len(b) < n:
                x = c.recv(n - len(b))
                if not x:
                    raise OSError
                b += x
            return b

        def send(d):
            d = self.spoil(d)
            if d is None:
                c.close()
                raise OSError
            c.sendall(d)

        head = read(12)
        a, b = struct.unpack("<HH", head[6:10])
        read((a + 3) // 4 * 4 + (b + 3) // 4 * 4)
        send(welcome())
        event = lambda: struct.pack("<BBHIIIHHHHHHHH", 91, 3, seq & 0xFFFF, 700, 1, 1, 0, 0, W, H, 0, 0, W, H)
        while True:
            h = read(4)
            n = struct.unpack("<H", h[2:])[0] * 4
            body = read(n - 4)
            seq += 1
            code, minor = h[0], h[1]
            plain = lambda rest: struct.pack("<BBHI", 1, 24, seq & 0xFFFF, max(0, len(rest) - 24 + 3) // 4) + rest.ljust(24, b"\0")
            if code == 98:
                name = body[4:4 + struct.unpack("<H", body[:2])[0]]
                x = CODES.get(name)
                send(plain(bytes([1, x[0], x[1], 0]) if x and r.random() > 0.02 else bytes(4)))
            elif code == 14:
                send(plain(struct.pack("<IhhHH", 700, 0, 0, W, H)))
            elif code == 17:
                send(plain(struct.pack("<H", 4) + bytes(22) + b"HDMI"))
            elif code == 130 and minor in (0, 4) or code in (138, 143) and minor == 0:
                send(plain(struct.pack("<II", 1, 6)))
            elif code == 140:
                send(plain(struct.pack("<II", 1, 6)) if minor == 0 else plain(struct.pack("<III12x", 1, 1, 0) + struct.pack("<IBBHhhHHII", 5, 1, 0, 0, 0, 0, W, H, 1, 1)))
            elif code == 138 and minor == 4:
                w, k = r.choice([(8, 8), (0, 0), (24, 24), (64, 64)])
                send(plain(struct.pack("<hhHHHHI8x", r.randrange(-50, 400), r.randrange(-50, 400), w, k, 2, 2, seq) + os.urandom(4 * w * k)))
            elif code == 143 and minor in (1, 3) and r.random() < 0.9:
                send(event())


def odd_words(r):
    pool = ["screen", "camera", "sound", "list", "--size", "--fps", "--time", "-o", "--at", "--quality", "--gop", "--threads", "--bitrate", "--display", "--device", "--with-sound", "--sound-bitrate",
            "--format", "0", "1", "-1", "16x16", "0x0", "4294967295x4294967295", "99999999999999999999", "1/0", "0/1", "1:2:3:4", "1e308", "nan", "inf", "-0", ":", ":99999", ":0.7", "x", ",", "5M", "k", "M", "", "ü", "/", ".", "/dev/null", "/dev/full", "/proc/version", "/nonexistent/x.mp4"]
    return [r.choice(pool) for _ in range(r.randrange(0, 9))]


def one(tool, folder, number, seed):
    r = random.Random(seed)
    out = f"{folder}/{number}.mp4"
    if os.path.exists(out):
        os.remove(out)
    env = {"HOME": folder, "PATH": os.environ["PATH"], "PULSE_SERVER": f"unix:{folder}/none"}
    path = f"/tmp/.X11-unix/X{number}"
    kind = "words" if r.random() < 0.2 else "server"
    liar = None
    limit = 5
    if kind == "words":
        command = [tool] + odd_words(r)
        if "-o" not in command and r.random() < 0.7:
            command += ["-o", out]
        command += ["--time", "0.2"] if len(command) > 1 and command[1] in ("screen", "camera", "sound") and r.random() < 0.8 else []
        limit = 8
    else:
        if os.path.exists(path):
            os.remove(path)
        liar = Liar(path, r, r.choice([0.0, 0.02, 0.1, 0.5]))
        liar.start()
        what = ["list"] if r.random() < 0.15 else ["screen", "--fps", str(r.choice([10, 60, 200])), "--time", "0.4", "-o", out] + (["--every"] if r.random() < 0.2 else [])
        command = [tool] + what + ["--display", f":{number}"]
    start = time.monotonic()
    p = subprocess.Popen(command, env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    killer = threading.Timer(limit + 3, p.kill)
    killer.start()
    said = p.stderr.read().decode(errors="replace")
    _, status, use = os.wait4(p.pid, 0)
    p.returncode = 0
    killer.cancel()
    took = time.monotonic() - start
    if liar:
        liar.s.close()
        if os.path.exists(path):
            os.remove(path)
    code = os.waitstatus_to_exitcode(status)
    bad = []
    # Odd words can mean a recording without an end; only then may it be the timer that ended it.
    endless = kind == "words" and code == -9 and "recording" in said and "It ends after" not in said
    if code not in (0, 1, 2) and not endless:
        bad.append(f"status {code}")
    if took > limit + 0.4 and not endless:
        bad.append(f"took {took:.1f} s")
    if use.ru_maxrss > 400 * 1024:
        bad.append(f"{use.ru_maxrss // 1024} MB")
    if os.path.exists(out) and os.path.getsize(out):
        q = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name", "-of", "csv=p=0", out], capture_output=True, text=True)
        if "h264" not in q.stdout:
            bad.append("the file cannot be read: " + q.stderr[-200:])
    words = re.sub(r"[0-9]+", "N", (said.strip().splitlines() or [""])[-1])[:110]
    return {"seed": seed, "kind": kind, "bad": bad, "command": command[1:], "said": said[-600:] if bad else words, "took": took, "mb": use.ru_maxrss // 1024}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("seconds", type=float)
    a.add_argument("--jobs", type=int, default=3)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--json")
    o = a.parse_args()
    folder = tempfile.mkdtemp(prefix="bbcapture-hostile-", dir="/dev/shm")
    end, lock, total, bad, words, most, longest = time.monotonic() + o.seconds, threading.Lock(), {}, [], {}, [0], [0]

    def work(k):
        n = 0
        while time.monotonic() < end:
            r = one(o.tool, folder, 500 + k, (o.seed + k) * 1000003 + n)
            n += 1
            with lock:
                total[r["kind"]] = total.get(r["kind"], 0) + 1
                words[r["said"] if not r["bad"] else "BAD"] = words.get(r["said"] if not r["bad"] else "BAD", 0) + 1
                most[0], longest[0] = max(most[0], r["mb"]), max(longest[0], r["took"])
                if r["bad"]:
                    bad.append(r)
                    print(json.dumps(r), flush=True)

    t = [threading.Thread(target=work, args=(k,)) for k in range(o.jobs)]
    [x.start() for x in t]
    [x.join() for x in t]
    shutil.rmtree(folder)
    print(json.dumps({"runs": total, "bad": len(bad), "most_mb": most[0], "longest_s": round(longest[0], 2)}))
    if o.json:
        json.dump({"runs": total, "bad": bad, "most_mb": most[0], "longest_s": longest[0], "words": dict(sorted(words.items(), key=lambda x: -x[1])[:60])}, open(o.json, "w"), indent=1)


if __name__ == "__main__":
    main()
