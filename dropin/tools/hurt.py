#!/usr/bin/env python3
"""Damaged files, by both programs: hurt.py SMEAR MEDIA COUNT SEED

Makes COUNT damaged files the way fuzz/fuzz.py does, and lets compare.py look at those that smear does itself: what comes out has to be what ffmpeg makes of the same damage.
"""
import os, random, re, shutil, subprocess, sys, tempfile

here = os.path.dirname(os.path.abspath(__file__))
tool, media, count, seed = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
source = open(os.path.join(here, "..", "fuzz", "fuzz.py")).read()
part = {}
exec("import random, struct\nr = random.Random(%d)\n" % seed + source[source.index("JOBS = {"):source.index("FILES = [")] + source[source.index("def hurt(d):"):source.index("room = tempfile")], part)
r, jobs, hurt = part["r"], part["JOBS"], part["hurt"]
files = ["a.mp4", "b.mp4", "nob.mp4", "a.mkv", "a.ts", "a.m4a", "a.mp3", "vbr.mp3", "a.flac", "a.opus", "s16.wav", "p.png", "p.jpg", "p.webp"]
room = tempfile.mkdtemp(dir=os.path.dirname(media))
shutil.copy(os.path.join(media, "a.m4a"), os.path.join(room, "s.m4a"))
lines = []
for i in range(count):
    f = r.choice(files)
    e = f.split(".")[1]
    name = f"x{i}.{e}"
    open(os.path.join(room, name), "wb").write(hurt(open(os.path.join(media, f), "rb").read()))
    words = r.choice([j for j in jobs[e] if "list.txt" not in j]).replace("@", name)
    q = subprocess.run([tool, "-y", *words.split()], cwd=room, env={**os.environ, "SMEAR_SAY": "1", "SMEAR_FFMPEG": "/bin/true"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for g in os.listdir(room):
        if re.match(r"o\d*\.", g):
            os.remove(os.path.join(room, g))
    if b"done by smear" in q.stderr:
        lines.append("-y " + words)
    else:
        os.remove(os.path.join(room, name))
open(os.path.join(os.path.dirname(media), "hurt.txt"), "w").write("\n".join(lines) + "\n")
print(f"{count} damaged files, {len(lines)} done by smear")
subprocess.run([sys.executable, os.path.join(here, "compare.py"), tool, room, os.path.join(os.path.dirname(media), "hurt.txt")])
if "--keep" in sys.argv:
    print(room)
else:
    shutil.rmtree(room)
