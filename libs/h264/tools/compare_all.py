#!/usr/bin/env python3
"""Compares bbh264 with ffmpeg over all files of a directory, four at a time: python3 -I compare_all.py BBH264 DIRECTORY [-- OPTIONS]"""
import concurrent.futures
import os
import subprocess
import sys

tool, top = sys.argv[1], sys.argv[2]
rest = sys.argv[3:]
one = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py")
files = sorted(os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs if f.lower().endswith((".mp4", ".mov", ".m4v", ".h264", ".264")))


def run(f):
    r = subprocess.run([sys.executable, "-I", one, tool, f] + rest, capture_output=True, text=True)
    return f, r.returncode, r.stdout.strip() or r.stderr.strip()[-200:]


bad = 0
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for f, code, said in pool.map(run, files):
        bad += code != 0
        print("%s\t%s\t%s" % (os.path.relpath(f, top), "ok" if code == 0 else "BAD", said), flush=True)
print("%d files, %d not equal" % (len(files), bad))
sys.exit(1 if bad else 0)
