#!/usr/bin/env python3
"""Writes streams that are made to waste memory or time: python3 -I make_hostile.py DIRECTORY

All of them are allowed by the syntax. slices_*: one slice for each macroblock, each with weights for 32 pictures; large: the largest pictures of
level 5.2 that repeat the first one, with 16 reference pictures and 16 held back; gaps: every picture jumps over 65,000 numbers;
sets: new parameter sets before every picture. pairs_1080p: one slice for each pair of macroblocks, with the same weights. fields_large: the
largest pictures as fields with 10 bits in 4:2:2, each repeating the one before, and 16 reference frames.
"""
import os
import sys


class Pen:
    def __init__(self):
        self.b = []

    def u(self, n, x):
        self.b += [x >> (n - 1 - i) & 1 for i in range(n)]
        return self

    def ue(self, x):
        n = (x + 1).bit_length()
        return self.u(2 * n - 1, x + 1)

    def se(self, x):
        return self.ue(2 * x - 1 if x > 0 else -2 * x)

    def unit(self):
        b = self.b + [1]
        b += [0] * (-len(b) % 8)
        raw = bytes(int("".join(map(str, b[i:i + 8])), 2) for i in range(0, len(b), 8))
        out, zeros = bytearray(b"\0\0\1"), 0
        for x in raw:
            if zeros >= 2 and x <= 3:
                out.append(3)
                zeros = 0
            out.append(x)
            zeros = zeros + 1 if x == 0 else 0
        return bytes(out)


def sets(wide, high, refs, weighted=0, num_bits=4, gaps=0, kind=0, active=1, qp=0):
    s = Pen().u(8, 0x67).u(8, 77).u(8, 0).u(8, 52).ue(0).ue(num_bits - 4).ue(kind)
    if kind == 0:
        s.ue(12)
    elif kind == 1:
        s.u(1, 0).se(0).se(0).ue(255)
        for _ in range(255):
            s.se(1)
    s.ue(refs).u(1, gaps).ue(wide - 1).ue(high - 1).u(1, 1).u(1, 1).u(1, 0).u(1, 0)
    p = Pen().u(8, 0x68).ue(0).ue(0).u(2, 0).ue(0).ue(active - 1).ue(0).u(1, weighted).u(2, 0).se(qp).se(0).se(0).u(3, 4)
    return s.unit() + p.unit()


def intra(wide, high, **k):
    p = Pen().u(8, 0x65).ue(0).ue(7).ue(0).u(k.get("num_bits", 4), 0).ue(0)
    if k.get("kind", 0) == 0:
        p.u(16, 0)
    elif k["kind"] == 1:
        p.se(0)
    p.u(2, 0).se(0).ue(1)
    # mb_type 3 (prediction from the mean), chroma mode 0, no change of QP, and an empty block of DC values.
    p.b += (Pen().ue(3).ue(0).se(0).u(1, 1).b) * (wide * high)
    return p.unit()


def sets_free(wide, high, refs, weighted=0, active=1, pairs=0, chroma=1, bits=8):
    """Sets of the High 4:2:2 profile for video that allows fields; `high` is that of a frame."""
    s = Pen().u(8, 0x67).u(8, 122).u(8, 0).u(8, 52).ue(0).ue(chroma).ue(bits - 8).ue(bits - 8).u(2, 0)
    s.ue(0).ue(0).ue(12).ue(refs).u(1, 0).ue(wide - 1).ue(high // 2 - 1).u(1, 0).u(1, pairs).u(1, 1).u(1, 0).u(1, 0)
    p = Pen().u(8, 0x68).ue(0).ue(0).u(2, 0).ue(0).ue(active - 1).ue(0).u(1, weighted).u(2, 0).se(0).se(0).se(0).u(3, 4)
    return s.unit() + p.unit()


def intra_free(wide, high, pairs=0):
    p = Pen().u(8, 0x65).ue(0).ue(7).ue(0).u(4, 0).u(1, 0).ue(0).u(16, 0).u(2, 0).se(0).ue(1)
    one = Pen().ue(3).ue(0).se(0).u(1, 1).b
    # Every other pair belongs to fields.
    p.b += ([0] + one + one + [1] + one + one) * (wide * high // 4) if pairs else one * (wide * high)
    return p.unit()


def main():
    top = sys.argv[1]
    os.makedirs(top, exist_ok=True)

    def write(name, data):
        with open(os.path.join(top, name + ".h264"), "wb") as f:
            f.write(data)

    for name, wide, high, count in (("slices_1080p", 120, 68, 60), ("slices_large", 192, 192, 24)):
        out = [sets(wide, high, 1, weighted=1, active=32), intra(wide, high)]
        for n in range(1, count):
            for mb in range(wide * high):
                p = Pen().u(8, 0x41).ue(mb).ue(5).ue(0).u(4, n % 16).u(16, 2 * n).u(1, 1).ue(0).u(1, 0)
                p.ue(0).ue(0).u(2, 0).u(1, 0).se(0).ue(1).ue(1)
                out.append(p.unit())
        write(name, b"".join(out))
    out = [sets(192, 192, 16), intra(192, 192)]
    for n in range(1, 200):
        out.append(Pen().u(8, 0x41).ue(0).ue(5).ue(0).u(4, n % 16).u(16, 2 * n).u(1, 0).u(1, 0).u(1, 0).se(0).ue(1).ue(192 * 192).unit())
    write("large", b"".join(out))
    out = [sets(8, 8, 16, num_bits=16, gaps=1, kind=1), intra(8, 8, num_bits=16, kind=1)]
    num = 0
    for n in range(1, 60):
        num = (num + 65000) % 65536
        p = Pen().u(8, 0x41).ue(0).ue(7).ue(0).u(16, num).se(0).u(1, 0).se(0).ue(1)
        p.b += (Pen().ue(3).ue(0).se(0).u(1, 1).b) * 64
        out.append(p.unit())
    write("gaps", b"".join(out))
    out = []
    for n in range(3000):
        out += [sets(8, 8, 1, qp=n % 20), intra(8, 8)]
    write("sets", b"".join(out))
    wide, high = 120, 68
    out = [sets_free(wide, high, 1, weighted=1, active=32, pairs=1), intra_free(wide, high, 1)]
    for n in range(1, 60):
        for pair in range(wide * high // 2):
            p = Pen().u(8, 0x41).ue(pair).ue(5).ue(0).u(4, n % 16).u(1, 0).u(16, 2 * n).u(1, 1).ue(0).u(1, 0)
            p.ue(0).ue(0).u(2, 0).u(1, 0).se(0).ue(1).ue(2)
            out.append(p.unit())
    write("pairs_1080p", b"".join(out))
    wide, high = 192, 192
    out = [sets_free(wide, high, 16, chroma=2, bits=10), intra_free(wide, high)]
    for n in range(1, 100):
        for bottom in range(2):
            p = Pen().u(8, 0x41).ue(0).ue(5).ue(0).u(4, n % 16).u(1, 1).u(1, bottom).u(16, 2 * n + bottom).u(1, 0).u(1, 0).u(1, 0).se(0).ue(1)
            out.append(p.ue(wide * high // 2).unit())
    write("fields_large", b"".join(out))


main()
