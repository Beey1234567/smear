#!/usr/bin/env python3
"""Runs bbwebp on broken files, broken command lines and files that claim much, and measures time and memory of each run.

    python3 -I hostile.py BBWEBP WEBP_FILE RAW_YUV_1080P WORK_DIR

Every run has to end within five seconds with a message and status 1 or 2, or with success where that is right; a status of 101 or a
signal is a crash.
"""
import os
import resource
import shutil
import signal
import struct
import subprocess
import sys
import time

bb, good, yuv, work = sys.argv[1:5]
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work + "/out")
wrong = 0


def small_files():
    """No file may get larger than 100 kB; writing more fails as on a full disk."""
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (100000, 100000))


def run(name, args, want, data=None, most_mb=1200, seconds=5, before=None, says=""):
    """`want` is the status that is expected, `says` a part of the message."""
    global wrong
    t = time.perf_counter()
    # `time` starts the program out of a small process; out of this one its memory would be counted too.
    p = subprocess.Popen(["/usr/bin/time", "-q", "-o", work + "/mem", "-f", "%M", bb, *args], preexec_fn=before, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(work + "/err", "wb"))
    if data is not None:
        try:
            p.stdin.write(data)
            p.stdin.close()
        except BrokenPipeError:
            pass
    code = p.wait()
    t = time.perf_counter() - t
    mb = int(open(work + "/mem").read().split()[-1]) // 1024
    said = open(work + "/err", errors="replace").read().strip().split("\n")[0].replace(work + "/", "")
    ok = code == want and t < seconds and mb < most_mb and (want == 0 or said) and says in said
    wrong += not ok
    print(f"{'ok   ' if ok else 'WRONG'} {name}: status {code}, {t:.2f} s, {mb} MB{': ' + said[:150] if said else ''}")


