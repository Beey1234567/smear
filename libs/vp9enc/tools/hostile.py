#!/usr/bin/env python3
"""Feeds bbvp9enc with bad and strange input for a while: damaged headers, absurd sizes and options, short and endless input, random pictures, damaged sound. After
libs/h264enc/tools/hostile.py.

    python3 hostile.py BBVP9ENC MINUTES [--seed N] [--jobs N]

A run must end by itself within 5 seconds with status 0, 1 or 2, say nothing about a trap, and stay below a memory limit that follows from the size of
the pictures; it starts at 120 MB, because a new process begins with the peak of this program. Endless input is cut off after a second; until then memory must not grow. One accepted file in eight is decoded with ffmpeg and
compared with the encoder's own pictures. Prints the first faults with the command and keeps their input in /tmp/bbvp9enc-faults.
"""
import argparse
import collections
import os
import random
import re
import resource
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("minutes", type=float)
a.add_argument("--seed", type=int, default=1)
a.add_argument("--jobs", type=int, default=4)
o = a.parse_args()
KEEP = "/tmp/bbvp9enc-faults"
lock = threading.Lock()
count, faults = collections.Counter(), []
slowest, largest = [0.0, ""], [0, ""]


def number(r):
    return r.choice([str(r.randrange(0, 70)), str(r.randrange(0, 5000)), "0", "1", "-1", "16", "17", "18446744073709551615", "18446744073709551616", "4294967296",
                     "99999999999999999999999", "1e3", "", "x", "00016", "2147483647", "16384", "16386", "65536", "0x10", " 32", "\u0664\u0662"])


def any_size(r, most):
    return r.randrange(1, most + 1)


SOUND = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:d=1.5", "-c:a", "libopus", "-f", "ogg", "-"], capture_output=True, check=True).stdout


def sound(r):
    """An Ogg Opus file with some damage, or none."""
    d = bytearray(SOUND)
    for _ in range(r.choice([0, 0, 1, 2, 10])):
        k, i = r.randrange(4), r.randrange(len(d) or 1)
        if k == 0 and d:
            d[i] = r.randrange(256)
        elif k == 1:
            del d[i:i + r.randrange(1, 3000)]
        elif k == 2:
            d[i:i] = r.randbytes(r.randrange(1, 300))
        else:
            d = d[:i]
    return bytes(d)


