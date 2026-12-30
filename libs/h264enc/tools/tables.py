#!/usr/bin/env python3
"""Makes libs/h264enc/tables.blood from the tables of the decoder in this repository.

    python3 -I tables.py libs/h264/tables.blood > libs/h264enc/tables.blood

The decoder's tables were made from the text of Rec. ITU-T H.264 (08/2024). Those for CAVLC say what a row of bits means; an encoder
needs the bits for each meaning. Tables that are the same for both are used from there. Every code is checked: each has one place, and all codes of a table together leave only the gaps
that the standard leaves.
"""
import re
import sys

text = open(sys.argv[1]).read()


def table(name):
    m = re.search(r"const %s: \[\w+; (\d+)\] = \[(.*?)\]" % name, text, re.S)
    v = [int(x, 0) for x in m.group(2).replace("\n", " ").split(",") if x.strip()]
    assert len(v) == int(m.group(1)), name
    return v


def put(doc, name, kind, v):
    print("/// " + doc)
    print("const %s: [%s; %d] = [" % (name, kind, len(v)))
    line = "   "
    for x in v:
        s = " %d," % x
        if len(line) + len(s) > 128:
            print(line)
            line = "   "
        line += s
    print(line)
    print("]\n")


def prefixes(v, bits, start=0):
    """Codes of a table that is looked up with `bits` bits: {meaning: (length, code)}."""
    out = {}
    for i in range(1 << bits):
        x = v[start + i]
        length = x & 15 if bits != 6 else x & 31
        if length == 0:
            continue
        code = (length, i >> (bits - length))
        what = x >> (4 if bits == 9 or bits == 3 else 5)
        assert out.setdefault(what, code) == code, (bits, what, code, out[what])
    return out


def kraft(codes):
    return sum(2.0 ** -c[0] for c in codes.values())


# coeff_token: by class * 68 + total * 4 + ones, length | code << 8. Classes: nC 0-1, 2-3, 4-7, 8 and more, chroma DC.
tokens = [0] * (5 * 68)
raw = table("TOKENS")
for c in range(3):
    seen = {}
    for z in range(16):
        for low in range(8):
            x = raw[c * 128 + z * 8 + low]
            length, total, ones = x & 31, x >> 5 & 31, x >> 10
            if length == 0:
                continue
            k = length - z - 1
            assert 0 <= k <= 3, (c, z, low, length)
            code = (length, 1 << k | low >> (3 - k))
            assert seen.setdefault((total, ones), code) == code
    assert len(seen) == 62 and kraft(seen) <= 1, (len(seen), kraft(seen))
    for (t, o), (n, b) in seen.items():
        tokens[c * 68 + t * 4 + o] = n | b << 8
for name, bits, c, many in (("TOKENS_FIXED", 6, 3, 62), ("TOKENS_DC", 8, 4, 14)):
    raw = table(name)
    seen = {}
    for i, x in enumerate(raw):
        n = x & 31
        if n == 0:
            continue
        code = (n, i >> (bits - n))
        assert seen.setdefault((x >> 5 & 31, x >> 10), code) == code
    assert len(seen) == many and kraft(seen) <= 1, (name, len(seen), kraft(seen))
    for (t, o), (n, b) in seen.items():
        tokens[c * 68 + t * 4 + o] = n | b << 8

# total_zeros: by (total - 1) * 16 + zeros, length | code << 4.
zeros = [0] * (15 * 16)
raw = table("TOTAL_ZEROS")
for t in range(15):
    seen = prefixes(raw, 9, t * 512)
    assert sorted(seen) == list(range(16 - t)) and kraft(seen) <= 1, (t, seen)
    for z, (n, b) in seen.items():
        zeros[t * 16 + z] = n | b << 4
zeros_dc = [0] * 12
raw = table("TOTAL_ZEROS_DC")
for t in range(3):
    seen = prefixes(raw, 3, t * 8)
    assert sorted(seen) == list(range(4 - t)) and kraft(seen) == 1, (t, seen)
    for z, (n, b) in seen.items():
        zeros_dc[t * 4 + z] = n | b << 4

# run_before: by (min(zeros left, 7) - 1) * 16 + run, length | code << 4. Longer codes for runs from 7 on are zeros and a one.
runs = [0] * (7 * 16)
raw = table("RUN_BEFORE")
for t in range(7):
    seen = prefixes(raw, 3, t * 8)
    if t == 6:
        for r in range(7, 15):
            seen[r] = (r - 3, 1)
    assert sorted(seen) == list(range(15 if t == 6 else t + 2)) and kraft(seen) <= 1, (t, seen)
    for r, (n, b) in seen.items():
        runs[t * 16 + r] = n | b << 4


def inverse(name):
    v = table(name)
    assert sorted(v) == list(range(48))
    return [v.index(i) for i in range(48)]


