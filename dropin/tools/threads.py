#!/usr/bin/env python3
"""The same result with 1, 2 and 4 processors: threads.py SMEAR MEDIA LIST...

Every command of the lists that smear does itself runs held on 1, 2 and 4 processors (sched_setaffinity, which the number of threads follows), with the wish for our own
encoders as well (SMEAR_USE=ours). The bytes of all new files and of standard output have to be the same.
"""
import hashlib, os, re, shlex, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

tool, media = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
lines = [l.strip() for n in sys.argv[3:] for l in open(n) if l.strip() and not l.startswith("#")]
lines = [l.split(" | ", 1)[-1] if " | " in l and not l.startswith("-") else l for l in lines]


def run(line, cpus):
    d = tempfile.mkdtemp(dir=os.path.dirname(media))
    for f in os.listdir(media):
        os.link(os.path.join(media, f), os.path.join(d, f))
    before = set(os.listdir(d))
    src = subprocess.DEVNULL
    if m := re.search(r" (\|?)< (\S+)$", line):
        src, line = open(os.path.join(d, m[2]), "rb"), line[: m.start()]
    r = subprocess.run([tool, *shlex.split(line)], cwd=d, stdin=src, capture_output=True, preexec_fn=lambda: os.sched_setaffinity(0, cpus),
                       env={**os.environ, "SMEAR_SAY": "1", "SMEAR_USE": "ours", "SMEAR_FFMPEG": "/bin/true"})
    h = hashlib.sha256(r.stdout)
    for f in sorted(set(os.listdir(d)) - before):
        h.update(f.encode() + open(os.path.join(d, f), "rb").read())
    shutil.rmtree(d)
    return b"done by smear" in r.stderr, h.hexdigest()


def one(l):
    ours, a = run(l, {0})
    return None if not ours else (l, a == run(l, {1, 2})[1] and a == run(l, {0, 1, 2, 3})[1])


with ThreadPoolExecutor(3) as e:
    rows = [r for r in e.map(one, lines) if r]
for l, same in rows:
    if not same:
        print("differs:", l)
print(f"{len(rows)} commands, {sum(not s for _, s in rows)} with other bytes")