def held(args, head):
    """The bytes of one picture in memory: with 96 samples around whole squares of 64, which is most of the memory of thin pictures. The size is the one the program is told."""
    if "--size" in args:
        m = re.fullmatch(r"(\d{1,5})x(\d{1,5})", args[args.index("--size") + 1])
    else:
        m = re.match(rb"YUV4MPEG2 (?:.*? )?W(\d{1,5}) (?:.*? )?H(\d{1,5})\b", head.split(b"\n")[0])
    w, h = (min(int(x), 16384) for x in m.groups()) if m else (1, 1)
    return ((w + 63) // 64 * 64 + 192) * ((h + 63) // 64 * 64 + 192) * 3 // 2


def samples(r, size):
    kind = r.randrange(6)
    if kind == 0:
        return r.randbytes(size)
    if kind == 1:
        return bytes([r.randrange(256)]) * size
    if kind == 2:
        return r.randbytes(size).translate(bytes(0 if x < 128 else 255 for x in range(256)))
    if kind == 3:
        d = r.randbytes(r.randrange(1, 97))
        return (d * (size // len(d) + 1))[:size]
    if kind == 4:
        d = bytearray(bytes([r.randrange(256)]) * size)
        for _ in range(r.randrange(1, 40)):
            i, n = r.randrange(size), r.randrange(1, 300)
            d[i:i + n] = r.randbytes(len(d[i:i + n]))
        return bytes(d)
    d = r.randbytes(max(1, size // 64))
    return b"".join(bytes([x]) * 64 for x in d)[:size].ljust(size, b"\x00")


def make(r):
    """A command line without output, the input bytes, whether they come through a pipe, and the bytes of a picture."""
    w, h = r.choice([(any_size(r, 64), any_size(r, 64)), (any_size(r, 400), any_size(r, 300)), (1, 1), (1, any_size(r, 2000)), (any_size(r, 2000), 8), (any_size(r, 1400), any_size(r, 1000))])
    size = w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2)
    frames = r.randrange(1, max(2, min(45, 3000000 // size)))
    y4m = r.random() < 0.6
    args, data = [], bytearray()
    if y4m:
        head = b"YUV4MPEG2 W%d H%d F%d:%d Ip A%d:%d C420jpeg" % (w, h, r.choice([25, 30000, 1, 60, 1000]), r.choice([1, 1001]), r.choice([0, 1, 128]), r.choice([0, 1, 117]))
        if r.random() < 0.35:
            # Damage the header.
            head = bytearray(head)
            for _ in range(r.randrange(1, 5)):
                k = r.randrange(4)
                i = r.randrange(len(head))
                if k == 0:
                    head[i] = r.randrange(256)
                elif k == 1:
                    del head[i:i + r.randrange(1, 9)]
                elif k == 2:
                    head[i:i] = r.choice([b" ", b" W", b" H0", b" F0:0", b" C444", b" It", b" XCOLORRANGE=FULL", b" W99999999", b"9" * 30, b"\0", b" " * 5000, number(r).encode()])
                else:
                    head[i:i + 3] = number(r).encode()
                if not head:
                    head = bytearray(b"Y")
        data += head + b"\n"
        for _ in range(frames):
            data += r.choice([b"FRAME\n"] * 9 + [b"FRAME Ip XSOMETHING\n"]) + samples(r, size)
    else:
        for _ in range(frames):
            data += samples(r, size)
        args += ["--size", "%dx%d" % (w, h) if r.random() < 0.85 else r.choice(["%sx%s" % (number(r), number(r)), number(r), "x", "%dx%dx%d" % (w, h, w)])]
        args += ["--fps", r.choice(["25", "30000/1001", "50"]) if r.random() < 0.85 else r.choice(["%s/%s" % (number(r), number(r)), number(r), "/", "1/0"])]
    k = r.random()
    if k < 0.12:
        data = data[:r.randrange(len(data) + 1)]
    elif k < 0.2:
        for _ in range(r.randrange(1, 20)):
            data[r.randrange(len(data))] = r.randrange(256)
    elif k < 0.24:
        data += r.randbytes(r.randrange(1, 3000))
    if r.random() < 0.5:
        args += ["--quality", str(r.randrange(1, 64)) if r.random() < 0.9 else number(r)]
    elif r.random() < 0.6:
        args += ["--bitrate", r.choice(["1000", "50k", "900k", "20M", "1000M"]) if r.random() < 0.9 else number(r) + r.choice(["", "k", "M"])]
    if r.random() < 0.5:
        args += ["--gop", str(r.randrange(1, 40)) if r.random() < 0.9 else number(r)]
    if r.random() < 0.8:
        args += ["--speed", str(r.randrange(10)) if r.random() < 0.95 else number(r)]
    if r.random() < 0.1:
        args += ["--tile-columns", str(r.randrange(8)) if r.random() < 0.9 else number(r)]
    if r.random() < 0.7:
        args += ["--threads", str(r.randrange(1, 9)) if r.random() < 0.95 else r.choice(["0", "64", "200", "x"])]
    if r.random() < 0.1:
        args += ["--colour", r.choice(["709", "601", "2020", "unknown", "x", ""])]
    if r.random() < 0.05:
        args += ["--full-range"]
    if r.random() < 0.02:
        args += [r.choice(["--quality", "-o", "--what", "--recon", ""])]
    return args, bytes(data), r.random() < 0.4, held(args, bytes(data[:200]))


def fault(what, args, data, d):
    with lock:
        faults.append(what)
        if len(faults) <= 20:
            print("FAULT:", what, "|", " ".join(args), flush=True)
            os.makedirs(KEEP, exist_ok=True)
            with open("%s/%d.input" % (KEEP, len(faults)), "wb") as f:
                f.write(data)


def limit():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def once(seed):
    r = random.Random(seed)
    args, data, pipe, held = make(r)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source = d + "/in"
        out = d + r.choice(["/o.mp4", "/o.webm", "/o.webm", "/o.mkv", "/o.ivf", "/o"] if r.random() < 0.5 else ["/o.webm"])
        if r.random() < 0.15:
            with open(d + "/sound", "wb") as f:
                f.write(sound(r))
            args += ["--sound", d + "/sound"]
        with open(source, "wb") as f:
            f.write(data)
        recon = r.random() < 0.125
        command = [o.tool, *args, "-" if pipe else source, "-o", out] + (["--recon", d + "/own"] if recon else [])
        start = time.time()
        with open(source, "rb") as f, open(d + "/err", "wb") as err:
            p = subprocess.Popen(command, stdin=f if pipe else subprocess.DEVNULL, stdout=err, stderr=err, preexec_fn=limit)
            timer = threading.Timer(20, p.kill)
            timer.start()
            _, status, use = os.wait4(p.pid, 0)
            timer.cancel()
            p.returncode = 0
        took = time.time() - start
        with open(d + "/err", "rb") as f:
            said = f.read().decode("utf-8", "replace")
        code = os.waitstatus_to_exitcode(status)
        with lock:
            count["exit %d" % code] += 1
            if took > slowest[0]:
                slowest[:] = [took, " ".join(command)]
            if use.ru_maxrss > largest[0]:
                largest[:] = [use.ru_maxrss, " ".join(command)]
        if code not in (0, 1, 2) or "trap" in said:
            fault("status %d: %s" % (code, said[-300:]), command, data, d)
        elif code and not said.strip():
            fault("refused without a word", command, data, d)
        elif took > 5:
            fault("took %.1f s" % took, command, data, d)
        elif use.ru_maxrss > 120000 + 250 * held / 1024:
            fault("%d MB" % (use.ru_maxrss / 1024), command, data, d)
        elif code == 0 and recon:
            q = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", out, "-map", "0:v", "-fps_mode", "passthrough", "-f", "rawvideo", "-y", d + "/x"], capture_output=True, text=True)
            with open(d + "/own", "rb") as f, open(d + "/x", "rb") as g:
                same = f.read() == g.read()
            with lock:
                count["decoded"] += 1
            # The writer of raw pictures complains about absurd frame rates; only what the decoder says counts.
            complaint = " ".join(x for x in q.stderr.splitlines() if "vp9" in x)
            if complaint or not same:
                fault("the decoder gets other pictures: " + complaint[:200], command, data, d)


def endless(seed):
    """Input that never ends: pictures, zeros, or a header without an end. Memory is looked at twice."""
    r = random.Random(seed)
    w, h = r.choice([(64, 48), (320, 240), (1280, 720)])
    kind = r.randrange(3)
    piece = b"FRAME\n" + r.randbytes(w * h * 3 // 2) if kind == 0 else bytes(65536) if kind == 1 else b"YUV4MPEG2 " + b"W64 " * 16000
    args = [] if kind != 1 else ["--size", "%dx%d" % (w, h), "--fps", "25"]
    p = subprocess.Popen([o.tool, *args, "--threads", str(r.randrange(1, 5)), "-", "-o", "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    seen = []
    try:
        if kind == 0:
            p.stdin.write(b"YUV4MPEG2 W%d H%d F25:1\n" % (w, h))
        start = time.time()
        while time.time() - start < 1.2:
            p.stdin.write(piece)
            if time.time() - start > 0.5 * (len(seen) + 1):
                with open("/proc/%d/status" % p.pid) as f:
                    m = re.search(r"VmRSS:\s+(\d+)", f.read())
                seen.append(int(m.group(1)) if m else 0)
    except (BrokenPipeError, OSError):
        count["endless refused"] += 1
    p.kill()
    p.wait()
    count["endless"] += 1
    if len(seen) >= 2 and seen[1] > seen[0] + 60000 and kind == 2 or seen and max(seen) > 700000:
        fault("memory grows with endless input: %s kB" % seen, ["endless", str(kind), str(w)], b"", "")


def worker(k):
    n = 0
    while time.time() < end:
        seed = o.seed * 1000000007 + k * 100000007 + n
        try:
            if n % 150 == 149:
                endless(seed)
            else:
                once(seed)
        except Exception as e:
            fault("the test itself failed: %r (seed %d)" % (e, seed), [], b"", "")
        n += 1


signal.signal(signal.SIGPIPE, signal.SIG_IGN)
shutil.rmtree(KEEP, ignore_errors=True)
begin = time.time()
end = begin + o.minutes * 60
with ThreadPoolExecutor(o.jobs) as pool:
    list(pool.map(worker, range(o.jobs)))
print("%.1f minutes, %d faults; %s" % ((time.time() - begin) / 60, len(faults), ", ".join("%s: %d" % x for x in sorted(count.items()))))
print("slowest %.2f s: %s" % (slowest[0], slowest[1][:200]))
print("largest %d MB: %s" % (largest[0] / 1024, largest[1][:200]))
