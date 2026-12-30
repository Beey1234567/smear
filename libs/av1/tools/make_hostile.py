#!/usr/bin/env python3
"""Writes streams that are made to waste memory or time: python3 -I make_hostile.py DIRECTORY (needs aomenc and ffmpeg)

All of them follow the syntax. The pictures are black and have the largest size that is allowed, so that a few bytes stand for 35 million
samples. again: a key frame and two that need it, 100 times. show: one picture with film
grain shown 300 times by three bytes each. tiles: the same with pictures in 256 tiles. headers: 200,000 sequence headers.
"""
import os
import struct
import subprocess
import sys


def encode(top, name, size, frames, options):
    raw, out = os.path.join(top, name + ".y4m"), os.path.join(top, name + ".part")
    pix = "yuv420p10le" if "--bit-depth=10" in options else "yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=%s:r=10,format=%s" % (size, pix), "-frames:v", str(frames), "-strict", "-1", "-y", raw], check=True)
    cmd = ["aomenc", "-q", "--ivf", "--rt", "--cpu-used=9", "--lag-in-frames=0", "--threads=1", "--disable-warning-prompt", "--kf-max-dist=9999", "-o", out] + options + [raw]
    subprocess.run(cmd, check=True, capture_output=True)
    b = open(out, "rb").read()
    os.remove(raw)
    os.remove(out)
    units, at = [], 32
    while at < len(b):
        n = struct.unpack_from("<I", b, at)[0]
        units.append(b[at + 12:at + 12 + n])
        at += 12 + n
    return units


def sized(kind, data):
    n, size = len(data), b""
    while n > 127:
        size += bytes([n & 127 | 128])
        n >>= 7
    return bytes([kind << 3 | 2]) + size + bytes([n]) + data


def obus(unit):
    at = 0
    while at < len(unit):
        kind, k, n, shift = unit[at] >> 3 & 15, at + 1, 0, 0
        while True:
            n |= (unit[k] & 127) << shift
            shift += 7
            k += 1
            if unit[k - 1] < 128:
                break
        yield kind, unit[k:k + n]
        at = k + n


def main():
    top = sys.argv[1]
    os.makedirs(top, exist_ok=True)

    def write(name, data):
        with open(os.path.join(top, name + ".obu"), "wb") as f:
            f.write(data)
        print(name, len(data), "bytes")

    start = b"\x12\x00"
    big = encode(top, "big", "16384x2176", 3, ["--bit-depth=10", "--input-bit-depth=10", "--film-grain-test=1"])
    write("again", (big[0] + big[1] + big[2]) * 100)
    # A header that only shows the picture in slot 0 again.
    write("show", big[0] + (start + sized(3, b"\x88")) * 300)
    tiles = encode(top, "tiles", "4096x4096", 3, ["--tile-columns=4", "--tile-rows=4", "--sb-size=64"])
    write("tiles", (tiles[0] + tiles[1] + tiles[2]) * 100)
    small = encode(top, "small", "64x64", 2, [])
    sequence = [d for k, d in obus(small[0]) if k == 1][0]
    write("headers", start + sized(1, sequence) * 200000 + small[0] + small[1])


main()
