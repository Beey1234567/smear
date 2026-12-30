#!/usr/bin/env python3
"""Writes tables.blood and cdfs.blood from the text of the AV1 specification.

    python3 -I tables.py SPEC_DIR OUT_DIR

SPEC_DIR is a checkout of https://github.com/AOMediaCodec/av1-spec. No number is typed by hand here except the shapes of the
probability tables; every array is taken from the specification and checked against the size it states.
"""
import re
import sys
import os

spec, out = sys.argv[1:3]
text = ""
for name in ["03.symbols.md", "06.bitstream.syntax.md", "07.bitstream.semantics.md", "08.decoding.process.md", "09.parsing.process.md", "10.additional.tables.md"]:
    text += open(os.path.join(spec, name)).read() + "\n"

# Names that stand for numbers.
names = {}
for m in re.finditer(r"^\|\s*`([A-Z][A-Z0-9_]*)`\s*\|\s*(\d+)\s*\|", text, re.M):
    names[m.group(1)] = int(m.group(2))
BLOCKS = "4X4 4X8 8X4 8X8 8X16 16X8 16X16 16X32 32X16 32X32 32X64 64X32 64X64 64X128 128X64 128X128 4X16 16X4 8X32 32X8 16X64 64X16".split()
for i, b in enumerate(BLOCKS):
    names["BLOCK_" + b] = i
names["BLOCK_INVALID"] = 22
TXS = "4X4 8X8 16X16 32X32 64X64 4X8 8X4 8X16 16X8 16X32 32X16 32X64 64X32 4X16 16X4 8X32 32X8 16X64 64X16".split()
for i, t in enumerate(TXS):
    names["TX_" + t] = i
names["WARPEDPIXEL_PREC_SHIFTS"] = names["SUPERRES_FILTER_SHIFTS"] = 64
names["SGRPROJ_PARAMS_BITS"] = 4
names["RESTORE_SWITCHABLE"] = 3
for i, w in enumerate("HORIZONTAL VERTICAL OBLIQUE27 OBLIQUE63 OBLIQUE117 OBLIQUE153".split()):
    names["WEDGE_" + w] = i
for i, w in enumerate("DC V H D45 D135 D113 D157 D203 D67 SMOOTH SMOOTH_V SMOOTH_H PAETH UV_CFL".split()):
    names[w + "_PRED"] = i


def number(token):
    token = re.sub(r"\s", "", token)
    e = re.sub(r"[A-Z][A-Z0-9_]*", lambda m: str(names[m.group(0)]) if m.group(0) in names else sys.exit("unknown name in " + token), token)
    assert re.fullmatch(r"[-0-9+*()<]+", e), token
    return eval(e)


def table(name):
    """All numbers of an array of the specification, in order."""
    m = re.search(r"^[ \t]*" + re.escape(name) + r"\s*((?:\[[^\]]*\]\s*)+)=\s*\{", text, re.M)
    assert m, name
    i = m.end()
    depth, j = 1, i
    while depth:
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        j += 1
    body = re.sub(r"//.*|/\*.*?\*/", "", text[i:j - 1])
    # One table of the text lacks a comma at the end of a line.
    body = re.sub(r"([A-Z0-9])[ \t]*\n\s*([A-Z])", r"\1,\2", body)
    values = [number(t) for t in re.split(r"[,{}]", body) if t.strip()]
    dims = [number(d) if d.strip() else None for d in re.findall(r"\[([^\]]*)\]", m.group(1).replace("\\", ""))]
    size = 1
    for d in dims:
        size *= d
    assert size == len(values), (name, dims, len(values))
    return values


def write(f, name, values, kind=None, doc=None):
    lo, hi = min(values), max(values)
    if not kind:
        kind = "u8" if lo >= 0 and hi < 256 else "i8" if lo >= -128 and hi < 128 else "i16" if lo >= -32768 and hi < 32768 else "u16" if lo >= 0 and hi < 65536 else "u32" if lo >= 0 else "i32"
    if doc:
        f.write("/// %s\n" % doc)
    f.write("pub const %s: [%s; %d] = [\n" % (name, kind, len(values)))
    line = "   "
    for v in values:
        s = " %d," % v
        if len(line) + len(s) > 150:
            f.write(line + "\n")
            line = "   "
        line += s
    f.write(line + "\n]\n\n")


