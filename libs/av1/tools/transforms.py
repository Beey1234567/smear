#!/usr/bin/env python3
"""Writes flows.blood: the one-dimensional inverse transforms of AV1 (7.13.2) as straight code.

    python3 -I transforms.py OUT_DIR

The steps are those of the specification, in its order, so every rounding and every clamp happens where it does there. The script only
follows which numbers are 0 because the coefficients behind a certain place are, and leaves their calculations out.
"""
import math
import os
import sys

COS = [int(math.floor(4096 * math.cos(i * math.pi / 128) + 0.5)) for i in range(65)]


def cos128(a):
    a &= 255
    if a <= 64:
        return COS[a]
    if a <= 128:
        return -COS[128 - a]
    if a <= 192:
        return -COS[a - 128]
    return COS[256 - a]


def sin128(a):
    return cos128(a - 64)


def brev(bits, x):
    return sum(((x >> i) & 1) << (bits - 1 - i) for i in range(bits))


class Flow:
    """Follows the array T through the steps. An entry is the name of a variable, or None for 0."""

    def __init__(self, n, used):
        self.t = ["t[%d]" % i if i < used else None for i in range(n)]
        self.lines, self.count = [], 0
        for i in range(used):
            self.t[i] = self.let("t[%d]" % i)

    def let(self, what):
        # An array, not names: the compiler has a limit for how many names one function can introduce after each other.
        name = "x[%d]" % self.count
        self.count += 1
        self.lines.append("%s = %s" % (name, what))
        return name

    def b(self, a, b, angle, flip):
        x, y = self.t[a], self.t[b]
        c, s = cos128(angle), sin128(angle)
        if x is None and y is None:
            return
        if y is None:
            p, q = self.let("scale(%s, %d)" % (x, c)), self.let("scale(%s, %d)" % (x, s))
        elif x is None:
            p, q = self.let("scale(%s, %d)" % (y, -s)), self.let("scale(%s, %d)" % (y, c))
        elif c == s:
            p, q = self.let("scale(%s - %s, %d)" % (x, y, c)), self.let("scale(%s + %s, %d)" % (x, y, c))
        elif c == -s:
            p, q = self.let("scale(%s + %s, %d)" % (x, y, c)), self.let("scale(%s - %s, %d)" % (y, x, c))
        else:
            p, q = self.let("turn(%s, %s, %d, %d)" % (x, y, c, -s)), self.let("turn(%s, %s, %d, %d)" % (x, y, s, c))
        self.t[a], self.t[b] = (q, p) if flip else (p, q)

    def h(self, a, b, flip):
        if flip:
            a, b = b, a
        x, y = self.t[a], self.t[b]
        if x is None and y is None:
            return
        if y is None:
            self.t[b] = x
            return
        if x is None:
            self.t[a], self.t[b] = y, self.let("hold(zero - %s, lo, hi)" % y)
            return
        self.t[a], self.t[b] = self.let("hold(%s + %s, lo, hi)" % (x, y)), self.let("hold(%s - %s, lo, hi)" % (x, y))

    def end(self):
        for i, v in enumerate(self.t):
            self.lines.append("t[%d] = %s" % (i, v or "zero"))


def dct(n, used):
    f = Flow(1 << n, used)
    B, H = f.b, f.h
    f.t = [f.t[brev(n, i)] for i in range(1 << n)]
    if n == 6:
        for i in range(16):
            B(32 + i, 63 - i, 63 - 4 * brev(4, i), 0)
    if n >= 5:
        for i in range(8):
            B(16 + i, 31 - i, 6 + (brev(3, 7 - i) << 3), 0)
    if n == 6:
        for i in range(16):
            H(32 + i * 2, 33 + i * 2, i & 1)
    if n >= 4:
        for i in range(4):
            B(8 + i, 15 - i, 12 + (brev(2, 3 - i) << 4), 0)
    if n >= 5:
        for i in range(8):
            H(16 + 2 * i, 17 + 2 * i, i & 1)
    if n == 6:
        for i in range(4):
            for j in range(2):
                B(62 - i * 4 - j, 33 + i * 4 + j, 60 - 16 * brev(2, i) + 64 * j, 1)
    if n >= 3:
        for i in range(2):
            B(4 + i, 7 - i, 56 - 32 * i, 0)
    if n >= 4:
        for i in range(4):
            H(8 + 2 * i, 9 + 2 * i, i & 1)
    if n >= 5:
        for i in range(2):
            for j in range(2):
                B(30 - 4 * i - j, 17 + 4 * i + j, 24 + (j << 6) + ((1 - i) << 5), 1)
    if n == 6:
        for i in range(8):
            for j in range(2):
                H(32 + i * 4 + j, 35 + i * 4 - j, i & 1)
    for i in range(2):
        B(2 * i, 2 * i + 1, 32 + 16 * i, 1 - i)
    if n >= 3:
        for i in range(2):
            H(4 + 2 * i, 5 + 2 * i, i)
    if n >= 4:
        for i in range(2):
            B(14 - i, 9 + i, 48 + 64 * i, 1)
    if n >= 5:
        for i in range(4):
            for j in range(2):
                H(16 + 4 * i + j, 19 + 4 * i - j, i & 1)
    if n == 6:
        for i in range(2):
            for j in range(4):
                B(61 - i * 8 - j, 34 + i * 8 + j, 56 - i * 32 + (j >> 1) * 64, 1)
    for i in range(2):
        H(i, 3 - i, 0)
    if n >= 3:
        B(6, 5, 32, 1)
    if n >= 4:
        for i in range(2):
            for j in range(2):
                H(8 + 4 * i + j, 11 + 4 * i - j, i)
    if n >= 5:
        for i in range(4):
            B(29 - i, 18 + i, 48 + (i >> 1) * 64, 1)
    if n == 6:
        for i in range(4):
            for j in range(4):
                H(32 + 8 * i + j, 39 + 8 * i - j, i & 1)
    if n >= 3:
        for i in range(4):
            H(i, 7 - i, 0)
    if n >= 4:
        for i in range(2):
            B(13 - i, 10 + i, 32, 1)
    if n >= 5:
        for i in range(2):
            for j in range(4):
                H(16 + i * 8 + j, 23 + i * 8 - j, i)
    if n == 6:
        for i in range(8):
            B(59 - i, 36 + i, 48 if i < 4 else 112, 1)
    if n >= 4:
        for i in range(8):
            H(i, 15 - i, 0)
    if n >= 5:
        for i in range(4):
            B(27 - i, 20 + i, 32, 1)
    if n == 6:
        for i in range(8):
            H(32 + i, 47 - i, 0)
            H(48 + i, 63 - i, 1)
    if n >= 5:
        for i in range(16):
            H(i, 31 - i, 0)
    if n == 6:
        for i in range(8):
            B(55 - i, 40 + i, 32, 1)
        for i in range(32):
            H(i, 63 - i, 0)
    f.end()
    return f


