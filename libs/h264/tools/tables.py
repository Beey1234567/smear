#!/usr/bin/env python3
"""Writes libs/h264/tables.blood from the text of Rec. ITU-T H.264 (08/2024).

    python3 tables.py h264.txt > ../tables.blood

The text is what PyMuPDF gives for the ITU's PDF, one line per table cell. Every table is checked:
code tables must be free of prefixes, the others must have every index exactly once.
"""
import re
import sys

lines = [l.strip().replace("\u2212", "-") for l in open(sys.argv[1], encoding="utf-8")]


def after(caption, which=0, start=9000):
    """Line number behind the caption of a table."""
    hits = [i for i in range(start, len(lines)) if lines[i].startswith(caption)]
    return hits[which] + 1


def cells(a, b):
    """The lines from a to b without page headers."""
    out = []
    i = a
    while i < b:
        l = lines[i]
        if l.startswith("=====PAGE"):
            i += 1
            while i < b and (lines[i] == "" or lines[i].isdigit() or "Rec. ITU-T" in lines[i]):
                i += 1
            continue
        if l:
            out.append(l)
        i += 1
    return out


def ints(cs):
    out = []
    for c in cs:
        for t in c.split():
            if re.fullmatch(r"-?\d+", t):
                out.append(int(t))
            else:
                out.append(t)
    return out


# --- CABAC: m and n for four kinds of slices: I, then cabac_init_idc 0 to 2 ---
CTX = 460
init = [[None] * CTX for _ in range(4)]

t = ints(cells(after("Table 9-12 –"), after("Table 9-13 –", 0, after("Table 9-12 –"))))
m = t.index("m")
for i in range(11):
    for k in range(4):
        init[k][i] = (t[m + 1 + i], t[m + 13 + i])
assert t[m + 12] == "n"


def joined(t, n):
    """The cells of table 9-14 are so narrow that -46 is written as -4 and 6 in two lines. In a row that is too
    long, such pairs are joined from the left until it has n numbers; the result was compared by eye."""
    out = []
    i = 0
    while i < len(t):
        if t[i] in ("m", "n"):
            j = i + 1
            while j < len(t) and isinstance(t[j], int) and (t[i] == "m" or j <= i + n):
                j += 1
            row = t[i + 1:j]
            k = 0
            while len(row) > n and k + 1 < len(row):
                if -9 <= row[k] < 0 <= row[k + 1] <= 9:
                    row[k:k + 2] = [row[k] * 10 - row[k + 1]]
                k += 1
            out += [t[i]] + row
            i = j
        else:
            out.append(t[i])
            i += 1
    return out


def by_rows(name, nxt, idx, kinds):
    a = after("Table %s –" % name)
    t = ints(cells(a, after("Table %s –" % nxt, 0, a)))
    if name == "9-14":
        t = joined(t, len(idx))
    ms = [i for i, x in enumerate(t) if x == "m" and t[i + 1] != "n"]
    ms = [i for i in ms if len(t) > i + len(idx) + 1 and t[i + len(idx) + 1] == "n"]
    assert len(ms) == len(kinds), (name, len(ms))
    for k, i in zip(kinds, ms):
        for j, c in enumerate(idx):
            v = (t[i + 1 + j], t[i + 2 + len(idx) + j])
            if v[0] != "na":
                for kk in k:
                    init[kk][c] = v


by_rows("9-13", "9-14", list(range(11, 24)), [[1], [2], [3]])
by_rows("9-14", "9-15", list(range(24, 40)), [[1], [2], [3]])
by_rows("9-15", "9-16", list(range(40, 54)), [[1], [2], [3]])
by_rows("9-16", "9-17", list(range(54, 60)) + [399, 400, 401], [[0], [1], [2], [3]])
by_rows("9-17", "9-18", list(range(60, 70)), [[0, 1, 2, 3]])


def by_index(name, nxt, lo, hi):
    a = after("Table %s –" % name)
    b = after("Table %s –" % nxt, 0, a)
    t = ints(cells(a, b))
    i = 0
    seen = set()
    while i < len(t):
        x = t[i]
        if isinstance(x, int) and lo <= x <= hi and x not in seen and all(isinstance(y, int) for y in t[i + 1:i + 9]) and len(t) >= i + 9:
            seen.add(x)
            for k in range(4):
                assert init[k][x] is None
                init[k][x] = (t[i + 1 + 2 * k], t[i + 2 + 2 * k])
            i += 9
        else:
            i += 1
    assert seen == set(range(lo, hi + 1)), (name, sorted(set(range(lo, hi + 1)) - seen))