# All codes behind the levels of a block, by the places of its levels, when none is behind the tenth: total_zeros, then every run_before.
# Bits | length << 32.
ends = [0]
for mask in range(1, 1024):
    places = [i for i in range(9, -1, -1) if mask >> i & 1]
    left = places[0] + 1 - len(places)
    codes = [zeros[(len(places) - 1) * 16 + left]]
    for a, b in zip(places, places[1:]):
        if left == 0:
            break
        codes.append(runs[(min(left, 7) - 1) * 16 + a - b - 1])
        left -= a - b - 1
    code = length = 0
    for c in codes:
        code, length = code << (c & 15) | c >> 4, length + (c & 15)
    assert length <= 32
    ends.append(code | length << 32)

# The code of a level from -32 to 31 (9.2.2.1), by state * 64 + level + 32: length | next state << 6 | code << 16. States 0 to 2 are for
# the first level behind the trailing ones: suffixLength 0 and 1 when there are fewer than three ones, so that this level is not 1 or
# -1, and 0 behind three ones. States 3 to 8 are for the others, with suffixLength 1 to 6.
sizes = []
for state in range(9):
    suffix = [0, 1, 0, 1, 2, 3, 4, 5, 6][state]
    for level in range(-32, 32):
        code = 2 * abs(level) - (1 if level < 0 else 2) - (2 if state < 2 else 0)
        if code < 0:
            sizes.append(0)
            continue
        after = max(suffix, 1)
        if abs(level) > 3 << (after - 1) and after < 6:
            after += 1
        if suffix == 0 and code >= 14:
            length, bits = (19, 16 | code - 14) if code < 30 else (28, 4096 | code - 30)
        elif code < 15 << suffix:
            length, bits = (code >> suffix) + 1 + suffix, 1 << suffix | code & (1 << suffix) - 1
        else:
            length, bits = 28, 4096 | code - (15 << suffix)
        sizes.append(length | (after + 2) << 6 | bits << 16)

# The nine ways to predict a 4x4 block (8.3.1.2) as bytes to pick. The samples around the block lie in one row: L L K J I M A B C D E F G H H,
# from place 0 on. The first vector has them as they are, the second the means of each and the next one, the third each with twice the
# weight of its two neighbours. For mode * 48 + vector * 16 + y * 4 + x: the byte of that vector, or 128. Mode 2 is left empty.
I, M, A = 4, 5, 6
pick_small = [128] * (9 * 48)
for mode in range(9):
    for y in range(4):
        for x in range(4):
            if mode == 0:
                v, at = 0, A + x
            elif mode == 1:
                v, at = 0, I - y
            elif mode == 3:
                v, at = 2, A + x + y + 1
            elif mode == 4:
                v, at = 2, M + x - y
            elif mode == 5:
                z, k = 2 * x - y, x - (y >> 1)
                v, at = (2, {-1: M, -2: I, -3: I - 1}[z]) if z < 0 else (2, M + k) if z % 2 else (1, M + k)
            elif mode == 6:
                z, k = 2 * y - x, y - (x >> 1)
                v, at = (2, {-1: M, -2: A, -3: A + 1}[z]) if z < 0 else (2, M - k) if z % 2 else (1, I - k)
            elif mode == 7:
                v, at = (2, A + x + (y >> 1) + 1) if y % 2 else (1, A + x + (y >> 1))
            elif mode == 8:
                z, k = x + 2 * y, y + (x >> 1)
                v, at = (1, 0) if z > 5 else (2, 1) if z == 5 else (2, I - k - 1) if z % 2 else (1, I - k - 1)
            else:
                continue
            pick_small[mode * 48 + v * 16 + y * 4 + x] = at

print("/// Tables of Rec. ITU-T H.264 (08/2024). Made by tools/tables.py from libs/h264/tables.blood of the decoder in this repository.")
print("namespace h264enc\n")
put("Table 9-5: nC class * 68 + coefficients * 4 + ones gives length | code << 8. Classes: nC from 0, 2, 4, 8, and chroma DC.", "TOKENS", "u32", tokens)
put("Tables 9-7 and 9-8: (coefficients - 1) * 16 + zeros gives length | code << 4.", "TOTAL_ZEROS", "u16", zeros)
put("Table 9-9: (coefficients - 1) * 4 + zeros gives the same for the chroma DC block.", "TOTAL_ZEROS_DC", "u16", zeros_dc)
put("Table 9-10: (min(zeros left, 7) - 1) * 16 + run gives length | code << 4.", "RUN_BEFORE", "u16", runs)
put("All codes behind the levels of a block with levels in the first ten places only, by a bit for each place: code | length << 32.", "ENDS", "u64", ends)
put("The code for a level from -32 to 31 by state * 64 + level + 32: length | next state << 6 | code << 16; for the states see tools/tables.py.", "SIZES", "u32", sizes)
put("Table 9-4: the code number for each coded_block_pattern, Intra_4x4 and Intra_8x8.", "PATTERN_INTRA", "u8", inverse("PATTERN_INTRA"))
put("Table 9-4: the same for Inter.", "PATTERN_INTER", "u8", inverse("PATTERN_INTER"))

