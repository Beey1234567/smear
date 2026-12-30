#!/usr/bin/env python3
"""Feeds bbav1enc damaged and absurd input for a while.

    python3 -I hostile.py BBAV1ENC OUT.json [--seconds S] [--seed S] [--jobs N]

Every run must end by itself within 5 seconds with status 0, 1 or 2 and stay below 1 GB of memory, and may not say that the program stopped at a fault. A run that ends with 0
must have written a file, and one that is stopped by a signal may leave none. Results of further runs with other seeds are added to OUT.json.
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
import threading
import time
from concurrent.futures import ThreadPoolExecutor

LIMIT_S, LIMIT_MB = 5.0, 1024
ODD = ["0", "1", "-1", "2", "3", "15", "16", "17", "63", "64", "65", "255", "256", "4095", "4096", "4097", "8192", "8193", "65535", "65536", "2147483647", "2147483648", "4294967295",
       "4294967296", "9223372036854775807", "18446744073709551615", "18446744073709551616", "99999999999999999999999999", "", " ", "x", "1e9", "0x10", "+5", "1.5", "\u0660", "NaN"]


def clean(r, w=None, h=None, n=None):
    w, h, n = w or r.randrange(8, 100) * 2, h or r.randrange(8, 80) * 2, r.choice([0, 1, 2, 3, 9, 17, 20]) if n is None else n
    size = w * h * 3 // 2
    kind = r.randrange(3)
    base = r.randbytes(size)
    body = b""
    for i in range(n):
        d = r.randbytes(size) if kind == 0 else base[i:] + base[:i] if kind == 1 else bytes([i * 9 % 256]) * size
        body += b"FRAME\n" + d
    return b"YUV4MPEG2 W%d H%d F30:1 Ip A1:1 C420jpeg\n" % (w, h) + body, w, h


def damage(r, d):
    d = bytearray(d)
    line = d.find(b"\n") + 1
    for _ in range(r.choice([1, 1, 2, 5])):
        way = r.randrange(9)
        if way == 0 and line > 0:
            d[r.randrange(line)] = r.randrange(256)
        elif way == 1:
            d = d[:r.randrange(len(d) + 1)]
        elif way == 2 and line > 0:
            head = re.sub(rb"([WHFAIC])[^ \n]*", lambda m: m[1] + r.choice(ODD).encode() if r.random() < 0.4 else m[0], bytes(d[:line]))
            d = bytearray(head) + d[line:]
        elif way == 3 and line > 0:
            d[line - 1:line - 1] = r.choice([b" W16", b" X" + b"y" * r.choice([10, 200, 5000, 100000]), b" F0:0", b" F1:0", b" A0:0", b" C444", b" C420p10", b" It", b"  ", b"\0", b"\r"])
        elif way == 4:
            at = d.rfind(b"FRAME")
            if at >= 0:
                d[at:at + 6] = r.choice([b"FRAMX\n", b"FRAME I\n", b"FRAME", b"\n", b"FRAME" + b" x" * r.choice([3, 3000, 60000]) + b"\n", b""])
        elif way == 5 and d:
            at = r.randrange(len(d))
            d[at:at + r.randrange(1, 200)] = b""
        elif way == 6:
            at = r.randrange(len(d) + 1)
            d[at:at] = r.randbytes(r.randrange(1, 400))
        elif way == 7:
            d = bytearray(r.randbytes(r.choice([0, 1, 9, 10, 100, 4096, 70000])))
            line = 0
        elif d:
            d[r.randrange(len(d))] ^= 1 << r.randrange(8)
        line = d.find(b"\n") + 1
    return bytes(d)


OPTIONS = ["--quality", "--speed", "--gop", "--group", "--threads", "--colour", "--fps", "--size"]


def options(r, wild):
    c = []
    if r.random() < 0.7:
        c += ["--quality", str(r.randrange(1, 256))]
    if r.random() < 0.5:
        c += ["--speed", str(r.choice([1, 2]))]
    if r.random() < 0.5:
        c += ["--group", str(r.choice([1, 2, 4, 8, 16, 32]))]
    if r.random() < 0.5:
        c += ["--gop", str(r.choice([1, 2, 5, 17, 100]))]
    if r.random() < 0.7:
        c += ["--threads", str(r.choice([1, 2, 3, 4, 8]))]
    if wild:
        for _ in range(r.choice([1, 1, 2, 3])):
            o = r.choice(OPTIONS + ["--full-range", "--nothing", "-", "--"])
            v = r.choice(ODD)
            if o == "--size":
                v += "x" + r.choice(ODD)
            if o == "--fps":
                v += "/" + r.choice(ODD)
            c += [o, v]
            if r.random() < 0.1:
                c.pop()
    return c


def follow(p, watch):
    """The most memory of a process, looked up while it runs."""
    try:
        with open("/proc/%d/status" % p.pid) as f:
            m = re.search(r"VmHWM:\s+(\d+)", f.read())
            if m:
                watch[0] = max(watch[0], int(m[1]) // 1024)
    except OSError:
        pass


def run(command, data=None, endless=0.0, close=False, stop=None):
    """Runs a command. Returns status, seconds, megabytes and what it said. An endless pipe is fed for that many seconds, and the time is counted from its end."""
    watch = [0]
    p = subprocess.Popen(command, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL, stdout=subprocess.PIPE if close else subprocess.DEVNULL, stderr=subprocess.PIPE)
    start = time.perf_counter()
    said = []
    reader = threading.Thread(target=lambda: said.append(p.stderr.read()), daemon=True)
    reader.start()

    def feed():
        nonlocal start
        try:
            if endless:
                head, block = data
                p.stdin.write(head)
                until = time.perf_counter() + endless
                while time.perf_counter() < until:
                    p.stdin.write(block)
            else:
                p.stdin.write(data)
            start = time.perf_counter()
            p.stdin.close()
        except OSError:
            start = time.perf_counter()
            try:
                p.stdin.close()
            except OSError:
                pass

    if data is not None:
        threading.Thread(target=feed, daemon=True).start()
    if close:
        p.stdout.read(10)
        p.stdout.close()
    if stop:
        def end():
            time.sleep(stop[1])
            if p.poll() is None:
                p.send_signal(stop[0])
        threading.Thread(target=end, daemon=True).start()
    hard = time.perf_counter() + endless + 20
    while p.poll() is None and time.perf_counter() < hard:
        follow(p, watch)
        time.sleep(0.002)
    late = p.poll() is None
    if late:
        p.kill()
    p.wait()
    took = time.perf_counter() - start
    reader.join(5)
    return ("hang" if late else p.returncode), took, watch[0], (said[0] if said else b"").decode("utf-8", "replace")


def one(o, i):
    r = random.Random("%s %d" % (o.seed, i))
    kind = r.choices(["header", "options", "raw", "missing", "endless", "full", "closed", "large", "stopped"], [50, 20, 12, 3, 1, 4, 4, 3, 6])[0]
    with tempfile.TemporaryDirectory(prefix="bbhostile-", dir="/dev/shm") as d:
        out = d + "/o" + r.choice([".ivf", ".mp4", ".obu", ""])
        stop = None
        endless, close, data, place = 0.0, False, None, d + "/i.y4m"
        c = options(r, kind == "options")
        x, w, h = clean(r)
        if kind == "header":
            x = damage(r, x)
        elif kind == "raw":
            x = r.randbytes(r.choice([0, 1, 383, 384, 385, 5000, 100000, 1000000]))
            c += ["--size", "%dx%d" % (r.choice([w, 16, 4096]), r.choice([h, 16, 2304])), "--fps", r.choice(["25", "30000/1001", "1000", "1/10"])]
        elif kind == "missing":
            place = r.choice([d + "/none", d, "/dev/null", "", "/proc/self/mem", "/proc/kcore"][:5])
        elif kind == "endless":
            endless = 1.5
            head = r.choice([x[:x.find(b"\n") + 1], b"YUV4MPEG2", b"", b"YUV4MPEG2 W64 H64 F30:1\nFRAME"])
            size = w * h * 3 // 2
            data = (head, (b"FRAME\n" + r.randbytes(size)) if head.endswith(b"\n") else b"A" * 65536)
            if not head:
                c += ["--size", "64x64", "--fps", "30"]
        elif kind == "full":
            out = r.choice(["/dev/full", "/nonexistent/o.mp4", d, "/proc/version"])
        elif kind == "closed":
            out, close = "-", True
        elif kind == "stopped":
            stop = (r.choice([signal.SIGINT, signal.SIGTERM, signal.SIGHUP]), r.random() * 0.12)
            x, w, h = clean(r, 640, 352, 20)
        elif kind == "large":
            x = b"YUV4MPEG2 W%d H%d F%s\n" % (r.choice([4096, 8192, 65534]), r.choice([2304, 2306, 65534]), b"30:1") + b"FRAME\n" + bytes(r.choice([0, 1000, 4096 * 2304 * 3 // 2]))
        if data is None and place == d + "/i.y4m":
            if r.random() < 0.4 or kind == "closed":
                data, place = x, "-"
            else:
                with open(place, "wb") as f:
                    f.write(x)
        elif endless:
            place = "-"
        command = [o.tool] + c + ([place, "-o", out] if r.random() < 0.97 else [place])
        status, took, mb, said = run(command, data, endless, close, stop)
        wrong = None
        left = [f for f in os.listdir(d) if f.startswith("o")]
        if stop and status == 128 + stop[0]:
            if left:
                wrong = "left " + left[0]
        elif [f for f in left if f.endswith(".part")]:
            wrong = "left " + left[0]
        # Before the program watches for signals they end it as they end any other.
        elif stop and status == -stop[0]:
            pass
        elif status not in (0, 1, 2) and not (close and status == -13):
            wrong = "status %s" % status
        elif took > LIMIT_S:
            wrong = "%.1f s" % took
        elif mb > LIMIT_MB:
            wrong = "%d MB" % mb
        elif re.search("panic|overflow|out of bounds|assert", said):
            wrong = "a fault"
        elif status == 0 and out.startswith(d + "/") and not os.path.exists(out):
            wrong = "no file"
        elif status in (1, 2) and not said:
            wrong = "says nothing"
        if wrong:
            keep = "/dev/shm/hostile-%s-%d" % (o.seed, i)
            if data is None and os.path.isfile(place):
                with open(keep, "wb") as f:
                    f.write(open(place, "rb").read())
            return kind, status, took, mb, {"i": i, "kind": kind, "wrong": wrong, "command": [a[:200] for a in command], "said": said[-500:]}
        return kind, status, took, mb, None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("result")
    a.add_argument("--seconds", type=float, default=60)
    a.add_argument("--seed", default="1")
    a.add_argument("--jobs", type=int, default=3)
    o = a.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    begun = time.time()
    rows, number, guard = [], [0], threading.Lock()

    def worker():
        while time.time() - begun < o.seconds:
            with guard:
                i = number[0]
                number[0] += 1
            row = one(o, i)
            with guard:
                rows.append(row)

    with ThreadPoolExecutor(o.jobs) as pool:
        for f in [pool.submit(worker) for _ in range(o.jobs)]:
            f.result()
    kinds = {}
    for kind, status, took, mb, wrong in rows:
        k = kinds.setdefault(kind, {"runs": 0, "status": {}, "longest_s": 0, "most_mb": 0})
        k["runs"] += 1
        k["status"][str(status)] = k["status"].get(str(status), 0) + 1
        k["longest_s"], k["most_mb"] = round(max(k["longest_s"], took), 2), max(k["most_mb"], mb)
    bad = [r[4] for r in rows if r[4]]
    all_runs = json.load(open(o.result)) if os.path.exists(o.result) else []
    all_runs.append({"seed": o.seed, "seconds": round(time.time() - begun), "runs": len(rows), "wrong": bad, "kinds": kinds})
    with open(o.result, "w") as f:
        json.dump(all_runs, f, indent=1)
    for b in bad[:20]:
        print(b)
    print(json.dumps(kinds, indent=1))
    print("%d runs, %d wrong, %d s" % (len(rows), len(bad), time.time() - begun))


main()
