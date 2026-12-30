"""Writes ../tables.blood from the text of ETSI TS 102 114 V1.6.1: tables.py SPEC.txt
SPEC.txt is made by `pdftotext -layout`; docs/dts.md has the address and the checksum of the document. spec.py reads and checks it."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import spec

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tables.blood")
t = spec.tables(sys.argv[1])
o = ["""/// The tables of clauses D.1 to D.9 and 5.4.3 of ETSI TS 102 114 V1.6.1, written by tools/tables.py from the text of the document.
/// Misprints of the document that were put right are named in tools/spec.py.
namespace dts
"""]


def table(name, kind, values, comment, per=8):
    o.append(f"/// {comment}\nconst {name}: [{kind}; {len(values)}] = [")
    for i in range(0, len(values), per):
        o.append("    " + ", ".join(str(v) for v in values[i:i + per]) + ",")
    o.append("]\n")


def f32(v):
    return repr(float(v)) if "e" not in repr(float(v)) else format(float(v), ".12f") if abs(v) > 1e-3 else repr(float(v))


order = {1: "A", 2: "ABC", 3: "ABC", 4: "ABC", 5: "ABC", 6: "ABCDEFG", 7: "ABCDEFG", 8: "ABCDEFG", 9: "ABCDEFG", 10: "ABCDEFG"}
levels = {1: 3, 2: 5, 3: 7, 4: 9, 5: 13, 6: 17, 7: 25, 8: 33, 9: 65, 10: 129}
names = [c + str(levels[a]) for a in order for c in order[a]] + [f"S{c}129" for c in "ABCDE"] + [f"{c}12" for c in "ABCDE"] + [f"{c}4" for c in "ABCD"]
codes, ends = [], [0]
for n in names:
    for level, length, code in sorted(t["books"][n], key=lambda r: (r[1], r[2])):
        codes.append((level + 128) << 24 | length << 16 | code)
    ends.append(len(codes))
o.append("/// Where the books stand in BOOK_AT: those for samples by the number of bits (ABITS 1 to 10), then scale factors, ABITS and TMODE.")
k, first = 0, []
for a in order:
    first.append(k)
    k += len(order[a])
o.append(f"const FIRST_BOOK: [u64; 11] = [0, {', '.join(str(x) for x in first)}]")
o.append(f"const SCALE_BOOKS: u64 = {k}\nconst ABITS_BOOKS: u64 = {k + 5}\nconst TMODE_BOOKS: u64 = {k + 10}\nconst BOOKS: u64 = {len(names)}\n")
table("BOOK_AT", "u64", ends, "The first code of each book in CODES, and the end. Order: " + " ".join(names) + ".", 16)
table("CODES", "u32", codes, "Clause D.5: the value plus 128 in the upper 8 bits, the length in the next 8, the code in the lower 16.", 12)
table("SCALE_6", "f32", [f"{x}.0" for x in t["scale6"]], "Clause D.1.1. 0 stands for an invalid number.", 12)
table("SCALE_7", "f32", [f"{x}.0" for x in t["scale7"]], "Clause D.1.2.", 12)
table("STEP_LOSSY", "u32", t["lossy"], "Clause D.2.1: step sizes times 2^22.", 12)
table("STEP_LOSSLESS", "u32", t["lossless"], "Clause D.2.2.", 12)
table("JOINT", "f32", [f32(x) for x in t["joint"]], "Clause D.3: scale factors for joint coding.")
table("FIR_PERFECT", "f32", [f32(x) for x in t["perfect"]], "Clause D.8: the synthesis filter for FILTS = 1.")
table("FIR_USUAL", "f32", [f32(x) for x in t["usual"]], "Clause D.8: the synthesis filter for FILTS = 0.")
table("LFE_64", "f32", [f32(x) for x in t["lfe64"]], "Clause D.8: interpolation of the LFE channel by 64.")
table("LFE_128", "f32", [f32(x) for x in t["lfe128"]], "Clause D.8: interpolation of the LFE channel by 128.")
table("FIR_96", "f32", [f32(x) for x in t["fir96"]], "Clause D.9: the synthesis filter for 64 bands (X96).")
table("MIX", "u32", t["mix"], "Clause D.11: factors of an embedded mix times 32768, -60 to 0 dB.", 16)
table("UNMIX", "u32", t["unmix"], "Clause D.11: their inverses times 65536, from -40 dB on; 0 below.", 16)
open(OUT, "w").write("\n".join(o))