by_index("9-18", "9-19", 70, 104)
by_index("9-19", "9-20", 105, 165)
by_index("9-20", "9-21", 166, 226)
by_index("9-21", "9-22", 227, 275)
by_index("9-22", "9-23", 277, 337)
by_index("9-23", "9-24", 338, 398)
by_index("9-24", "9-25", 402, 459)
for k in range(4):
    for i in range(CTX):
        if init[k][i] is None:
            # 276 is the end of a slice, which has no state; the rest is not used in I slices.
            assert i == 276 or (k == 0 and 11 <= i < 60), (k, i)
            init[k][i] = (0, 0)
        assert -128 <= init[k][i][0] <= 127 and -128 <= init[k][i][1] <= 127

# --- CABAC engine ---
a = after("Table 9-44 –")
t = ints(cells(a, after("Table 9-45 –", 0, a)))
rlps = {}
i = 0
while i + 4 < len(t):
    if all(isinstance(x, int) for x in t[i:i + 5]) and t[i] <= 63 and t[i] not in rlps and t[i + 4] >= t[i + 1] and (t[i + 1] >= 6 or t[i] == 63) and t[i + 1] > 3 - (t[i] == 63) * 3:
        rlps[t[i]] = t[i + 1:i + 5]
        i += 5
    else:
        i += 1
assert sorted(rlps) == list(range(64)), sorted(rlps)
a = after("Table 9-45 –")
t = ints(cells(a, a + 240))
lps, mps = [], []
for i, x in enumerate(t):
    if x == "transIdxLPS":
        lps += t[i + 1:i + 17]
    if x == "transIdxMPS":
        mps += t[i + 1:i + 17]
lps, mps = lps[:64], mps[:64]
assert mps == [min(i + 1, 62) for i in range(63)] + [63] and lps[63] == 63 and len(lps) == 64
assert all(b >= a for a, b in zip(lps, lps[1:]))
# A state is pStateIdx * 2 + valMPS. NEXT has the states after the likely value, then after the other one.
nxt = [mps[s >> 1] * 2 + (s & 1) for s in range(128)]
nxt += [lps[s >> 1] * 2 + ((s & 1) ^ (1 if s >> 1 == 0 else 0)) for s in range(128)]
rng = [rlps[s >> 1][q] for s in range(128) for q in range(4)]

# --- CAVLC ---
def bits(c):
    return c.replace(" ", "")


def kraft(codes):
    for x in codes:
        for y in codes:
            assert x is y or not y.startswith(x), (x, y)
    return sum(2.0 ** -len(c) for c in codes)


tok = {}
a = after("Table 9-5 –")
t = cells(a, after("Table 9-6 –", 0, a))
i = 0
while i + 7 < len(t):
    row = t[i:i + 8]
    if re.fullmatch("[0-3]", row[0]) and row[1].isdigit() and int(row[1]) <= 16 and all(re.fullmatch("[01 ]+|-", x) for x in row[2:]) and (int(row[0]), int(row[1])) not in tok:
        tok[int(row[0]), int(row[1])] = [bits(x) for x in row[2:]]
        i += 8
    else:
        i += 1
want = {(o, n) for n in range(17) for o in range(4) if o <= n}
assert set(tok) == want, (sorted(want - set(tok)), sorted(set(tok) - want))


def token_table(col):
    """Index: zeros in front of the first one, times 8, plus the three bits behind that one."""
    codes = {v[col]: k for k, v in tok.items() if v[col] != "-"}
    kraft(list(codes))
    out = [0] * 128
    for c, (ones, total) in codes.items():
        z = c.index("1")
        rest = c[z + 1:]
        assert len(rest) <= 3
        for f in range(1 << (3 - len(rest))):
            j = z * 8 + ((int(rest, 2) if rest else 0) << (3 - len(rest))) + f
            assert out[j] == 0
            out[j] = len(c) | total << 5 | ones << 10
    return out


tokens = token_table(0) + token_table(1) + token_table(2)
fixed = [0] * 64
for k, v in tok.items():
    assert len(v[3]) == 6
    fixed[int(v[3], 2)] = 6 | k[1] << 5 | k[0] << 10