HEAD = "/// Made by libs/av1/tools/tables.py from the AV1 Bitstream & Decoding Process Specification; do not edit.\nnamespace av1\n\n"

with open(os.path.join(out, "tables.blood"), "w") as f:
    f.write(HEAD)
    simple = [
        ("Mi_Width_Log2", "WIDE4_LOG"), ("Mi_Height_Log2", "HIGH4_LOG"), ("Num_4x4_Blocks_Wide", "WIDE4"), ("Num_4x4_Blocks_High", "HIGH4"),
        ("Size_Group", "SIZE_GROUP"), ("Max_Tx_Size_Rect", "MOST_TX"), ("Max_Tx_Depth", "TX_DEPTH"), ("Partition_Subsize", "PARTS"),
        ("Split_Tx_Size", "TX_SPLIT"), ("Mode_To_Txfm", "MODE_TX"), ("Palette_Color_Context", "PALETTE_CONTEXT"),
        ("Sm_Weights_Tx_4x4", None), ("Mode_To_Angle", "MODE_ANGLE"), ("Dr_Intra_Derivative", "SLOPE"), ("Intra_Filter_Taps", None),
        ("Tx_Size_Sqr", "TX_SMALL"), ("Tx_Size_Sqr_Up", "TX_LARGE"), ("Tx_Width_Log2", "TX_WIDE_LOG"), ("Tx_Height_Log2", "TX_HIGH_LOG"),
        ("Wedge_Bits", "WEDGE_BITS"), ("Adjusted_Tx_Size", "TX_CODED"), ("Gaussian_Sequence", "GAUSSIAN"), ("Qm_Offset", "MATRIX_AT"),
        ("Quantizer_Matrix", "MATRIX"), ("Dc_Qlookup", "DC_STEP"), ("Ac_Qlookup", "AC_STEP"), ("Subpel_Filters", "SUBPEL"),
        ("Warped_Filters", "WARP_TAPS"), ("Div_Lut", "DIVIDE"), ("Upscale_Filter", "UPSCALE"), ("Sgr_Params", "SGR_SETS"),
        ("Coeff_Base_Ctx_Offset", "BASE_OFFSET"), ("Wedge_Codebook", "WEDGE_BOOK"), ("Wedge_Master_Oblique_Odd", "WEDGE_ODD"),
        ("Wedge_Master_Oblique_Even", "WEDGE_EVEN"), ("Wedge_Master_Vertical", "WEDGE_UPRIGHT"), ("Ii_Weights_1d", "BLEND_INTRA"),
        ("Div_Mult", "DIVIDE_MV"), ("Transform_Row_Shift", "ROW_SHIFT"), ("Cos128_Lookup", "COSINE"),
        ("Tx_Type_Intra_Inv_Set1", "TX_INTRA_1"), ("Tx_Type_Intra_Inv_Set2", "TX_INTRA_2"),
        ("Tx_Type_Inter_Inv_Set1", "TX_INTER_1"), ("Tx_Type_Inter_Inv_Set2", "TX_INTER_2"),
        ("Tx_Type_In_Set_Intra", "TX_IN_INTRA"), ("Tx_Type_In_Set_Inter", "TX_IN_INTER"),
        ("Cdef_Uv_Dir", "CDEF_UV"), ("Cdef_Directions", "CDEF_WAY"), ("Subsampled_Size", None),
    ]
    TYPES = "DCT_DCT ADST_DCT DCT_ADST ADST_ADST FLIPADST_DCT DCT_FLIPADST FLIPADST_FLIPADST ADST_FLIPADST FLIPADST_ADST IDTX V_DCT H_DCT V_ADST H_ADST V_FLIPADST H_FLIPADST".split()
    for i, t in enumerate(TYPES):
        names[t] = i
    names["MAX_FRAME_DISTANCE"] = 31
    for name, to in simple:
        if to:
            write(f, to, table(name), "i16" if to == "WARP_TAPS" else None, doc=name)
    write(f, "SMOOTH", [0] * 4 + table("Sm_Weights_Tx_4x4") + table("Sm_Weights_Tx_8x8") + table("Sm_Weights_Tx_16x16") + table("Sm_Weights_Tx_32x32") + table("Sm_Weights_Tx_64x64"), "i16",
          "Sm_Weights_Tx_*, each beginning at its own size")
    write(f, "SGR_SHARE", [1] + [((z << 8) + z // 2) // (z + 1) for z in range(1, 255)] + [256], "u16", "a2 of the box filter process for each z")
    obmc = [0] * 2
    for n in (2, 4, 8, 16, 32):
        obmc += table("Obmc_Mask_%d" % n)
    write(f, "OVERLAP", obmc, "i16", "Obmc_Mask_*, each beginning at its own size")
    sub = table("Subsampled_Size")
    write(f, "CHROMA_SIZE", [sub[i * 4 + 3] for i in range(22)], doc="Subsampled_Size for 4:2:0")
    # Scans: for each coded transform size and class. Class 0 is the default scan; 1 is for transforms across only (mcol), 2 down only (mrow).
    scans = []
    for t in range(19):
        w, h = [min(32, int(x)) for x in TXS[t].split("X")]
        size = "%dx%d" % (w, h)
        for kind in ("Default", "Mcol", "Mrow"):
            if kind != "Default" and max(w, h) > 16:
                continue
            s = table("%s_Scan_%s" % (kind, size))
            assert sorted(s) == list(range(w * h))
            key = (kind, size)
            if key not in dict(scans):
                scans.append((key, s))
    taps, pairs = table("Intra_Filter_Taps"), []
    for m in range(5):
        for j in range(4):
            for i in range(8):
                pairs += [taps[m * 56 + i * 7 + 2 * j], taps[m * 56 + i * 7 + 2 * j + 1] if j < 3 else 0]
    write(f, "FILTER_PAIRS", pairs, "i16", "Intra_Filter_Taps: for each mode four vectors, which have two taps for each of the eight samples")
    # What the coefficient reader needs for each place, in the order of the scan.
    offset = table("Coeff_Base_Ctx_Offset")
    at, steps, seen = [], [], {}
    for t in range(19):
        w, h = [min(32, int(x)) for x in TXS[t].split("X")]
        for c, kind in enumerate(("Default", "Mcol", "Mrow")):
            if c and max(w, h) > 16:
                at.append(0)
                continue
            row = []
            for pos in dict(scans)[(kind, "%dx%d" % (w, h))]:
                y, x = pos // w, pos % w
                if c == 0:
                    base, more = offset[t * 25 + min(y, 4) * 5 + min(x, 4)], 7 if x < 2 and y < 2 else 14
                else:
                    k = x if c == 1 else y
                    base, more = 26 + 5 * min(k, 2), 7 if k == 0 else 14
                if pos == 0:
                    more = 0
                row.append((x * 32 + y) | (y * (w + 4) + x) << 10 | base << 21 | more << 27)
            row = tuple(row)
            if row not in seen:
                seen[row] = len(steps)
                steps += row
            at.append(seen[row])
    write(f, "STEPS_AT", at, "u16", "Where the steps of a transform size and class (size * 3 + class) begin in STEPS. Class 0 has transforms in both directions, 1 only across, 2 only down")
    write(f, "STEPS", steps, "u32", "For each coefficient in the order of the scan: its place by columns of 32 (10 bits), its place in the memory of levels, whose rows have 4 numbers more than the block (11 bits), what is added to the context of coeff_base (6 bits) and to that of coeff_br (4 bits)")

# --- probabilities ---
# name, contexts (dims), symbols, table, how often the table is repeated in front, whether it depends on the quantizer
L = [
    ("Y_MODE", [4], 13, "Y_Mode", 1), ("KEY_Y_MODE", [5, 5], 13, "Intra_Frame_Y_Mode", 1),
    ("UV_MODE", [13], 13, "Uv_Mode_Cfl_Not_Allowed", 1), ("UV_MODE_CFL", [13], 14, "Uv_Mode_Cfl_Allowed", 1),
    ("ANGLE", [8], 7, "Angle_Delta", 1), ("INTRABC", [], 2, "Intrabc", 1),
    ("PART_8", [4], 4, "Partition_W8", 1), ("PART_16", [4], 10, "Partition_W16", 1), ("PART_32", [4], 10, "Partition_W32", 1),
    ("PART_64", [4], 10, "Partition_W64", 1), ("PART_128", [4], 8, "Partition_W128", 1),
    ("SEGMENT", [3], 8, "Segment_Id", 1), ("SEGMENT_SAME", [3], 2, "Segment_Id_Predicted", 1),
    ("TX_8", [3], 2, "Tx_8x8", 1), ("TX_16", [3], 3, "Tx_16x16", 1), ("TX_32", [3], 3, "Tx_32x32", 1), ("TX_64", [3], 3, "Tx_64x64", 1),
    ("TX_SPLITS", [21], 2, "Txfm_Split", 1), ("FILTER_MODE", [], 5, "Filter_Intra_Mode", 1), ("FILTER_USE", [22], 2, "Filter_Intra", 1),
    ("INTERP", [16], 3, "Interp_Filter", 1), ("MOTION_MODE", [22], 3, "Motion_Mode", 1),
    ("NEW_MV", [6], 2, "New_Mv", 1), ("ZERO_MV", [2], 2, "Zero_Mv", 1), ("REF_MV", [6], 2, "Ref_Mv", 1),
    ("PAIR_MODE", [8], 8, "Compound_Mode", 1), ("DRL", [3], 2, "Drl_Mode", 1), ("IS_INTER", [4], 2, "Is_Inter", 1),
    ("PAIR_USE", [5], 2, "Comp_Mode", 1), ("SKIP_MODE", [3], 2, "Skip_Mode", 1), ("SKIP", [3], 2, "Skip", 1),
    ("PAIR_REF", [3, 3], 2, "Comp_Ref", 1), ("PAIR_BACK", [3, 2], 2, "Comp_Bwd_Ref", 1), ("ONE_REF", [3, 6], 2, "Single_Ref", 1),
    ("MV_JOINT", [2], 4, "Mv_Joint", 2), ("MV_CLASS", [2, 2], 11, "Mv_Class", 2), ("MV_LOW", [2, 2], 2, "Mv_Class0_Bit", 4),
    ("MV_FR", [2, 2], 4, "Mv_Fr", 2), ("MV_LOW_FR", [2, 2, 2], 4, "Mv_Class0_Fr", 2), ("MV_LOW_HP", [2, 2], 2, "Mv_Class0_Hp", 4),
    ("MV_SIGN", [2, 2], 2, "Mv_Sign", 4), ("MV_BIT", [2, 2, 10], 2, "Mv_Bit", 4), ("MV_HP", [2, 2], 2, "Mv_Hp", 4),
    ("PAL_Y", [7, 3], 2, "Palette_Y_Mode", 1), ("PAL_UV", [2], 2, "Palette_Uv_Mode", 1),
    ("PAL_Y_SIZE", [7], 7, "Palette_Y_Size", 1), ("PAL_UV_SIZE", [7], 7, "Palette_Uv_Size", 1),
]
for n in range(2, 9):
    L.append(("PAL_Y_%d" % n, [5], n, "Palette_Size_%d_Y_Color" % n, 1))
for n in range(2, 9):
    L.append(("PAL_UV_%d" % n, [5], n, "Palette_Size_%d_Uv_Color" % n, 1))
L += [
    ("DELTA_Q", [], 4, "Delta_Q", 1), ("DELTA_LF", [], 4, "Delta_Lf", 1), ("DELTA_LFS", [4], 4, "Delta_Lf", 4),
    ("TX_INTRA1", [2, 13], 7, "Intra_Tx_Type_Set1", 1), ("TX_INTRA2", [3, 13], 5, "Intra_Tx_Type_Set2", 1),
    ("TX_INTER1", [2], 16, "Inter_Tx_Type_Set1", 1), ("TX_INTER2", [], 12, "Inter_Tx_Type_Set2", 1), ("TX_INTER3", [4], 2, "Inter_Tx_Type_Set3", 1),
    ("OBMC_USE", [22], 2, "Use_Obmc", 1), ("BLEND_USE", [3], 2, "Inter_Intra", 1), ("PAIR_KIND", [5], 2, "Comp_Ref_Type", 1),
    ("CFL_SIGN", [], 8, "Cfl_Sign", 1), ("ONE_WAY", [3, 3], 2, "Uni_Comp_Ref", 1), ("BLEND_WEDGE", [22], 2, "Wedge_Inter_Intra", 1),
    ("GROUP", [6], 2, "Comp_Group_Idx", 1), ("DISTANCE", [6], 2, "Compound_Idx", 1), ("MASK_KIND", [22], 2, "Compound_Type", 1),
    ("BLEND_MODE", [3], 4, "Inter_Intra_Mode", 1), ("WEDGE", [22], 16, "Wedge_Index", 1), ("CFL_ALPHA", [6], 16, "Cfl_Alpha", 1),
    ("WIENER_USE", [], 2, "Use_Wiener", 1), ("SGR_USE", [], 2, "Use_Sgrproj", 1), ("RESTORE", [], 3, "Restoration_Type", 1),
]
Q = [
    ("ALL_ZERO", [5, 13], 2, "Txb_Skip"), ("EOB_16", [2, 2], 5, "Eob_Pt_16"), ("EOB_32", [2, 2], 6, "Eob_Pt_32"),
    ("EOB_64", [2, 2], 7, "Eob_Pt_64"), ("EOB_128", [2, 2], 8, "Eob_Pt_128"), ("EOB_256", [2, 2], 9, "Eob_Pt_256"),
    ("EOB_512", [2], 10, "Eob_Pt_512"), ("EOB_1024", [2], 11, "Eob_Pt_1024"), ("EOB_EXTRA", [5, 2, 9], 2, "Eob_Extra"),
    ("DC_SIGN", [2, 3], 2, "Dc_Sign"), ("LAST_BASE", [5, 2, 4], 3, "Coeff_Base_Eob"), ("BASE", [5, 2, 42], 4, "Coeff_Base"),
    ("MORE", [5, 2, 21], 4, "Coeff_Br"),
]


def stride(n):
    return 4 if n <= 3 else 8 if n <= 7 else 16 if n <= 15 else 24


def spread(values, n):
    """Tables of n symbols as this decoder keeps them: 32768 - x, the count behind, padded."""
    r = []
    for i in range(0, len(values), n + 1):
        row = values[i:i + n + 1]
        assert row[n] == 0 and row[n - 1] == 32768 and row == sorted(row[:n]) + [0], row
        r += [32768 - v for v in row[:n]] + [0] + [0] * (stride(n) - n - 1)
    return r


with open(os.path.join(out, "cdfs.blood"), "w") as f:
    f.write(HEAD)
    f.write("// Where the probabilities of each syntax element begin in the memory of a tile. One context takes 4 numbers for up to 3 symbols, 8 for\n"
            "// up to 7, 16 for up to 15 and 24 for 16: 32768 minus the cumulated probability of each symbol, and then how often it was used.\n")
    at, first, groups = 0, [], []

    def place(name, dims, n):
        global at
        count = 1
        for d in dims:
            count *= d
        f.write("pub const P_%s: u64 = %d\n" % (name, at))
        groups.append((at, count, stride(n), n))
        at += count * stride(n)
        return count

    for name, dims, n, source, times in L:
        v = table("Default_%s_Cdf" % source) * times
        count = place(name, dims, n)
        assert len(v) == count * (n + 1), (name, len(v), count, n)
        first += spread(v, n)
    base = at
    second = [[], [], [], []]
    for name, dims, n, source in Q:
        v = table("Default_%s_Cdf" % source)
        count = place(name, dims, n)
        assert len(v) == 4 * count * (n + 1), (name, len(v), count, n)
        for q in range(4):
            second[q] += spread(v[q * len(v) // 4:(q + 1) * len(v) // 4], n)
    # Whoever reads a table reads sixteen numbers and one more.
    f.write("/// Where those of coefficients begin.\npub const P_LEVELS: u64 = %d\n/// How many numbers there are in all.\npub const P_ALL: u64 = %d\n\n" % (base, at))
    assert len(first) == base and all(len(s) == at - base for s in second)
    flat = []
    for g in groups:
        flat += list(g)
    write(f, "P_GROUPS", flat, "u16", "For each element: its place, the number of contexts, numbers for each context, symbols")
    write(f, "P_FIRST", first, "i16", "The probabilities at the start of an independent frame, without those of coefficients")
    write(f, "P_FIRST_LEVELS", sum(second, []), "i16", "Those of coefficients for four ranges of the quantizer index")
print("probabilities:", base, at)
