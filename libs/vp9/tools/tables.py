#!/usr/bin/env python3
"""Writes libs/vp9/tables.blood from the text of the VP9 Bitstream & Decoding Process Specification, version 0.7.

    pdftotext -layout vp9-bitstream-specification-v0.7-20170222-draft.pdf spec.txt
    python3 -I tables.py spec.txt > ../tables.blood

Every table is checked for its size, scans for having every place exactly once.
"""
import re
import sys

text = []
for line in open(sys.argv[1], encoding="utf-8"):
    if "Copyright ©" in line or "Decoding Process Specification" in line:
        continue
    text.append(line.replace("\f", ""))
text = "".join(text)
text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
text = re.sub(r"//[^\n]*", "", text)

NAMES = {"DCT_DCT": 0, "ADST_DCT": 1, "DCT_ADST": 2, "ADST_ADST": 3, "BLOCK_INVALID": 14}
for i, n in enumerate("4X4 4X8 8X4 8X8 8X16 16X8 16X16 16X32 32X16 32X32 32X64 64X32 64X64".split()):
    NAMES["BLOCK_" + n] = i
for i, n in enumerate("4X4 8X8 16X16 32X32".split()):
    NAMES["TX_" + n] = i
# Clause 7.4 of the constants: contexts for inter_mode.
for i, n in enumerate("BOTH_ZERO ZERO_PLUS_PREDICTED BOTH_PREDICTED NEW_PLUS_NON_INTRA BOTH_NEW INTRA_PLUS_NON_INTRA BOTH_INTRA".split()):
    NAMES[n] = i
NAMES["INVALID_CASE"] = 9


def table(name, size):
    """The numbers of a table, in the order of the text."""
    m = re.search(r"(?<![A-Za-z_])" + name + r"\s*(\[[^\]]*\]\s*)+=\s*\{", text)
    i = m.end() - 1
    depth, j = 0, i
    while True:
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            break
        j += 1
    out = [int(t) if re.fullmatch(r"-?\d+", t) else NAMES[t] for t in re.findall(r"-?\d+(?![0-9A-Za-z_])|[A-Z][A-Z0-9_a-z]*", text[i:j])]
    assert len(out) == size, (name, len(out), size)
    return out


def emit(doc, name, kind, xs):
    print("/// " + doc)
    print("const %s: [%s; %d] = [" % (name, kind, len(xs)))
    line = "   "
    for x in xs:
        s = " %d," % x
        if len(line) + len(s) > 120:
            print(line)
            line = "   "
        line += s
    print(line)
    print("]\n")


def scan(name, n, kind):
    """Each place of a scan with the two places before it that decide the context (clause 9.3.2), ten bits each."""
    s = table(name, n * n)
    assert sorted(s) == list(range(n * n)), name
    out = []
    for c, pos in enumerate(s):
        i, j = divmod(pos, n)
        a, b = (i - 1) * n + j, i * n + j - 1
        if c == 0:
            a = b = 0
        elif i > 0 and j > 0:
            if kind == 2:
                b = a
            elif kind == 1:
                a = b
        elif i > 0:
            b = a
        else:
            a = b
        done = set(s[:c])
        assert c == 0 or (a in done and b in done), (name, c)
        out.append(pos | a << 10 | b << 20)
    return out


print("/// Tables of the VP9 Bitstream & Decoding Process Specification, version 0.7. Made by tools/tables.py from its text.")
print("namespace vp9\n")
emit("How a coded change of a probability is meant (6.3.5).", "INV_MAP", "u8", table("inv_map_table", 255))
emit("Clause 8.6.1: the factor for the first coefficient, for 8, 10 and 12 bits.", "DC_FACTORS", "u16", table("dc_qlookup", 768))
emit("The same for all other coefficients.", "AC_FACTORS", "u16", table("ac_qlookup", 768))
emit("Clause 8.5.2.4: eight taps for each of 16 positions of the filters regular, smooth, sharp and bilinear.", "TAPS", "i16", table("subpel_filters", 512))
for n in (4, 8, 16):
    emit("Clause 10.1: place, and the two neighbours for the context, ten bits each.", "SCAN_%d" % n, "u32", scan("default_scan_%dx%d" % (n, n), n, 0))
    emit("The same for blocks whose rows alone have a sine transform.", "SCAN_%d_COLS" % n, "u32", scan("col_scan_%dx%d" % (n, n), n, 2))
    emit("The same for blocks whose columns alone have one.", "SCAN_%d_ROWS" % n, "u32", scan("row_scan_%dx%d" % (n, n), n, 1))
emit("The same for blocks of 32x32.", "SCAN_32", "u32", scan("default_scan_32x32", 32, 0))
band = table("coefband_8x8plus", 1024)
assert band[21:] == [5] * 1003
emit("The band of each coefficient of a block of 4x4, and of the first ones of larger blocks; the rest have 5.", "BANDS_4", "u8", table("coefband_4x4", 16))
emit("See [[BANDS_4]].", "BANDS", "u8", band[:32])
p = table("pareto_table", 1024)
full = []
for prob in range(1, 256):
    x = (prob - 1) // 2
    for k in range(8):
        full.append(p[x * 8 + k] if prob & 1 else (p[x * 8 + k] + p[(x + 1) * 8 + k]) >> 1)
emit("The probabilities of nodes 2 to 9 of the token tree for each value from 1 on of the third one (9.3.2, pareto).", "PARETO", "u8", full)
emit("Candidates for motion vectors: row and column for eight places and each block size (6.5.1).", "NEAR_PLACES", "i8", table("mv_ref_blocks", 208))
emit("The context for inter_mode from the counters of two neighbours.", "MODE_CONTEXT", "u8", table("counter_to_context", 19))
emit("The block size that a partition gives.", "SUBSIZE", "u8", table("subsize_lookup", 52))
emit("Transform types by mode of intra prediction.", "MODE_TRANSFORM", "u8", table("mode2txfm_map", 14))
emit("Clause 10.4: fixed probabilities for key frames.", "KF_PARTITION", "u8", table("kf_partition_probs", 48))
emit("By the mode above and the mode on the left.", "KF_Y_MODE", "u8", table("kf_y_mode_probs", 900))
emit("By the mode of luma.", "KF_UV_MODE", "u8", table("kf_uv_mode_probs", 90))
for name, size in (("partition", 48), ("y_mode", 36), ("uv_mode", 90), ("skip", 3), ("is_inter", 4), ("comp_mode", 5), ("comp_ref", 5), ("single_ref", 10), ("tx", 24), ("inter_mode", 21), ("interp_filter", 8), ("mv_joint", 3), ("mv_sign", 2), ("mv_class", 20), ("mv_class0_bit", 2), ("mv_bits", 20), ("mv_class0_fr", 12), ("mv_fr", 6), ("mv_class0_hp", 2), ("mv_hp", 2), ("coef", 1728)):
    try:
        t = table("default_%s_probs" % name, size)
    except AttributeError:
        t = table("default_%s_prob" % name, size)
    emit("Clause 10.5: probabilities at the start.", "DEFAULT_" + name.upper(), "u8", t)
