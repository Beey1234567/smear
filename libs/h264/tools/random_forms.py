#!/usr/bin/env python3
"""Compares bbh264 with x264's own pictures and with ffmpeg's, on small files that x264 makes with settings drawn by chance, in all forms.

    python3 -I random_forms.py BBH264 OUT.tsv [--each N] [--first N] [--forms LIST] [--constrained] [--film FILE]... [--work DIR]

Every form gets N files (60). A file is decoded with 1, 2, 4 and 8 threads; all have to give the pictures that x264 kept while it wrote (dump-yuv),
and ffmpeg's. The one exception: interlaced files with constrained-intra. x264 breaks the standard there, and ffmpeg shows some of them wrongly,
so only x264's own pictures count; "equal, ffmpeg differs" and "equal, ffmpeg complains" say what ffmpeg does.
The number of a file decides its settings. Widths of one macroblock are as frequent as all others together, because errors at both edges show there.
--constrained sets constrained-intra for all files. With --film every file with an odd number is made from a place in one of these films, larger,
so that intra macroblocks and others lie side by side.
"""
import argparse
import concurrent.futures
import hashlib
import os
import random
import shutil
import subprocess

FORMATS = {"tff": "yuv420p", "bff": "yuv420p", "10": "yuv420p10le", "422": "yuv422p", "422-10": "yuv422p10le", "tff-422": "yuv422p", "bff-10": "yuv420p10le", "tff-422-10": "yuv422p10le"}


def settings(form, k, constrained=False):
    r = random.Random("%s %d" % (form, k))
    fields = form[:3] if form[:3] in ("tff", "bff") else ""
    step = 4 if fields else 1 if "422" in form else 2
    w = 16 if r.random() < 0.5 else r.choice([18, 32, 34, 48, 64, 98, 176])
    h = r.choice([16, 32, 48, 64, 100, 144, 176, 240, 336]) // step * step
    if r.random() < 0.2:
        h = max(h - step, 16)
    o = {
        "bframes": r.choice([0, 1, 2, 3, 5]), "ref": r.choice([1, 2, 3, 4, 8, 16]), "cabac": r.randint(0, 1), "8x8dct": r.randint(0, 1),
        "direct": r.choice(["none", "spatial", "temporal", "auto"]), "weightp": r.randint(0, 2), "weightb": r.randint(0, 1),
        "b-pyramid": r.choice(["none", "strict", "normal"]), "b-adapt": r.randint(0, 2), "keyint": r.choice([1, 5, 12, 250]), "open-gop": r.randint(0, 1),
        "qp" if r.random() < 0.3 else "crf": r.choice([1, 8, 15, 22, 28, 36, 45]), "subme": r.choice([1, 4, 7, 9, 10]), "trellis": r.randint(0, 2),
        "partitions": r.choice(["none", "all", "p8x8,b8x8,i8x8,i4x4"]), "me": r.choice(["dia", "hex", "umh"]), "chroma-qp-offset": r.choice([-12, -3, 0, 5, 12]),
        "deblock": "%d,%d" % (r.randint(-6, 6), r.randint(-6, 6)), "aq-mode": r.randint(0, 3), "threads": 1,
    }
    if r.random() < 0.15:
        o["no-deblock"] = 1
    if r.random() < 0.2:
        o["cqm"] = "jvt"
    if r.random() < 0.15 or constrained:
        o["constrained-intra"] = 1
    n = r.random()
    if n < 0.2:
        o["slices"] = r.randint(2, 6)
    elif n < 0.4:
        o["slice-max-size"] = r.choice([150, 300, 700])
    elif n < 0.5 and not fields:
        o["slice-max-mbs"] = r.randint(1, 30)
    if fields:
        o[fields] = 1
    if constrained:
        # Few levels of quality leave intra blocks beside others; and all kinds of blocks have to occur.
        o["partitions"] = r.choice(["none", "all", "i8x8", "p8x8,b8x8,i8x8,i4x4"])
        o.pop("qp", None)
        o["crf"] = r.choice([4, 12, 20, 28, 40])
    # The option parser takes ":" and "," for itself.
    line = ":".join("%s=%s" % (a, str(b).replace(",", "\\,") if a == "partitions" else b) for a, b in o.items())
    return w, h, fields, line, r.choice(["noise=alls=30:allf=t", "noise=alls=6:allf=t", "null", "fade=in:0:20"])


