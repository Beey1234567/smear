#!/usr/bin/env python3
"""Compares the pictures of bbh264 with ffmpeg's or with a file of raw pictures.

    python3 -I compare.py BBH264 FILE [REFERENCE.yuv] [-- OPTIONS FOR BBH264]

Prints "equal N" or the first picture, plane and place that differ. The exit status is 0 only for equal pictures.
"""
import json
import subprocess
import sys

args = sys.argv[1:]
extra = []
if "--" in args:
    extra = args[args.index("--") + 1:]
    args = args[:args.index("--")]
tool, path = args[0], args[1]
probe = json.loads(subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-select_streams", "v:0", "-show_streams", path], capture_output=True).stdout or b"{}")
s = (probe.get("streams") or [{}])[0]
w, h = s.get("width", 0), s.get("height", 0)
# Only the layout may change on ffmpeg's side, not the range of the values.
form = s.get("pix_fmt", "")
grey = form.startswith("gray")
deep = 2 if form.endswith("le") else 1
tall = "422" in form
size = w * h * (2 if tall else 1.5) * deep
size = int(size)
if not grey and not form.startswith(("yuv420p", "yuvj420p", "yuv422p", "yuvj422p")):
    form = "yuv420p"
middle = b"\0\x02" if form == "gray10le" else b"\x80"
if len(args) > 2:
    want = open(args[2], "rb")
else:
    want = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", form, "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
run = subprocess.Popen([tool, "decode", path] + extra + ["-o", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
n = 0
if size == 0:
    print("no size", run.communicate()[1].decode()[:200])
    sys.exit(2)
while True:
    if grey and len(args) < 3:
        a = want.read(w * h * deep)
        a += middle * (len(a) // 2 // deep)
    else:
        a = want.read(size)
    b = run.stdout.read(size)
    if not a and not b:
        break
    if a != b:
        run.kill()
        why = run.stderr.read().decode().strip()[:300]
        if len(a) != len(b):
            print("picture %d: %d bytes instead of %d; %s" % (n, len(b), len(a), why))
            sys.exit(1)
        at = next(i for i in range(size) if a[i] != b[i])
        bad = sum(1 for i in range(size) if a[i] != b[i])
        at //= deep
        if at < w * h:
            place = "luma x %d y %d macroblock %d,%d" % (at % w, at // w, at % w // 16, at // w // 16)
        else:
            k = (at - w * h) % (w * h // (2 if tall else 4))
            place = "chroma x %d y %d macroblock %d,%d" % (k % (w // 2), k // (w // 2), k % (w // 2) // 8, k // (w // 2) // (16 if tall else 8))
        x, y = (int.from_bytes(d[at * deep:(at + 1) * deep], "little") for d in (b, a))
        print("picture %d differs at %s: %d instead of %d, %d bytes" % (n, place, x, y, bad))
        sys.exit(1)
    n += 1
status = run.wait()
why = run.stderr.read().decode().strip()[:300]
print("equal %d%s" % (n, "" if status == 0 else ", but status %d: %s" % (status, why)))
sys.exit(1 if status or n == 0 else 0)
