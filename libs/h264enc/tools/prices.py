#!/usr/bin/env python3
"""Makes libs/h264enc/final/prices.blood: python3 prices.py > ../final/prices.blood"""
import math


def put(doc, name, numbers):
    for x in doc:
        print("/// " + x)
    print("pub const %s: [u16; %d] = [" % (name, len(numbers)))
    line = "   "
    for v in numbers:
        w = " %d," % v
        if len(line + w) > 125:
            print(line)
            line = "   "
        line += w
    print(line + "\n]")


bins = []
for s in range(64):
    p = 0.5 * (0.01875 / 0.5) ** (s / 63)
    bins += [round(-256 * math.log2(1 - p)), round(-256 * math.log2(p))]
print("/// What bins cost.\nnamespace h264enc\n")
put(["The bits of a bin in 1/256, by state * 2, plus 1 when it is not the likely one. State s stands for the probability 0.5 * 0.949 ^ s of the unlikely bin",
     "(9.3.1.2 gives 0.01875 for state 62 and up)."], "BIN_COST", bins)
print()
put(["About what one direction of a vector costs in 1/256 bit, by how far it is from the expected one in quarters of a sample."], "VECTOR_COST",
    [round(256 * (0.6 if d == 0 else 2 * math.log2(d + 1) + 1.6)) for d in range(1024)])