def grid(name, nxt, cols, a=None, b=None):
    a = a or after("Table %s –" % name)
    b = b or after("Table %s –" % nxt, 0, a)
    t = cells(a, b)
    out = [dict() for _ in range(cols)]
    row = 0
    i = 0
    while i + cols < len(t):
        if t[i] == str(row) and all(re.fullmatch("[01 ]+|-", x) for x in t[i + 1:i + 1 + cols]):
            for c in range(cols):
                if t[i + 1 + c] != "-":
                    out[c][row] = bits(t[i + 1 + c])
            row += 1
            i += 1 + cols
        else:
            i += 1
    return out


def fill(codes, width, entry):
    out = [0] * (1 << width)
    for v, c in codes.items():
        assert len(c) <= width
        base = int(c, 2) << (width - len(c))
        for f in range(1 << (width - len(c))):
            assert out[base + f] == 0
            out[base + f] = entry(v, len(c))
    return out


dc = {k: v[4] for k, v in tok.items() if v[4] != "-"}
assert len(dc) == 14 and kraft(list(dc.values())) <= 1
dc_tokens = fill(dc, 8, lambda v, l: l | v[1] << 5 | v[0] << 10)
zeros = grid("9-7", "9-8", 7) + grid("9-8", "9-9", 8)
total_zeros = []
for n, g in enumerate(zeros, 1):
    assert sorted(g) == list(range(17 - n)), (n, g)
    kraft(list(g.values()))
    total_zeros += fill(g, 9, lambda v, l: v << 4 | l)
a = after("Table 9-9 –")
b = next(i for i in range(a, a + 100) if lines[i].startswith("(b)"))
dc_zeros = []
for n, g in enumerate(grid("", "", 3, a, b), 1):
    assert sorted(g) == list(range(5 - n)), (n, g)
    assert kraft(list(g.values())) == 1
    dc_zeros += fill(g, 3, lambda v, l: v << 4 | l)
# The same for 4:2:2, whose chroma DC block has eight coefficients.
dc_tall_tokens = token_table(5)
assert len([1 for v in tok.values() if v[5] != "-"]) == 30
dc_tall_zeros = []
for n, g in enumerate(grid("", "", 7, b, after("Table 9-10 –", 0, b)), 1):
    assert sorted(g) == list(range(9 - n)), (n, g)
    assert kraft(list(g.values())) == 1
    dc_tall_zeros += fill(g, 5, lambda v, l: v << 4 | l)
# The text of the PDF loses one "-" of the row for 8.
a = after("Table 9-10 –")
b = after("Table 9-11 –", 0, a)
i = lines.index("8", a, b)
assert lines[i + 1] == "" and lines[i + 2] == "-"
lines[i + 1] = "-"
runs = grid("", "", 7, a, b)
run_before = []
for n, g in enumerate(runs, 1):
    assert sorted(g) == list(range(n + 1 if n < 7 else 15)), (n, g)
    if n < 7:
        assert kraft(list(g.values())) == 1
    else:
        assert all(g[v] == "0" * (v - 4) + "1" for v in range(7, 15))
    run_before += fill({v: c for v, c in g.items() if len(c) <= 3}, 3, lambda v, l: v << 4 | l)

# --- Other tables ---
a = after("Table 9-4 –")
t = ints(cells(a, a + 200))
cbp = [None] * 48
i = t.index("Inter") + 1
for k in range(48):
    # The table goes on over a page, with its head once more.
    while t[i] != k or not isinstance(t[i + 1], int) or not isinstance(t[i + 2], int):
        i += 1
    cbp[k] = t[i + 1:i + 3]
    i += 3
cbp_intra, cbp_inter = [c[0] for c in cbp], [c[1] for c in cbp]
assert sorted(cbp_intra) == sorted(cbp_inter) == list(range(48))

a = after("Table 9-43 –")
t = ints(cells(a, after("Table 9-44 –", 0, a)))
sig, last, sig_field = {}, {}, {}
i = 0
while i + 3 < len(t):
    if all(isinstance(x, int) for x in t[i:i + 4]) and 0 <= t[i] <= 62 and t[i] not in sig and t[i + 1] <= 14 and t[i + 3] <= 8:
        sig[t[i]], sig_field[t[i]], last[t[i]] = t[i + 1], t[i + 2], t[i + 3]
        i += 4
    else:
        i += 1
