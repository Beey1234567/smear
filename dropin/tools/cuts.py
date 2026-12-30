#!/usr/bin/env python3
"""Cuts at random times, by both programs: cuts.py SMEAR MEDIA COUNT [SEED]

Every film of MEDIA in a kind that is copied is cut in a random way, and compare.py's rules decide. Prints the commands that differ.
"""
import os, random, subprocess, sys, tempfile

tool, media, count, seed = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1
r = random.Random(seed)
films = [f for f in ("a.mp4", "b.mp4", "nob.mp4", "silent.mp4", "vfr.mp4", "hevc.mp4", "tall.mp4", "cut.mp4", "ten.mp4", "a.m4a", "mono.m4a", "film.mp4", "a.mov") if os.path.exists(os.path.join(media, f))]
# One time in five on a picture at 10 or 25 in a second, where the two programs could round differently.
time = lambda most: r.choice([f"{r.randint(0, int(most * 50)) * 0.02:.2f}", f"{r.uniform(0, most):.3f}", f"{r.uniform(0, most):.2f}", f"{r.uniform(0, most):.1f}", str(r.randint(0, int(most)))])
lines = []
for _ in range(count):
    f = r.choice(films)
    most = 55 if f == "film.mp4" else 7
    way = r.randint(0, 6)
    a, b = time(most), time(most)
    if float(a) > float(b):
        a, b = b, a
    ends = {0: ["-ss", a, "-i", f], 1: ["-ss", a, "-i", f, "-t", b], 2: ["-ss", a, "-to", b, "-i", f], 3: ["-i", f, "-ss", a], 4: ["-i", f, "-ss", a, "-to", b], 5: ["-i", f, "-t", b], 6: ["-ss", a, "-t", b, "-i", f]}[way]
    more = r.choice([[], [], [], ["-an"], ["-vn"], ["-map", "0:v"], ["-map", "0:a"], ["-movflags", "+faststart"]])
    lines.append(" ".join(["-y", *ends, *more, "-c", "copy", "o" + r.choice([".mp4", ".mp4", ".mp4", ".mov", ".m4a"])]))
with tempfile.NamedTemporaryFile("w", suffix=".txt") as t:
    t.write("\n".join(lines) + "\n")
    t.flush()
    sys.exit(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py"), tool, media, t.name]).returncode)