def make(form, k, path, constrained, films):
    w, h, fields, line, more = settings(form, k, constrained)
    source = ["-f", "lavfi", "-i", "testsrc2=s=192x192:r=25,rotate=0.07*n,hue=h=5*n"]
    frames = 25
    if films and k % 2 == 1:
        r = random.Random("film %s %d" % (form, k))
        w, h, more, frames = r.choice([176, 320, 418, 720, 1280]), r.choice([144, 240, 272, 356, 480, 576]), "null", r.choice([5, 10, 20])
        source = ["-ss", "%.2f" % r.uniform(5, 550), "-i", r.choice(films)]
        # With 16 references x264 finds no level for these sizes with fields, and writes 6.2.
        line += ":level=5.2"
    line += ":dump-yuv=" + path + ".kept"
    vf = "scale=%d:%d,%s" % (w, h, more)
    if fields:
        # Films also as they are: then only some parts of the picture are divided into fields.
        if source[0] == "-f" or k % 4 == 1:
            vf += ",tinterlace=interleave_%s" % ("top" if fields == "tff" else "bottom")
        vf += ",setfield=" + fields
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y"] + source + ["-map", "0:v:0", "-vf", vf, "-frames:v", str(frames), "-pix_fmt", FORMATS[form], "-c:v", "libx264"]
    if fields:
        cmd += ["-flags", "+ilme+ildct"]
    p = subprocess.run(cmd + ["-x264-params", line, path], capture_output=True, text=True)
    return "%dx%d" % (w, h), line[:line.rindex(":")], p.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0, p.stderr.strip()[-150:]


def digest(cmd):
    p = subprocess.run(cmd, capture_output=True)
    return hashlib.sha256(p.stdout).hexdigest(), len(p.stdout), p.stderr.decode(errors="replace").strip()[-150:]


def one(job):
    tool, form, k, work, constrained, films = job
    path = os.path.join(work, "%s-%d.h264" % (form, k))
    size, line, made, said = make(form, k, path, constrained, films)
    if not made:
        return [form, k, size, line, "not made", said]
    with open(path + ".kept", "rb") as f:
        kept = f.read()
    want = hashlib.sha256(kept).hexdigest(), len(kept)
    other = digest(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-fps_mode", "passthrough", "-pix_fmt", FORMATS[form], "-f", "rawvideo", "-"])
    free = "constrained-intra" in line and form[:3] in ("tff", "bff")
    verdict = "equal"
    if other[2]:
        verdict = "equal, ffmpeg complains" if free else "ffmpeg: " + other[2]
    elif other[0] != want[0]:
        verdict = "equal, ffmpeg differs" if free else "DIFFERENT: ffmpeg from x264"
    for t in (1, 2, 4, 8):
        got = digest([tool, "decode", path, "--threads", str(t), "-o", "-"])
        if got[0] != want[0]:
            verdict = "DIFFERENT with %d threads: %d bytes instead of %d; %s; %s" % (t, got[1], want[1], got[2], other[2])
            break
    os.remove(path + ".kept")
    if not verdict.startswith("DIFFERENT"):
        os.remove(path)
    return [form, k, size, line, verdict, ""]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("tool")
    a.add_argument("out")
    a.add_argument("--each", type=int, default=60)
    a.add_argument("--first", type=int, default=0)
    a.add_argument("--forms", default=",".join(FORMATS))
    a.add_argument("--constrained", action="store_true")
    a.add_argument("--film", action="append", default=[])
    a.add_argument("--work", default="/dev/shm/bbh264-forms")
    a = a.parse_args()
    os.makedirs(a.work, exist_ok=True)
    jobs = [(a.tool, f, k, a.work, a.constrained, a.film) for k in range(a.first, a.first + a.each) for f in a.forms.split(",")]
    tally = {}
    with open(a.out, "w") as out, concurrent.futures.ThreadPoolExecutor(4) as pool:
        out.write("form\tnumber\tsize\tsettings\tresult\tmessage\n")
        for r in pool.map(one, jobs):
            word = " ".join(r[4].split())
            out.write("\t".join(str(x) for x in r[:4]) + "\t" + word + "\t" + " ".join(r[5].split()) + "\n")
            key = r[0], word.split(":")[0].split(" with")[0]
            tally[key] = tally.get(key, 0) + 1
            if not word.startswith("equal"):
                print(*r[:3], word[:300], r[5][:200], flush=True)
    for k in sorted(tally):
        print(*k, tally[k])


main()
