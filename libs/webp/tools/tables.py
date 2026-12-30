#!/usr/bin/env python3
"""Writes libs/webp/tables.blood from the texts of RFC 6386 (VP8) and RFC 9649 (WebP).

    python3 -I tables.py rfc6386.txt rfc9649.txt > ../tables.blood

Only the numbered sections in front of the attached source code of RFC 6386 are used. Every table is checked for its size.
"""
import re
import sys

vp8 = open(sys.argv[1], encoding="utf-8").read().split("\n")
webp = open(sys.argv[2], encoding="utf-8").read().split("\n")
end = next(i for i, l in enumerate(vp8) if l.startswith("20.  Attachment One") and i > 1000)
vp8 = [l for l in vp8[:end] if not l.startswith(("Bankoski", "RFC 6386"))]


def braces(lines, start, count):
    """The numbers between the first brace after a line with `start` and "};"."""
    at = next(i for i, l in enumerate(lines) if start in l and "=" in l + lines[i + 1] and not l.rstrip().endswith(";"))
    text = "\n".join(lines[at:])
    text = text[text.index("=") + 1:]
    text = re.sub(r"/\*.*?\*/", "", text[:text.index("};")], flags=re.S)
    out = [int(x) for x in re.findall(r"\d+", text)]
    assert len(out) == count, (start, len(out), count)
    return out


def show(doc, name, kind, values):
    print("\n/// " + doc)
    print(f"pub const {name}: [{kind}; {len(values)}] = [")
    line = "   "
    for v in values:
        if len(line) + len(str(v)) + 2 > 118:
            print(line)
            line = "   "
        line += f" {v},"
    print(line)
    print("]")


print("/// Tables of RFC 6386 (VP8) and RFC 9649 (WebP). Made by tools/tables.py from their texts.")
print("namespace webp")
show("Section 11.5: probabilities of the modes of luma subblocks, by the mode above, the mode on the left and the place in the tree.", "MODE_PROBS", "u8", braces(vp8, "const Prob kf_bmode_prob [num_intra_bmodes]", 900))
show("Section 13.4: how probable it is that a probability of coefficients is not changed.", "UPDATE_PROBS", "u8", braces(vp8, "const Prob coeff_update_probs", 1056))
show("Section 13.5: the probabilities of coefficients to begin with, by kind of block, band, neighbours and place in the tree.", "START_PROBS", "u8", braces(vp8, "const Prob default_coeff_probs", 1056))
show("Section 14.1: steps of DC values by index.", "DC_STEPS", "u16", braces(vp8, "dc_qlookup", 128))
show("Section 14.1: steps of AC values by index.", "AC_STEPS", "u16", braces(vp8, "ac_qlookup", 128))

at = next(i for i, l in enumerate(webp) if l.strip().startswith("(0, 1),  (1, 0),"))
stop = next(i for i, l in enumerate(webp) if "Figure 20" in l)
pairs = re.findall(r"\((-?\d+), (\d+)\)", "\n".join(webp[at:stop]))
assert len(set(pairs)) == 120 and len(pairs) == 120
show("RFC 9649, figure 20: pixels to the left (x) and rows above (y) for the distance codes 1 to 120, as y * 16 + x + 7.", "NEAR", "u8", [int(y) * 16 + int(x) + 7 for x, y in pairs])