assert sorted(sig) == list(range(63)), sorted(sig)

def lists(name, nxt, n, per):
    a = after("Table %s –" % name)
    t = ints(cells(a, after(nxt, 0, a)))
    intra, inter = [], []
    for i, x in enumerate(t):
        if isinstance(x, str) and x.startswith("Default_%s_Int" % n) and isinstance(t[min(i + 1, len(t) - 1)], str) and t[i + 1] == "idx" and all(isinstance(y, int) for y in t[i + 3:i + 3 + per]):
            (intra if "Intra" in x else inter).extend(t[i + 3:i + 3 + per])
    return intra, inter


sc4 = [x[:16] for x in lists("7-3", "Table 7-4 –", "4x4", 16)]
sc8 = [x[:64] for x in lists("7-4", "7.4.2.1.1.1", "8x8", 16)]
assert [len(x) for x in sc4 + sc8] == [16, 16, 64, 64], [len(x) for x in sc4 + sc8]

a = after("Table 8-16 –")
b = after("Table 8-17 –", 0, a)
t = cells(a, b)


def after_marks(t, per):
    """Rows of the threshold tables: 26 numbers behind each line that is no number."""
    out = []
    run = []
    for c in t + ["end"]:
        w = c.split()
        if all(x.isdigit() for x in w):
            run += [int(x) for x in w]
        else:
            if len(run) == per:
                out.append(run)
            run = []
    return out


rows = [r for r in after_marks(t, 26) if r != list(range(26)) and r != list(range(26, 52))]
assert len(rows) == 4, len(rows)
alpha, beta = rows[0] + rows[2], rows[1] + rows[3]
a = after("Table 8-17 –")
rows = [r for r in after_marks(cells(a, after("Table 8-17 (concluded)", 0, a) + 80), 26) if r != list(range(26)) and r != list(range(26, 52))]
assert len(rows) == 6, len(rows)
tc0 = []
for i in range(52):
    tc0 += [0] + [(rows[b] + rows[b + 3])[i] for b in range(3)]
for x in (alpha, beta):
    assert len(x) == 52 and x == sorted(x)
# The text of table 8-15 has every digit in a line of its own, so it is typed in and compared as digits.
qpc = list(range(30)) + [29, 30, 31, 32, 32, 33, 34, 34, 35, 35, 36, 36, 37, 37, 37, 38, 38, 38, 39, 39, 39, 39]
a = after("Table 8-15 –")
digits = "".join(c for c in cells(a, a + 110) if c.isdigit())
assert "".join(str(x) for x in range(30, 52)) in digits and "".join(str(x) for x in qpc[30:]) in digits
assert len(qpc) == 52


def zigzag(n):
    out = []
    for s in range(2 * n - 1):
        d = [(y, s - y) for y in range(n) if 0 <= s - y < n]
        out += [y * n + x for y, x in (d if s % 2 else reversed(d))]
    return out


def field_scan(caption, end, n):
    """The places y * n + x of the row "field" of table 8-13 or 8-14, whose cells are c with the row and the column behind it."""
    a = after(caption)
    out, on = [], False
    for c in cells(a, after(end, 0, a)):
        if c in ("field", "zig-zag", "idx"):
            on = c == "field"
        elif on and (m := re.fullmatch(r"c ?(\d)(\d)", c)):
            out.append(int(m[1]) * n + int(m[2]))
    assert sorted(out) == list(range(n * n)), out
    return out


def show(doc, name, ty, data):
    print("\n/// %s" % doc)
    print("const %s: [%s; %d] = [" % (name, ty, len(data)))
    line = "   "
    for x in data:
        if len(line) + len(" %d," % x) > 118:
            print(line)
            line = "   "
        line += " %d," % x
    print(line + "\n]")


