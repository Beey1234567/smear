#!/usr/bin/env python3
"""Makes streams that are allowed by the syntax and meant to waste memory or time, and decodes them.

    python3 -I make_hostile.py BBVP9 DIR > hostile.txt

Prints time, peak memory, status and message for one and for eight threads. Pictures go to /dev/null.
"""
import os
import random
import struct
import subprocess
import sys
import time

tool, work = sys.argv[1:3]
os.makedirs(work, exist_ok=True)


class Bits:
    def __init__(self):
        self.s = ""

    def put(self, v, n):
        self.s += format(v, "0%db" % n)

    def bytes(self):
        s = self.s + "0" * (-len(self.s) % 8)
        return bytes(int(s[i:i + 8], 2) for i in range(0, len(s), 8))


def key_frame(w, h, fill=None, shown=1, q=200):
    """A key frame. `fill(i)` gives the data of each tile; zeros mean the most likely value everywhere, random bytes mean many coefficients."""
    fill = fill or zeros(w * h // 32 + 3000)
    b = Bits()
    b.put(2, 2), b.put(0, 2), b.put(0, 1), b.put(0, 1), b.put(shown, 1), b.put(0, 1)
    b.put(0x498342, 24), b.put(1, 3), b.put(0, 1)
    b.put(w - 1, 16), b.put(h - 1, 16), b.put(0, 1)
    b.put(1, 1), b.put(0, 1), b.put(0, 2)
    b.put(63, 6), b.put(0, 3), b.put(0, 1)
    b.put(q, 8), b.put(0, 3), b.put(0, 1)
    wide = (w + 63) // 64
    least = 0
    while (64 << least) < wide:
        least += 1
    most = 1
    while (wide >> most) >= 4:
        most += 1
    # As many columns of tiles as there can be.
    log = max(least, most - 1)
    b.put((1 << (log - least)) - 1, log - least) if log > least else None
    b.put(0, 1)
    second = bytes(40)
    b.put(len(second), 16)
    out = b.bytes() + second
    for i in range(1 << log):
        # Random data in the last one would not end with zeros, as a picture must.
        d = fill(i) if i + 1 < 1 << log else zeros(w * h // 32 + 3000)(i)
        out += (struct.pack(">I", len(d)) if i + 1 < 1 << log else b"") + d
    return out


def film(name, packets):
    path = os.path.join(work, name + ".ivf")
    with open(path, "wb") as f:
        f.write(b"DKIF" + struct.pack("<HH4sHHIII", 0, 32, b"VP90", 16, 16, 25, 1, 0) + bytes(4))
        for i, p in enumerate(packets):
            f.write(struct.pack("<IQ", len(p), i) + p)
    return path


rnd = random.Random(1)


def noise(n):
    return lambda i: b"\x00" + rnd.randbytes(n)


def zeros(n):
    return lambda i: bytes(n)


hidden = [key_frame(8192, 4352, shown=0) for _ in range(12)]
files = {
    "large": film("large", [key_frame(8192, 4352) for _ in range(24)]),
    "large_hidden": film("large_hidden", hidden),
    "full_1080p": film("full_1080p", [key_frame(1920, 1080, noise(1_300_000)) for _ in range(12)]),
    "full_large": film("full_large", [key_frame(8192, 4352, noise(1_500_000)) for _ in range(3)]),
    "sizes": film("sizes", [key_frame(rnd.randrange(1, 4000), rnd.randrange(1, 2200)) for _ in range(150)]),
    "long_strip": film("long_strip", [key_frame(65536, 8) for _ in range(40)] + [key_frame(8, 65536) for _ in range(40)]),
    "again": film("again", [key_frame(3840, 2160)] + [b"\x88"] * 3000),
    "too_large": film("too_large", [key_frame(65536, 65536, zeros(100))]),
    "empty_packets": film("empty_packets", [key_frame(64, 64)] + [b""] * 300000),
}
for name, path in files.items():
    for t in (1, 8):
        start = time.time()
        p = subprocess.Popen(["/usr/bin/time", "-f", "%M", tool, "decode", path, "--threads", str(t), "-o", "/dev/null"], stderr=subprocess.PIPE)
        lines = p.stderr.read().decode().strip().split("\n")
        status = p.wait()
        text = " ".join(x for x in lines[:-1] if not x.startswith("Command exited"))[:110]
        print("%s, %d threads: %.2f s, %d MB, status %d %s" % (name, t, time.time() - start, int(lines[-1]) // 1024, status, text), flush=True)
    os.remove(path)
