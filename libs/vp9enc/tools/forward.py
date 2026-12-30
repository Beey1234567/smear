#!/usr/bin/env python3
"""Writes libs/vp9enc/waves.blood: the one-dimensional forward transforms as straight lines of vector operations.

    python3 -I forward.py > ../waves.blood

The inverse transforms of the format are chains of turns and of sums and differences (libs/vp9/plain.blood). A turn undone is a turn back, and a sum and difference
undone is the same again but for a factor. So a forward transform is the inverse one from its end to its beginning. The steps of the inverse are
noted here as libs/vp9/tools/waves.py carries them out, and written down backwards.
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


def dct(ops, n):
    n0, n1, n2, n3 = 1 << n, 1 << (n - 1), 1 << (n - 2), (1 << n) >> 3
    turn = lambda a, b, angle, flip: ops.append(("turn", a, b, angle, flip))
    cross = lambda a, b, flip: ops.append(("cross", b, a) if flip else ("cross", a, b))
    if n == 2:
        turn(0, 1, 16, True)
    else:
        dct(ops, n - 1)
    for i in range(n2):
        turn(n1 + i, n0 - 1 - i, 32 - brev(5, n1 + i), False)
    if n >= 3:
        for i in range(n3):
            for j in range(2):
                cross(n1 + 4 * i + 2 * j, n1 + 1 + 4 * i + 2 * j, j)
    if n == 5:
        for i in range(2):
            for j in range(2):
                turn(n0 - n + 3 - n2 * j - 4 * i, n1 + n - 4 + n2 * j + 4 * i, 28 - 16 * i + 56 * j, True)
        for i in range(2):
            for j in range(4):
                cross(n1 + n3 * j + i, n1 + n2 - 5 + n3 * j - i, j & 1)
    if n >= 4:
        for i in range(2 if n == 5 else 1):
            for j in range(2):
                turn(n0 - n + 2 - i - n2 * j, n1 + n - 3 + i + n2 * j, 24 + 48 * j, True)
        for i in range(2 * n - 6):
            for j in range(2):
                cross(n1 + n2 * j + i, n1 + n2 - 1 + n2 * j - i, j & 1)
    if n >= 3:
        for i in range(n3):
            turn(n0 - n3 - 1 - i, n1 + n3 + i, 16, True)
    for i in range(n1):
        cross(i, n0 - 1 - i, 0)


def adst(ops, n):
    high = lambda a, b, angle: ops.append(("turn", a, b, angle, True))
    cross = lambda a, b: ops.append(("cross", a, b))
    turn = lambda a, b, angle, flip: ops.append(("turn", a, b, angle, flip))
    if n == 3:
        for i in range(4):
            high(2 * i, 1 + 2 * i, 30 - 8 * i)
        for i in range(4):
            cross(i, 4 + i)
        for i in range(2):
            high(4 + 3 * i, 5 + i, 24 - 16 * i)
        for i in range(2):
            cross(4 + i, 6 + i)
        for i in range(2):
            cross(i, 2 + i)
        for i in range(2):
            turn(2 + 4 * i, 3 + 4 * i, 16, True)
        return
    for i in range(8):
        high(2 * i, 1 + 2 * i, 31 - 4 * i)
    for i in range(8):
        cross(i, 8 + i)
    for i in range(4):
        high(8 + 2 * i, 9 + 2 * i, 28 - 16 * i)
    for i in range(4):
        cross(8 + i, 12 + i)
    for i in range(4):
        cross(i, 4 + i)
    for i in range(2):
        for j in range(2):
            high(4 + 8 * i + 3 * j, 5 + 8 * i + j, 24 - 16 * j)
    for i in range(2):
        for j in range(2):
            cross(4 + 8 * j + i, 6 + 8 * j + i)
    for i in range(2):
        for j in range(2):
            cross(8 * j + i, 2 + 8 * j + i)
    for i in range(2):
        for j in range(2):
            turn(2 + 4 * j + 8 * i, 3 + 4 * j + 8 * i, 48 + 64 * (i ^ j), False)


def write(kind, n):
    size, ops, out, count = 1 << n, [], [], [0]
    (dct if kind == "dct" else adst)(ops, n)

    def name():
        count[0] += 1
        return "a%d" % count[0]
    t = ["v[%d]" % i for i in range(size)]
    if kind == "adst":
        # The end of the inverse: signs, then a change of places.
        for i in ([1, 3, 5, 7] if n == 3 else [1, 3, 13, 15]):
            q = name()
            out.append("let %s = minus(%s)" % (q, t[i]))
            t[i] = q
        old, t = t, [None] * size
        for i in range(size):
            b = [(i >> k) & 1 for k in range(n)][::-1]
            if n == 4:
                x, y, c, d = b
                t[8 * (d ^ c) + 4 * (c ^ y) + 2 * (y ^ x) + x] = old[i]
            else:
                x, y, c = b
                t[4 * (c ^ y) + 2 * (y ^ x) + x] = old[i]
    for op in reversed(ops):
        p, q = name(), name()
        if op[0] == "cross":
            _, a, b = op
            out.append("let (%s, %s) = (%s + %s, %s - %s)" % (p, q, t[a], t[b], t[a], t[b]))
            t[a], t[b] = p, q
        else:
            _, a, b, angle, flip = op
            x, y = (t[b], t[a]) if flip else (t[a], t[b])
            # The turn gives (y, x) of what went into the inverse one.
            out.append("let (%s, %s) = turned(%s, %s, %d, %d)" % (p, q, y, x, cos64(angle), sin64(angle)))
            t[a], t[b] = q, p
    old, t = t, [None] * size
    if kind == "dct":
        for i in range(size):
            t[brev(n, i)] = old[i]
    else:
        for i in range(size // 2):
            t[size - 1 - 2 * i], t[2 * i] = old[2 * i], old[2 * i + 1]
    what = {"dct": "cosine", "adst": "sine"}[kind]
    print("\n/// The forward %s transform of %d numbers." % (what, size))
    print("@inline(always)\n@overflow(wrap)\npriv fn %s_%d(v: [simd<i16, 16>; 32]) -> [simd<i16, 16>; 32] {" % (kind, size))
    for x in out:
        print("    " + x)
    print("    let out = v")
    for i in range(size):
        print("    out[%d] = %s" % (i, t[i]))
    print("    out\n}")


print("/// The one-dimensional forward transforms for sixteen rows or columns at once: the inverse ones of the format from their end to their")
print("/// beginning. Made by tools/forward.py.")
print("namespace vp9enc")
for a in (("dct", 2), ("dct", 3), ("dct", 4), ("dct", 5), ("adst", 3), ("adst", 4)):
    write(*a)