def adst(n, used):
    f = Flow(1 << n, used)
    B, H = f.b, f.h
    n0 = 1 << n
    f.t = [f.t[i - 1 if i & 1 else n0 - i - 1] for i in range(n0)]
    if n == 3:
        for i in range(4):
            B(2 * i, 2 * i + 1, 60 - 16 * i, 1)
        for i in range(4):
            H(i, 4 + i, 0)
        for i in range(2):
            B(4 + 3 * i, 5 + i, 48 - 32 * i, 1)
        for i in range(2):
            for j in range(2):
                H(4 * j + i, 2 + 4 * j + i, 0)
        for i in range(2):
            B(2 + 4 * i, 3 + 4 * i, 32, 1)
    else:
        for i in range(8):
            B(2 * i, 2 * i + 1, 62 - 8 * i, 1)
        for i in range(8):
            H(i, 8 + i, 0)
        for i in range(2):
            B(8 + 2 * i, 9 + 2 * i, 56 - 32 * i, 1)
            B(13 + 2 * i, 12 + 2 * i, 8 + 32 * i, 1)
        for i in range(4):
            for j in range(2):
                H(8 * j + i, 4 + 8 * j + i, 0)
        for i in range(2):
            for j in range(2):
                B(4 + 8 * j + 3 * i, 5 + 8 * j + i, 48 - 32 * i, 1)
        for i in range(2):
            for j in range(4):
                H(4 * j + i, 2 + 4 * j + i, 0)
        for i in range(4):
            B(2 + 4 * i, 3 + 4 * i, 32, 1)
    old = list(f.t)
    for i in range(n0):
        a, b, c, d = (i >> 3) & 1, ((i >> 2) ^ (i >> 3)) & 1, ((i >> 1) ^ (i >> 2)) & 1, (i ^ (i >> 1)) & 1
        v = old[((d << 3) | (c << 2) | (b << 1) | a) >> (4 - n)]
        f.t[i] = "zero - %s" % v if i & 1 and v else v
    f.end()
    return f


with open(os.path.join(sys.argv[1], "flows.blood"), "w") as out:
    out.write("/// Made by libs/av1/tools/transforms.py: the inverse transforms of 7.13.2 for eight rows or columns side by side; do not edit.\n"
              "/// The last number of a name says how many coefficients may be other than 0. Results are clamped to `lo` and `hi` where the\n"
              "/// specification does it. Numbers have at most 18 bits and factors 13, so that sums of two products fit into 32 bits.\nnamespace av1\n\n")
    names = []
    for kind, n, used in [("dct", 2, 4), ("dct", 3, 8), ("dct", 3, 4), ("dct", 4, 16), ("dct", 4, 8), ("dct", 4, 4), ("dct", 5, 32), ("dct", 5, 16), ("dct", 5, 8), ("dct", 6, 32), ("dct", 6, 16), ("dct", 6, 8),
                          ("adst", 3, 8), ("adst", 4, 16), ("adst", 4, 8)]:
        f = (dct if kind == "dct" else adst)(n, used)
        out.write("@overflow(wrap)\npub fn %s_%d_%d(mut t: [simd<i32, 8>; 64], lo: simd<i32, 8>, hi: simd<i32, 8>) {\n    let zero = std.simd.i32x8.splat(0)\n    let x: [simd<i32, 8>; %d] = [zero; %d]\n" % (kind, 1 << n, used, f.count, f.count))
        for line in f.lines:
            out.write("    %s\n" % line)
        out.write("}\n\n")
