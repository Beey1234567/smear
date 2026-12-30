#!/usr/bin/env python3
"""Puts every option of `ffmpeg -h full` into commands that smear would do itself, and checks that it hands them over: options.py SMEAR MEDIA

An option may only stay with smear if words.blood names it; then the command is printed for a look by eye, unless it stands in KNOWN below with the reason.
ffmpeg itself does not run: /bin/true stands for it.
"""
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

tool, media = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
FF = os.environ.get("FFMPEG", "ffmpeg")
text = subprocess.run([FF, "-hide_banner", "-h", "full"], capture_output=True, text=True).stdout
names = {}
for l in text.splitlines():
    m = re.match(r"^\s{0,2}-([A-Za-z0-9_-]+)(?:\[?:?<?\S*)?\s+(<\w+>|\S*)", l)
    if m:
        names.setdefault(m[1], m[2])
VALUE = {"<int>": "1", "<int64>": "1", "<float>": "1", "<double>": "1", "<boolean>": "1", "<rational>": "1", "<duration>": "1", "<string>": "x", "<flags>": "1", "<image_size>": "64x64", "<pix_fmt>": "gray"}
JOBS = [("words.srt", [], "o.vtt"), ("x_8.mp4", ["-t", "1"], "o.yuv"), ("s1.mkv", ["-c", "copy", "-c:s", "mov_text"], "o.mp4"), ("a.mp4", ["-c", "copy"], "o.mp4"), ("a.mp3", [], "o.wav"), ("a.mp4", ["-ss", "1"], "o%d.png"), ("s16.wav", [], "o.flac"), ("a.mp4", ["-t", "1"], "o.gif")]
here = os.path.dirname(os.path.abspath(__file__))
known = set(re.findall(r'name: "(\w+)"', open(os.path.join(here, "..", "words.blood")).read()))


def one(x):
    name, kind = x
    out = []
    for src, opts, dst in JOBS:
        for place in range(2):
            for value in ([VALUE.get(kind, "1")], []):
                a = ["-" + name, *value]
                words = ["-y", *(a if place == 0 else []), "-i", os.path.join(media, src), *opts, *(a if place == 1 else [])]
                d = tempfile.mkdtemp()
                r = subprocess.run([tool, *words, os.path.join(d, dst)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env={**os.environ, "SMEAR_SAY": "1", "SMEAR_FFMPEG": "/bin/true"})
                subprocess.run(["rm", "-r", d])
                out.append((name, " ".join(["-y", *(a if place == 0 else []), "-i", src, *opts, *(a if place == 1 else []), dst]), b"done by smear" in r.stderr, r.returncode))
    return out


with ThreadPoolExecutor(8) as e:
    rows = [r for v in e.map(one, sorted(names.items())) for r in v]
mine = [r for r in rows if r[2]]
bad = [r for r in mine if r[0].removeprefix("no") not in known and r[0] not in known]
print(f"{len(names)} options, {len(rows)} commands, {len(mine)} stay with smear, {len(bad)} of them with an option that words.blood does not name")
for r in bad:
    print("BAD ", r[1])
for r in mine:
    print("mine", r[1])
crash = [r for r in rows if r[3] != 0]
print(f"{len(crash)} ended with another status than 0")
for r in crash[:10]:
    print("     ", r[3], r[1])
