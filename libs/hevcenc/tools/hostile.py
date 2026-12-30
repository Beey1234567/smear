#!/usr/bin/env python3
"""Feeds bbhevcenc with bad and strange input for a while: damaged headers, absurd sizes and options, short and endless input, random pictures,
and a signal to stop.

    python3 hostile.py BBHEVCENC FFMPEG MINUTES [--seed N] [--jobs N]

A run must end by itself within 5 seconds with status 0, 1 or 2, say nothing about a trap, and stay below a memory limit that follows from the size of
the pictures; it starts at 100 MB, because a new process begins with the peak of this program. Endless input is cut off after a second; until then memory must stay
below a limit. One accepted file in eight is decoded with ffmpeg and
compared with the encoder's own pictures. Prints the first faults with the command and keeps their input in /tmp/bbhevcenc-faults.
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
a.add_argument("ffmpeg")
a.add_argument("minutes", type=float)
a.add_argument("--seed", type=int, default=1)
a.add_argument("--jobs", type=int, default=4)
o = a.parse_args()
KEEP = "/tmp/bbhevcenc-faults"
lock = threading.Lock()
count, faults = collections.Counter(), []
slowest, largest = [0.0, ""], [0, ""]


def number(r):
    return r.choice([str(r.randrange(0, 70)), str(r.randrange(0, 5000)), "0", "1", "-1", "16", "17", "18446744073709551615", "18446744073709551616", "4294967296",
                     "99999999999999999999999", "1e3", "", "x", "00016", "2147483647", "16384", "16386", "65536", "0x10", " 32", "\u0664\u0662"])


def even(r, most):
    return 2 * r.randrange(8, max(9, most // 2 + 1))


def samples(r, size):
    kind = r.randrange(7)
    if kind == 6:
        # Strokes like those of letters, which turn on the tools for drawn pictures.
        d = b"".join(r.choice((b"\x10\x10", b"\xeb\xeb", b"\xeb\xeb")) for _ in range(64))
        d = b"".join((d[i:] + d[:i]) * 4 for i in range(0, 128, r.choice([2, 8, 32])))
        return (d * (size // len(d) + 1))[:size]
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
    w, h = r.choice([(even(r, 64), even(r, 64)), (even(r, 400), even(r, 300)), (16, 16), (16, even(r, 2000)), (even(r, 2000), 16), (even(r, 1400), even(r, 1000))])
    deep = r.random() < 0.3
    size = w * h * 3 // 2 * (2 if deep else 1)
    frames = r.randrange(1, max(2, min(30, 6000000 // size)))
    y4m = r.random() < 0.6
    args, data = [], bytearray()
    if y4m:
        head = b"YUV4MPEG2 W%d H%d F%d:%d Ip A%d:%d C420%s" % (w, h, r.choice([25, 30000, 1, 60, 1000]), r.choice([1, 1001]), r.choice([0, 1, 128]), r.choice([0, 1, 117]), b"p10" if deep else b"jpeg")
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
        if deep or r.random() < 0.05:
            args += ["--depth", "10" if r.random() < 0.95 else number(r)]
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
        args += ["--quality", str(r.randrange(8, 52)) if r.random() < 0.9 else number(r)]
    elif r.random() < 0.6:
        args += ["--bitrate", r.choice(["1000", "50k", "900k", "20M", "1000M"]) if r.random() < 0.9 else number(r) + r.choice(["", "k", "M"])]
    if r.random() < 0.5:
        args += ["--speed", r.choice(["1", "2", "3", "3"]) if r.random() < 0.95 else number(r)]
    if r.random() < 0.5:
        args += ["--gop", str(r.randrange(1, 40)) if r.random() < 0.9 else number(r)]
    if r.random() < 0.7:
        args += ["--threads", str(r.randrange(1, 9)) if r.random() < 0.95 else r.choice(["0", "64", "200", "x"])]
    if r.random() < 0.1:
        args += ["--colour", r.choice(["709", "601", "pal", "unknown", "x", ""])]
    if r.random() < 0.05:
        args += ["--full-range"]
    if r.random() < 0.02:
        args += [r.choice(["--quality", "-o", "--what", "--recon", ""])]
    return args, bytes(data), r.random() < 0.4, size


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


def tell_to_stop(pid):
    # Not Popen.terminate, which would collect a process that has just ended. It may have ended before.
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def once(seed):
    r = random.Random(seed)
    args, data, pipe, size = make(r)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        source = d + "/in"
        out = d + r.choice(["/o.mp4", "/o.hevc"])
        with open(source, "wb") as f:
            f.write(data)
        recon = r.random() < 0.125
        command = [o.tool, *args, "-" if pipe else source, "-o", out] + (["--recon", d + "/own"] if recon else [])
        start = time.time()
        with open(source, "rb") as f, open(d + "/err", "wb") as err:
            p = subprocess.Popen(command, stdin=f if pipe else subprocess.DEVNULL, stdout=err, stderr=err, preexec_fn=limit)
            timer = threading.Timer(20, p.kill)
            timer.start()
            # Some are told to stop.
            stop = threading.Timer(r.random() * 0.2, tell_to_stop, (p.pid,)) if r.random() < 0.04 else None
            if stop:
                stop.start()
            _, status, use = os.wait4(p.pid, 0)
            timer.cancel()
            if stop:
                stop.cancel()
                stop.join()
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
        if stop and code in (143, -15):
            # Before it listens, the system ends it. Nothing may be there under the name of the output.
            if os.path.exists(out) or code == 143 and os.path.exists(out + ".part"):
                fault("a stopped run leaves a file", command, data, d)
        elif os.path.exists(out + ".part") or code == 2 and os.path.exists(out):
            fault("something is left", command, data, d)
        elif code not in (0, 1, 2) or "trap" in said:
            fault("status %d: %s" % (code, said[-300:]), command, data, d)
        elif code and not said.strip():
            fault("refused without a word", command, data, d)
        elif took > 5:
            fault("took %.1f s" % took, command, data, d)
        elif use.ru_maxrss > 140000 + 130 * size / 1024 * 3:
            fault("%d MB" % (use.ru_maxrss / 1024), command, data, d)
        elif code == 0 and recon:
            q = subprocess.run([o.ffmpeg, "-v", "error", "-threads", "1", "-i", out, "-fps_mode", "passthrough", "-f", "rawvideo", "-y", d + "/x"], capture_output=True, text=True)
            with open(d + "/own", "rb") as f, open(d + "/x", "rb") as g:
                same = f.read() == g.read()
            with lock:
                count["decoded"] += 1
            # The writer of raw pictures complains about absurd frame rates; only what the decoder says counts.
            complaint = " ".join(x for x in q.stderr.splitlines() if "hevc" in x)
            if complaint or not same:
                fault("the decoder gets other pictures: " + complaint[:200], command, data, d)


def endless(seed):
    """Input that never ends: pictures, zeros, or a header without an end. Memory is looked at twice."""
    r = random.Random(seed)
    w, h = r.choice([(64, 48), (320, 240), (1280, 720)])
    kind = r.randrange(3)
    piece = b"FRAME\n" + r.randbytes(w * h * 3 // 2) if kind == 0 else bytes(65536) if kind == 1 else b"YUV4MPEG2 " + b"W64 " * 16000
    args = [] if kind != 1 else ["--size", "%dx%d" % (w, h), "--fps", "25"]
    p = subprocess.Popen([o.tool, *args, "--threads", str(r.randrange(1, 5)), "-", "-o", "/dev/null" if r.random() < 0.5 else "-"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
    # Zeros are pictures as well, and about fifty of them are held to look ahead; only a header without an end must not grow.
    if len(seen) >= 2 and seen[1] > seen[0] + 20000 and kind == 2 or seen and max(seen) > 700000:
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
