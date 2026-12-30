#!/usr/bin/env python3
"""Writes flows.blood: the one-dimensional transforms of AV1, inverse and forward, for sixteen rows or columns of 16 bit numbers side by side.

    python3 -I transforms.py OUT_DIR

The inverse steps are those of libs/av1/tools/transforms.py, in the same order, so every rounding and every clamp happens where the decoder has it. The forward ones are
the same steps turned around: the last one first, each with its rows and columns exchanged. That makes the exact inverse, up to rounding, times a factor that
all sizes have in both directions. The script only follows which numbers are 0 and leaves their calculations out.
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
    """Follows the array T through the steps. An entry is the name of a variable, or None for 0. The steps are noted, too."""

    def __init__(self, n, used):
        self.t = ["t[%d]" % i if i < used else None for i in range(n)]
        self.lines, self.count, self.ops = [], 0, []
        for i in range(used):
            self.t[i] = self.let("t[%d]" % i)

    def let(self, what):
        name = "x[%d]" % self.count
        self.count += 1
        self.lines.append("%s = %s" % (name, what))
        return name

    def turn(self, x, y, c, s):
        """x * c + y * s"""
        if x is None and y is None:
            return None
        if y is None:
            return self.let("scale(%s, %d)" % (x, c))
        if x is None:
            return self.let("scale(%s, %d)" % (y, s))
        return self.let("turn(%s, %s, %d, %d)" % (x, y, c, s))

    def b(self, a, b, angle, flip):
        c, s = cos128(angle), sin128(angle)
        m = [(s, c), (c, -s)] if flip else [(c, -s), (s, c)]
        self.ops.append((a, b, m))
        x, y = self.t[a], self.t[b]
        self.t[a], self.t[b] = self.turn(x, y, *m[0]), self.turn(x, y, *m[1])

    def h(self, a, b, flip):
        if flip:
            a, b = b, a
        self.ops.append((a, b, None))
        x, y = self.t[a], self.t[b]
        if x is None and y is None:
            return
        if y is None:
            self.t[b] = x
            return
        if x is None:
            self.t[a], self.t[b] = y, self.let("zero.sat_sub(%s)" % y)
            return
        self.t[a], self.t[b] = self.let("%s.sat_add(%s)" % (x, y)), self.let("%s.sat_sub(%s)" % (x, y))

    def end(self):
        for i, v in enumerate(self.t):
            self.lines.append("t[%d] = %s" % (i, v or "zero"))


def dct(n, used):
    f = Flow(1 << n, used)
    B, H = f.b, f.h
    f.order = [brev(n, i) for i in range(1 << n)]
    f.last = [(i, 1) for i in range(1 << n)]
    f.t = [f.t[i] for i in f.order]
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
    f.order = [i - 1 if i & 1 else n0 - i - 1 for i in range(n0)]
    f.last = []
    f.t = [f.t[i] for i in f.order]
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
        k = ((d << 3) | (c << 2) | (b << 1) | a) >> (4 - n)
        f.last.append((k, -1 if i & 1 else 1))
        f.t[i] = "zero - %s" % old[k] if i & 1 and old[k] else old[k]
    f.end()
    return f


def forward(kind, n, wanted):
    """The steps of an inverse transform turned around. Only the first `wanted` results are needed."""
    f = kind(n, 1 << n)
    size = 1 << n
    # What each line of the calculation is made of, so that those that nobody needs can be left out.
    made = []

    def let(what, *of):
        made.append((what, of))
        return len(made) - 1
    t = [None] * size
    first = [let("t[%d]" % i) for i in range(size)]
    for i, (k, sign) in enumerate(f.last):
        t[k] = first[i] if sign > 0 else let("zero - {}", first[i])
    for a, b, m in reversed(f.ops):
        x, y = t[a], t[b]
        if m is None:
            t[a], t[b] = let("{} + {}", x, y), let("{} - {}", x, y)
        else:
            t[a], t[b] = let("turn({}, {}, %d, %d)" % (m[0][0], m[1][0]), x, y), let("turn({}, {}, %d, %d)" % (m[0][1], m[1][1]), x, y)
    out = [None] * size
    for i, k in enumerate(f.order):
        out[k] = t[i]
    need, todo = set(), [out[k] for k in range(wanted)]
    while todo:
        i = todo.pop()
        if i not in need:
            need.add(i)
            todo += made[i][1]
    name, lines = {}, []
    for i, (what, of) in enumerate(made):
        if i in need:
            name[i] = "x[%d]" % len(name)
            lines.append("%s = %s" % (name[i], what.format(*(name[k] for k in of))))
    lines += ["t[%d] = %s" % (k, name[out[k]]) for k in range(wanted)]
    return lines, len(name)


HEAD = """/// Made by libs/av1enc/tools/transforms.py: the transforms for sixteen rows or columns side by side; do not edit.
///
/// Inverse ones (`back`): the last number of a name says how many coefficients may be other than 0. Sums are kept within 16 bits, as the format wants it for video of
/// 8 bits; products are sums of two with 28 bits, and what is left of them fits into 16 bits for every coefficient that comes from samples.
/// Forward ones (`ahead`): the last number says how many results are made. Differences have 9 bits and no transform here makes them more than 45 times
/// as large in one direction; see transform.blood for the shifts between both directions.
namespace av1enc

"""


def put(out, name, lines, count):
    out.write("@inline(never)\n@overflow(wrap)\npub fn %s(mut t: [simd<i16, 16>; 64]) {\n    let zero = std.simd.i16x16.splat(0)\n    let x: [simd<i16, 16>; %d] = [zero; %d]\n" % (name, count, count))
    for line in lines:
        out.write("    %s\n" % line)
    out.write("}\n\n")


with open(os.path.join(sys.argv[1], "flows.blood"), "w") as out:
    out.write(HEAD)
    for name, n, used in [("dct", 2, 4), ("dct", 3, 8), ("dct", 3, 4), ("dct", 4, 16), ("dct", 4, 8), ("dct", 4, 4), ("dct", 5, 32), ("dct", 5, 16), ("dct", 5, 8), ("dct", 6, 32), ("dct", 6, 16), ("dct", 6, 8),
                          ("adst", 3, 8), ("adst", 4, 16), ("adst", 4, 8)]:
        f = (dct if name == "dct" else adst)(n, used)
        put(out, "back_%s_%d_%d" % (name, 1 << n, used), f.lines, f.count)
    for name, n, wanted in [("dct", 2, 4), ("dct", 3, 8), ("dct", 4, 16), ("dct", 5, 32), ("dct", 6, 32), ("adst", 3, 8), ("adst", 4, 16)]:
        lines, count = forward(dct if name == "dct" else adst, n, wanted)
        put(out, "ahead_%s_%d_%d" % (name, 1 << n, wanted), lines, count)