# Scaling factors of 8.5.9 (4x4: positions with both even, both odd, others) and 8.5.10 (8x8), for QP % 6.
V4 = [(10, 16, 13), (11, 18, 14), (13, 20, 16), (14, 23, 18), (16, 25, 20), (18, 29, 23)]
V8 = [(20, 18, 32, 19, 25, 24), (22, 19, 35, 21, 28, 26), (26, 23, 42, 24, 33, 31), (28, 25, 45, 26, 35, 33), (32, 28, 51, 30, 40, 38), (36, 32, 58, 34, 46, 43)]


def class4(i, j):
    return 0 if i % 2 == 0 and j % 2 == 0 else 1 if i % 2 and j % 2 else 2


def class8(i, j):
    if i % 4 == 0 and j % 4 == 0:
        return 0
    if i % 2 and j % 2:
        return 1
    if i % 4 == 2 and j % 4 == 2:
        return 2
    if (i % 4 == 0 and j % 2) or (i % 2 and j % 4 == 0):
        return 3
    if (i % 4 == 0 and j % 4 == 2) or (i % 4 == 2 and j % 4 == 0):
        return 4
    return 5


# The forward transform is the inverse one of the standard turned around, in whole numbers. A level c gives d = c * v (4x4) or
# c * v / 4 (8x8) and samples d * a(i) * a(j) / 64, where a are the rows of the inverse transform. Going forward again gives
# W = d / 64 * G(i) * G(j), with G the product of a forward row and the same inverse row. So c = W * m / 65536 with the m below.
G4 = [4, 5, 4, 5]
ROWS8 = [[8] * 8, [12, 10, 6, 3, -3, -6, -10, -12], [8, 4, -4, -8, -8, -4, 4, 8], [10, -3, -12, -6, 6, 12, 3, -10],
         [8, -8, -8, 8, 8, -8, -8, 8], [6, -12, 3, 10, -10, -3, 12, -6], [4, -8, 8, -4, -4, 8, -8, 4], [3, -6, 10, -12, 12, -10, 6, -3]]
G8 = [sum(x * x for x in r) / 64 for r in ROWS8]
scale4, scale8, quant4, quant8 = [], [], [], []
for m in range(6):
    for i in range(16):
        v = V4[m][class4(i // 4, i % 4)]
        scale4.append(v)
        quant4.append(round(65536 * 64 / (v * G4[i // 4] * G4[i % 4])))
    for i in range(64):
        v = V8[m][class8(i // 8, i % 8)]
        scale8.append(v)
        quant8.append(round(65536 * 256 / (v * G8[i // 8] * G8[i % 8])))
assert quant4[0] == 26214 and quant8[0] == 13107 and max(quant4 + quant8) < 65536
put("Scaling factors for 4x4 blocks (8.5.9), by QP % 6 * 16 + place.", "SCALE_4X4", "i16", scale4)
put("Scaling factors for 8x8 blocks (8.5.10), by QP % 6 * 64 + place.", "SCALE_8X8", "i16", scale8)
put("What a coefficient of the forward transform is multiplied with to give a level * 65536 at QP 0 to 5; computed from the scaling factors, see tools/tables.py.", "QUANT_4X4", "u16", quant4)
put("The same for 8x8 blocks.", "QUANT_8X8", "u16", quant8)

# Where a level goes: the storage has the horizontal frequency first (x * 8 + y), as the transforms leave it, in four vectors
# of sixteen bytes. ORDER_8X8 has for each of the four interleaved lists of CAVLC and each vector the bytes to pick.
zig8, zig4 = table("ZIGZAG_8X8"), table("ZIGZAG_4X4")
pick8 = [128] * 256
for i, p in enumerate(zig8):
    at = p % 8 * 8 + p // 8
    pick8[(i % 4) * 64 + at // 16 * 16 + i // 4] = at % 16
put("For list * 64 + vector * 16 + index: the byte of that vector of levels that goes there, or 128. The lists are the four of 7.3.5.3.2.", "PICK_8X8", "u8", pick8)
# Two blocks lie side by side in a pair of vectors: rows x = 0, 1 in the first and 2, 3 in the second, four bytes of each block.
pick4 = [128] * 64
for block in range(2):
    for i, p in enumerate(zig4):
        x, y = p % 4, p // 4
        at = (x % 2) * 8 + block * 4 + y
        pick4[block * 32 + x // 2 * 16 + i] = at
put("For block * 32 + vector * 16 + index: the same for two 4x4 blocks side by side.", "PICK_4X4", "u8", pick4)
put("For mode * 48 + vector * 16 + y * 4 + x: how a 4x4 block is predicted from the samples around it, see tools/tables.py.", "PICK_SMALL", "u8", pick_small)