print("/// Tables of Rec. ITU-T H.264 (08/2024). Made by tools/tables.py from the text of the standard.")
print("namespace h264")
show("Tables 9-12 to 9-24: m and n of each context, for I slices and then for cabac_init_idc 0, 1 and 2.", "CONTEXTS", "i8", [x for k in init for p in k for x in p])
show("Table 9-44: the range of the less likely value, by state * 4 + the two bits of the range.", "LESS_RANGE", "u8", rng)
show("Table 9-45: the next state after the likely value, then after the other one.", "NEXT_STATE", "u8", nxt)
show("Table 9-43: context steps of significant_coeff_flag in an 8x8 block.", "SIG_8X8", "u8", [sig[i] for i in range(63)] + [0])
show("Table 9-43: context steps of last_significant_coeff_flag in an 8x8 block.", "LAST_8X8", "u8", [last[i] for i in range(63)] + [0])
show("Table 9-43: the same steps as in SIG_8X8 for macroblocks of a field.", "SIG_8X8_FIELD", "u8", [sig_field[i] for i in range(63)] + [0])
show("Table 9-5 for nC from 0, 2 and 4: zeros in front * 8 + the next three bits gives length | total << 5 | ones << 10.", "TOKENS", "u16", tokens)
show("Table 9-5 for nC from 8: six bits give the same.", "TOKENS_FIXED", "u16", fixed)
show("Table 9-5 for the chroma DC block: eight bits give the same.", "TOKENS_DC", "u16", dc_tokens)
show("Table 9-5 for the chroma DC block of 4:2:2, in the order of TOKENS.", "TOKENS_DC_TALL", "u16", dc_tall_tokens)
show("Tables 9-7 and 9-8: (coefficients - 1) * 512 + the next nine bits gives length | zeros << 4.", "TOTAL_ZEROS", "u8", total_zeros)
show("Table 9-9: the same for the chroma DC block, with three bits.", "TOTAL_ZEROS_DC", "u8", dc_zeros)
show("Table 9-9: the same for the chroma DC block of 4:2:2, (coefficients - 1) * 32 + the next five bits.", "TOTAL_ZEROS_DC_TALL", "u8", dc_tall_zeros)
show("Table 9-10: (min(zeros left, 7) - 1) * 8 + the next three bits; 0 stands for a longer code.", "RUN_BEFORE", "u8", run_before)
show("Table 9-4 for Intra_4x4 and Intra_8x8.", "PATTERN_INTRA", "u8", cbp_intra)
show("Table 9-4 for Inter.", "PATTERN_INTER", "u8", cbp_inter)
# Table 9-4 (b) is typed in and looked for in the text.
grey = list(zip([15, 0, 7, 11, 13, 14, 3, 5, 10, 12, 1, 2, 4, 8, 6, 9], [0, 1, 2, 4, 8, 3, 5, 10, 12, 15, 7, 11, 13, 14, 6, 9]))
a = after("(b) ChromaArrayType is equal to 0 or 3")
words = " ".join(" ".join(c.split()) for c in cells(a, a + 110))
assert all("%d %d %d" % (i, *p) in words for i, p in enumerate(grey))
show("Table 9-4 (b) for video without colour, Intra_4x4 and Intra_8x8.", "PATTERN_GREY_INTRA", "u8", [p[0] for p in grey])
show("Table 9-4 (b) for video without colour, Inter.", "PATTERN_GREY_INTER", "u8", [p[1] for p in grey])
show("Table 7-3, intra.", "SCALE_4X4_INTRA", "u8", sc4[0])
show("Table 7-3, inter.", "SCALE_4X4_INTER", "u8", sc4[1])
show("Table 7-4, intra.", "SCALE_8X8_INTRA", "u8", sc8[0])
show("Table 7-4, inter.", "SCALE_8X8_INTER", "u8", sc8[1])
show("Table 8-13, frame scan: the place y * 4 + x of each index.", "ZIGZAG_4X4", "u8", zigzag(4))
show("Table 8-14, frame scan: the place y * 8 + x of each index.", "ZIGZAG_8X8", "u8", zigzag(8))
show("Table 8-13, field scan.", "FIELD_4X4", "u8", field_scan("Table 8-13 –", "8.5.7", 4))
show("Table 8-14, field scan.", "FIELD_8X8", "u8", field_scan("Table 8-14 –", "8.5.8", 8))
show("Table 8-15.", "CHROMA_QP", "u8", qpc)
show("Table 8-16, the threshold for the step across the edge.", "ALPHA", "u8", alpha)
show("Table 8-16, the threshold for the steps beside it.", "BETA", "u8", beta)
show("Table 8-17, by indexA * 4 + bS.", "CLIP_0", "u8", tc0)
