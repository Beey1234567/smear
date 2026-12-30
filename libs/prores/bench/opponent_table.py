"""Prints the tables of docs/prores.md from the files that opponent.py wrote. opponent_table.py DIR"""
import glob, json, os, statistics, sys

d = sorted((json.load(open(f)) for f in glob.glob(sys.argv[1] + "/*.json")), key=lambda r: (r["size"] != "1920x1080", r["clip"]))
for title, part, keys in [
    ("Encoding, 422 HQ, frames per second (MB for the clip, PSNR of all components)", "encode",
     ["aw t1", "aw auto", "ks q1 t1", "ks q1 auto", "ks q2 t1", "ks q2 auto", "ks q2 slice", "ks q4 auto", "ks auto"]),
    ("Decoding the file of prores_aw, frames per second to rawvideo in /dev/null", "decode", ["1", "4 slice", "4 frame", "auto", "1 null", "4 slice null", "4 frame null", "auto null"]),
]:
    print(title + "\n")
    print("| | " + " | ".join(r["clip"] for r in d) + " |")
    print("|---|" + "---|" * len(d))
    for k in keys:
        cells = []
        for r in d:
            x = r[part][k]
            c = f"{r['frames'] / x['median']:.1f}"
            if part == "encode":
                c += f" ({x['bytes'] / 1e6:.0f}, {x['psnr'][3]:.1f})"
            cells.append(c)
        print(f"| {k} | " + " | ".join(cells) + " |")
    print()