def riff(chunks):
    body = b"WEBP" + b"".join(n + struct.pack("<I", len(d)) + d + b"\0" * (len(d) & 1) for n, d in chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def bits(values):
    """Bits, lowest first, from (value, count)."""
    v = n = 0
    for x, c in values:
        v |= x << n
        n += c
    return v.to_bytes((n + 7) // 8, "little")


def file(name, data):
    open(f"{work}/{name}", "wb").write(data)
    return f"{work}/{name}"


def lossless(w, h, rest, more=b""):
    return riff([(b"VP8L", b"\x2f" + bits([(w - 1, 14), (h - 1, 14), (0, 4), *rest]) + more)])


d = open(good, "rb").read()
out = ["-o", work + "/out"]
ONE = [(1, 1), (0, 1), (0, 1), (0, 1)]  # a code with the single symbol 0
run("a good file", ["decode", good, *out], 0)
run("an empty file", ["decode", file("empty.webp", b""), *out], 1)
run("one byte", ["decode", file("one.webp", b"R"), *out], 1)
run("a file that is not there", ["decode", work + "/none.webp", *out], 1)
run("a folder as input", ["decode", work, *out], 1)
run("half a file", ["decode", file("half.webp", d[: len(d) // 2]), *out], 1)
run("half a file with its size made right", ["decode", file("half2.webp", d[:4] + struct.pack("<I", len(d) // 2 - 8) + d[8 : len(d) // 2]), *out], 1)
run("a good file among broken ones", ["decode", work + "/half.webp", good, work + "/one.webp", *out], 1)
# 16384 x 16384 pixels out of 30 bytes.
bomb = lossless(16384, 16384, [(0, 1), (0, 1), (0, 1), *ONE * 5])
run("268 million pixels in 50 bytes", ["decode", file("bomb.webp", bomb), *out], 1, most_mb=50)
run("the same, asked for", ["decode", "--most-pixels", "300000000", work + "/bomb.webp", "-o", "-"], 0, most_mb=1200, seconds=15)
run("100 million pixels in 50 bytes", ["decode", file("bomb2.webp", lossless(10000, 10000, [(0, 1), (0, 1), (0, 1), *ONE * 5])), "-o", "-"], 0, most_mb=600)
for i in range(4):
    file(f"many{i}.webp", lossless(6000, 6000, [(0, 1), (0, 1), (0, 1), *ONE * 5]))
run("four of 36 million pixels at once", ["decode", *[f"{work}/many{i}.webp" for i in range(4)], "--format", "rgb24", *out], 0, most_mb=500)
for i in range(4):
    os.remove(f"{work}/out/many{i}.pam")
# An entropy image that names 65,536 groups of codes, which are not there.
run("65,536 groups of codes", ["decode", file("groups.webp", lossless(1024, 1024, [(0, 1), (0, 1), (1, 1), (0, 3), (0, 1), (1, 1), (1, 1), (0, 1), (0, 1), (255, 8), (1, 1), (0, 1), (1, 1), (255, 8), *ONE * 3], bytes(200000))), *out], 1)
canvas = struct.pack("<I", 2) + b"\xff\xff\xff" + b"\xff\xff\x00"
run("an animation of 16777216 x 65536", ["decode", file("canvas.webp", riff([(b"VP8X", canvas)])), *out], 1, most_mb=50)
frame = lossless(4000, 4000, [(0, 1), (0, 1), (0, 1), *ONE * 5])[12:]
head = b"\0" * 6 + (3999).to_bytes(3, "little") * 2 + b"\x01\0\0\0"
run("an animation of 6 pictures of 16 million pixels", ["decode", file("long.webp", riff([(b"VP8X", struct.pack("<I", 2) + (3999).to_bytes(3, "little") * 2), (b"ANIM", bytes(6))] + [(b"ANMF", head + frame)] * 6)), *out], 0, most_mb=1200)
run("many empty chunks", ["decode", file("chunks.webp", riff([(b"VP8X", bytes(10))] + [(b"ABCD", b"")] * 2000000)), *out], 1)

pic = open(yuv, "rb").read(1920 * 1080 * 3 // 2)
enc = ["encode", "--size", "1920x1080", "--format", "yuv420p"]
name = ["-o", work + "/out/%05d.webp"]
run("no input at all", [*enc, "-", *name], 1, b"")
run("one byte too few", [*enc, "-", *name], 1, pic[:-1])
run("a picture and a half", [*enc, "-", *name], 1, pic + pic[:1000])
run("half a picture in a file", [*enc, file("short.yuv", pic[:1000]), *name], 1)
run("two pictures for one name", [*enc, "-", "-o", work + "/out/a.webp"], 1, pic * 2)
run("a folder that is not there", [*enc, "-", "-o", work + "/no/%d.webp"], 1, pic)
run("a file in place of a folder", [*enc, "-", "-o", good + "/%d.webp"], 1, pic)
run("a disk that is full after 100 kB", ["encode", "--size", "1920x1080", "--format", "rgb24", "--lossless", "-", *name], 1, os.urandom(1920 * 1080 * 3), before=small_files, says="cannot write")
left = [f for f in os.listdir(work + "/out") if f.endswith((".webp", ".part"))]
print(f"{'WRONG' if left else 'ok   '} nothing is left of it: {left}")
wrong += bool(left)
run("no size", ["encode", "--format", "rgb24", "-", *name], 1, pic)
run("size 0x0", ["encode", "--size", "0x0", "--format", "rgb24", "-", *name], 1, pic)
run("size 16384x1", ["encode", "--size", "16384x1", "--format", "rgb24", "-", *name], 1, pic)
run("size 99999999999999999999x1", ["encode", "--size", "99999999999999999999x1", "--format", "rgb24", "-", *name], 1, pic)
run("quality 101", [*enc, "--quality", "101", "-", *name], 1, pic)
run("lossless from YUV", [*enc, "--lossless", "-", *name], 1, pic)
run("an unknown option", [*enc, "--fast", "1", "-", *name], 1, pic)
run("no command", [], 2)
run("the widest picture, 16383x1", ["encode", "--size", "16383x1", "--format", "rgb24", "--lossless", "-", *name], 0, os.urandom(16383 * 3))
run("the highest, 1x16383, lossy", ["encode", "--size", "1x16383", "--format", "rgba", "-", *name], 0, os.urandom(16383 * 4))

# A pipe without end: stopped after four seconds, looked at while it runs.
p = subprocess.Popen(f"yes endless | '{bb}' encode --size 1920x1080 --format rgb24 - -o '{work}/out/e%d.webp'", shell=True, stderr=subprocess.DEVNULL, start_new_session=True)
most = 0
end = time.time() + 4
while time.time() < end:
    time.sleep(0.1)
    for q in os.listdir("/proc"):
        try:
            if q.isdigit() and os.readlink(f"/proc/{q}/exe") == os.path.realpath(bb):
                most = max(most, int(open(f"/proc/{q}/status").read().split("VmHWM:")[1].split()[0]) // 1024)
        except OSError:
            pass
os.killpg(p.pid, 15)
p.wait()
n = len([f for f in os.listdir(work + "/out") if f.startswith("e") and f.endswith(".webp")])
print(f"{'ok   ' if 0 < most < 500 and n else 'WRONG'} input without end, stopped after 4 s: {n} pictures, at most {most} MB")
wrong += not (0 < most < 500 and n)
shutil.rmtree(work)
print(f"{wrong} wrong")
sys.exit(1 if wrong else 0)
