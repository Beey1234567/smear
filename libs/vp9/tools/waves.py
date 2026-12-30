#!/usr/bin/env python3
"""Writes libs/vp9/waves.blood: the one-dimensional inverse transforms of clause 8.7.1 as straight lines of vector operations.

    python3 -I waves.py > ../waves.blood

The procedures of the specification are carried out with names in place of numbers. A name that stands for zero makes all steps
fall away that only it needs, so the versions for blocks with few coefficients come from the same procedures.
"""
import math

COS = [round(16384 * math.cos(a * math.pi / 64)) for a in range(33)]


def cos64(a):
    a &= 127
    return COS[a] if a <= 32 else -COS[64 - a] if a <= 64 else -COS[a - 64] if a <= 96 else COS[128 - a]


def sin64(a):
    return cos64(a - 32)


def brev(n, x):
    return int(format(x, "0%db" % n)[::-1], 2)


class Lines:
    def __init__(self):
        self.out, self.n = [], 0

    def name(self, p="a"):
        self.n += 1
        return "%s%d" % (p, self.n)

    def turn(self, t, a, b, angle, flip):
        c, s = cos64(angle), sin64(angle)
        x, y = t[a], t[b]
        if x is None and y is None:
            return
        p, q = self.name(), self.name()
        if y is None:
            self.out += ["let %s = scaled(%s, %d)" % (p, x, c), "let %s = scaled(%s, %d)" % (q, x, s)]
        elif x is None:
            self.out += ["let %s = scaled(%s, %d)" % (p, y, -s), "let %s = scaled(%s, %d)" % (q, y, c)]
        else:
            self.out.append("let (%s, %s) = turned(%s, %s, %d, %d)" % (p, q, x, y, c, s))
        t[a], t[b] = (q, p) if flip else (p, q)

    def cross(self, t, a, b, flip):
        if flip:
            a, b = b, a
        x, y = t[a], t[b]
        if x is None and y is None:
            return
        if y is None:
            t[b] = x
            return
        p, q = self.name(), self.name()
        if x is None:
            self.out.append("let %s = minus(%s)" % (q, y))
            t[a], t[b] = y, q
            return
        self.out.append("let (%s, %s) = (%s + %s, %s - %s)" % (p, q, x, y, x, y))
        t[a], t[b] = p, q

    def high(self, t, s, a, b, angle):
        p, q = self.name("h"), self.name("h")
        self.out.append("let (%s, %s) = turned_high(%s, %s, %d, %d)" % (p, q, t[a], t[b], cos64(angle), sin64(angle)))
        s[a], s[b] = q, p

    def cross_high(self, t, s, a, b):
        p, q = self.name(), self.name()
        self.out.append("let (%s, %s) = crossed_high(%s, %s)" % (p, q, s[a], s[b]))
        t[a], t[b] = p, q

    def dct(self, t, n):
        n0, n1, n2, n3 = 1 << n, 1 << (n - 1), 1 << (n - 2), (1 << n) >> 3
        if n == 2:
            self.turn(t, 0, 1, 16, True)
        else:
            self.dct(t, n - 1)
        for i in range(n2):
            self.turn(t, n1 + i, n0 - 1 - i, 32 - brev(5, n1 + i), False)
        if n >= 3:
            for i in range(n3):
                for j in range(2):
                    self.cross(t, n1 + 4 * i + 2 * j, n1 + 1 + 4 * i + 2 * j, j)
        if n == 5:
            for i in range(2):
                for j in range(2):
                    self.turn(t, n0 - n + 3 - n2 * j - 4 * i, n1 + n - 4 + n2 * j + 4 * i, 28 - 16 * i + 56 * j, True)
            for i in range(2):
                for j in range(4):
                    self.cross(t, n1 + n3 * j + i, n1 + n2 - 5 + n3 * j - i, j & 1)
        if n >= 4:
            for i in range(2 if n == 5 else 1):
                for j in range(2):
                    self.turn(t, n0 - n + 2 - i - n2 * j, n1 + n - 3 + i + n2 * j, 24 + 48 * j, True)
            for i in range(2 * n - 6):
                for j in range(2):
                    self.cross(t, n1 + n2 * j + i, n1 + n2 - 1 + n2 * j - i, j & 1)
        if n >= 3:
            for i in range(n3):
                self.turn(t, n0 - n3 - 1 - i, n1 + n3 + i, 16, True)
        for i in range(n1):
            self.cross(t, i, n0 - 1 - i, 0)

    def adst(self, t, n):
        n0 = 1 << n
        old = list(t)
        for i in range(n0 // 2):
            t[2 * i], t[2 * i + 1] = old[n0 - 1 - 2 * i], old[2 * i]
        s = [None] * n0
        if n == 3:
            for i in range(4):
                self.high(t, s, 2 * i, 1 + 2 * i, 30 - 8 * i)
            for i in range(4):
                self.cross_high(t, s, i, 4 + i)
            for i in range(2):
                self.high(t, s, 4 + 3 * i, 5 + i, 24 - 16 * i)
            for i in range(2):
                self.cross_high(t, s, 4 + i, 6 + i)
            for i in range(2):
                self.cross(t, i, 2 + i, 0)
            for i in range(2):
                self.turn(t, 2 + 4 * i, 3 + 4 * i, 16, True)
        else:
            for i in range(8):
                self.high(t, s, 2 * i, 1 + 2 * i, 31 - 4 * i)
            for i in range(8):
                self.cross_high(t, s, i, 8 + i)
            for i in range(4):
                self.high(t, s, 8 + 2 * i, 9 + 2 * i, 28 - 16 * i)
            for i in range(4):
                self.cross_high(t, s, 8 + i, 12 + i)
            for i in range(4):
                self.cross(t, i, 4 + i, 0)
            for i in range(2):
                for j in range(2):
                    self.high(t, s, 4 + 8 * i + 3 * j, 5 + 8 * i + j, 24 - 16 * j)
            for i in range(2):
                for j in range(2):
                    self.cross_high(t, s, 4 + 8 * j + i, 6 + 8 * j + i)
            for i in range(2):
                for j in range(2):
                    self.cross(t, 8 * j + i, 2 + 8 * j + i, 0)
            for i in range(2):
                for j in range(2):
                    self.turn(t, 2 + 4 * j + 8 * i, 3 + 4 * j + 8 * i, 48 + 64 * (i ^ j), False)
        old = list(t)
        for i in range(n0):
            b = [(i >> k) & 1 for k in range(n)][::-1]
            if n == 4:
                x, y, c, d = b
                t[i] = old[8 * (d ^ c) + 4 * (c ^ y) + 2 * (y ^ x) + x]
            else:
                x, y, c = b
                t[i] = old[4 * (c ^ y) + 2 * (y ^ x) + x]
        for i in ([1, 3, 5, 7] if n == 3 else [1, 3, 13, 15]):
            q = self.name()
            self.out.append("let %s = minus(%s)" % (q, t[i]))
            t[i] = q


def write(kind, n, given):
    l = Lines()
    size = 1 << n
    t = ["v[%d]" % i if i < given else None for i in range(size)]
    if kind == "dct":
        t = [t[brev(n, i)] for i in range(size)]
        l.dct(t, n)
    else:
        l.adst(t, n)
    name = "%s_%d%s" % (kind, size, "" if given == size else "_of_%d" % given)
    what = {"dct": "cosine", "adst": "sine"}[kind]
    print("\n/// The inverse %s transform of %d numbers%s." % (what, size, "" if given == size else ", of which only the first %d are not zero" % given))
    print("@inline(always)\n@overflow(wrap)\npriv fn %s(v: [simd<i16, 16>; 32]) -> [simd<i16, 16>; 32] {" % name)
    for x in l.out:
        print("    " + x)
    print("    let out = v")
    for i in range(size):
        print("    out[%d] = %s" % (i, t[i]))
    print("    out\n}")


print("/// The one-dimensional inverse transforms of clause 8.7.1 for sixteen rows or columns at once. Made by tools/waves.py, which carries")
print("/// out the procedures of the specification with names in place of numbers and leaves out what is zero.")
print("namespace vp9")
for a in (("dct", 2, 4), ("dct", 3, 8), ("dct", 3, 4), ("dct", 4, 16), ("dct", 4, 8), ("dct", 4, 4), ("dct", 5, 32), ("dct", 5, 16), ("dct", 5, 8), ("adst", 3, 8), ("adst", 4, 16)):
    write(*a)
