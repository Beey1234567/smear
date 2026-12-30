#!/usr/bin/env python3
"""Runs bbh264 over the JVT conformance suite and compares with the reference pictures.

    python3 -I conformance.py BBH264 DIRECTORY > results.tsv

DIRECTORY holds the zip files of https://www.itu.int/wftp3/av-arch/jvt-site/draft_conformance/ in any folders.
One line for each stream. "verdict" is one of
    equal         every picture is that of a reference file, bit for bit
    equal start   so are all pictures of the stream, but the reference file has more
    refused       with the message
    as ffmpeg     the archive has no pictures to compare with, and they equal ffmpeg's
    DIFFERENT     anything else
"forms" is what the stream has besides frames with 8 bits in 4:2:0. Every stream is decoded with one thread too, which has to give the same.
"reasons" is what this script itself finds in the headers that bbh264 does not claim to decode. A line is right when a
stream without reasons is equal and one with reasons is refused; "right" says so. "ffmpeg" says whether ffmpeg gives
the reference pictures.
"""
import concurrent.futures
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile

STREAMS = (".264", ".264patched", ".h264", ".26l", ".avc", ".jsv", ".jvt", ".bit", ".bits", ".bs", ".mvc")
PICTURES = (".yuv", ".qcif", ".cif")
HIGH = (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135)


class Bits:
    def __init__(self, unit):
        self.d = re.sub(b"\0\0\3", b"\0\0", unit)
        self.at = 8

    def u(self, n):
        x = 0
        for _ in range(n):
            byte = self.d[self.at >> 3] if self.at >> 3 < len(self.d) else 0
            x = x * 2 + (byte >> (7 - self.at % 8) & 1)
            self.at += 1
        return x

    def ue(self):
        n = 0
        while self.u(1) == 0:
            n += 1
            if n > 32:
                raise ValueError("no number")
        return (1 << n) - 1 + self.u(n)

    def se(self):
        k = self.ue()
        return (k + 1) // 2 if k % 2 else -(k // 2)


def sequence(b):
    profile, _, level = b.u(8), b.u(8), b.u(8)
    s = {"id": b.ue(), "chroma": 1, "depth": 8, "bypass": 0, "level": level}
    if profile in HIGH:
        s["chroma"] = b.ue()
        if s["chroma"] == 3:
            b.u(1)
        s["depth"] = 8 + max(b.ue(), b.ue())
        s["bypass"] = b.u(1)
        if b.u(1):
            for i in range(12 if s["chroma"] == 3 else 8):
                if b.u(1):
                    last = step = 8
                    for _ in range(16 if i < 6 else 64):
                        if step:
                            step = (last + b.se()) % 256
                        last = step or last
    s["num_bits"] = b.ue() + 4
    kind = b.ue()
    if kind == 0:
        b.ue()
    elif kind == 1:
        b.u(1), b.se(), b.se()
        for _ in range(b.ue()):
            b.se()
    b.ue(), b.u(1), b.ue(), b.ue()
    s["frames"] = b.u(1)
    s["mbaff"] = 0 if s["frames"] else b.u(1)
    return s


def reasons(path, forms):
    """What a stream has that bbh264 does not claim to decode. Adds to `forms` what it has of the forms that not every decoder knows."""
    d = open(path, "rb").read()
    marks = [m.start() for m in re.finditer(b"\0\0\1", d)] + [len(d)]
    found, sequences, pictures = set(), {}, {}
    last = None
    for a, e in zip(marks, marks[1:]):
        unit = d[a + 3:min(e, a + 4000)]
        if not unit:
            continue
        kind = unit[0] & 31
        b = Bits(unit)
        if kind == 7:
            s = sequence(b)
            sequences[s["id"]] = s
        elif kind == 8:
            i, q = b.ue(), b.ue()
            b.u(2)
            pictures[i] = (q, b.ue())
        elif kind in (2, 3, 4):
            found.add("data partitioning")
        elif kind in (1, 5):
            first, slice_kind, p = b.ue(), b.ue() % 5, b.ue()
            q, groups = pictures.get(p, (0, 0))
            s = sequences.get(q)
            if not s:
                continue
            if slice_kind > 2:
                found.add("SP or SI slices")
            if groups:
                found.add("slice groups")
            if s["chroma"] > 1:
                (forms if s["chroma"] == 2 else found).add("4:2:2" if s["chroma"] == 2 else "4:4:4")
            if s["depth"] > 8:
                (forms if s["depth"] <= 10 else found).add("%d bit" % s["depth"])
            if s["bypass"]:
                found.add("lossless")
            if s["chroma"] == 3:
                continue
            num = b.u(s["num_bits"])
            field = 0
            if not s["frames"]:
                field = b.u(1)
                if field:
                    field += b.u(1)
                    forms.add("fields")
                elif s["mbaff"]:
                    forms.add("mbaff")
            if last and last[1:] == (num, p, kind, field) and 0 < first < last[0]:
                found.add("arbitrary slice order")
            last = (first, num, p, kind, field)
    return found


def digest(cmd):
    """The hash and size of what a command writes, the hashes of its beginnings by size, its status and its message."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    h, n = hashlib.sha256(), 0
    while b := p.stdout.read(1 << 20):
        h.update(b)
        n += len(b)
    err = p.stderr.read().decode(errors="replace").strip()
    return h.hexdigest(), n, p.wait(), err


def file_digest(path, most=None):
    h, left = hashlib.sha256(), os.path.getsize(path) if most is None else most
    with open(path, "rb") as f:
        while left and (b := f.read(min(1 << 20, left))):
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def archive(tool, z):
    suite, name = os.path.basename(os.path.dirname(z)), os.path.basename(z)
    out = []
    with tempfile.TemporaryDirectory() as t:
        try:
            with zipfile.ZipFile(z) as a:
                a.extractall(t)
                for inner in [f for f in a.namelist() if f.lower().endswith(".zip")]:
                    with zipfile.ZipFile(os.path.join(t, inner)) as b:
                        b.extractall(t)
        except Exception as e:
            return [[suite, name, "", "", "", "", "unreadable", str(e)[:80], "", "", "", "no"]]
        files = [os.path.join(d, f) for d, _, fs in os.walk(t) for f in fs if not f.startswith("._")]
        yuvs = {f: (file_digest(f), os.path.getsize(f)) for f in files if f.lower().endswith(PICTURES)}
        for s in sorted(f for f in files if f.lower().endswith(STREAMS)):
            q = subprocess.run(["ffprobe", "-v", "quiet", "-select_streams", "v:0", "-show_entries", "stream=profile,pix_fmt,width,height", "-of", "default=nw=1", s], capture_output=True, text=True).stdout
            q = dict(l.split("=", 1) for l in q.splitlines() if "=" in l)
            forms = set()
            why = reasons(s, forms)
            got, size, status, said = digest([tool, "decode", s, "-o", "-"])
            alone = digest([tool, "decode", s, "--threads", "1", "-o", "-"])
            form = q.get("pix_fmt", "yuv420p")
            form = {"gray": "yuv420p", "gray10le": "yuv420p10le"}.get(form, form)
            ff, ffsize, _, _ = digest(["ffmpeg", "-v", "quiet", "-i", s, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", form, "-"])
            frame = int(int(q.get("width", 0) or 0) * int(q.get("height", 0) or 0) * (2 if "422" in form else 1.5) * (2 if form.endswith("le") else 1))
            count = size // frame if frame else 0
            detail = "%d pictures" % count
            if (got, size, status, said) != alone:
                verdict = "DIFFERENT"
                detail += ", another result with one thread"
            elif status:
                verdict, detail = "refused", ("after %d pictures: " % count if size else "") + " ".join(said.split())[:200]
            elif any(h == got for h, _ in yuvs.values()):
                verdict = "equal"
            elif not yuvs:
                verdict = "as ffmpeg" if ff == got and size else "DIFFERENT"
            elif size and any(n > size and file_digest(f, size) == got for f, (_, n) in yuvs.items()):
                verdict = "equal start"
                detail += " of %s" % "/".join(str(n // frame) for _, n in yuvs.values())
            else:
                verdict = "DIFFERENT"
                detail += ", %d bytes, reference %s" % (size, ",".join(str(n) for _, n in yuvs.values()))
            fits = "same" if any(h == ff for h, _ in yuvs.values()) else "as bbh264" if ff == got and size else "other"
            right = verdict == "refused" if why else verdict in ("equal", "equal start", "as ffmpeg")
            out.append([suite, name, os.path.basename(s), q.get("profile", ""), q.get("pix_fmt", ""), "%sx%s" % (q.get("width", ""), q.get("height", "")), verdict, detail, ", ".join(sorted(forms)), ", ".join(sorted(why)), fits, "yes" if right else "NO"])
        return out or [[suite, name, "", "", "", "", "no stream", " ".join(os.path.basename(f) for f in files)[:200], "", "", "", "no"]]


def main():
    tool, top = sys.argv[1], sys.argv[2]
    zips = sorted(os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs if f.lower().endswith(".zip"))
    print("suite\tarchive\tstream\tprofile\tformat\tsize\tverdict\tdetail\tforms\treasons\tffmpeg\tright")
    tally = {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for lines in pool.map(lambda z: archive(tool, z), zips):
            for l in lines:
                tally[l[6], l[11]] = tally.get((l[6], l[11]), 0) + 1
                print(*l, sep="\t", flush=True)
    for (verdict, right), n in sorted(tally.items()):
        print("%s: %d, right: %s" % (verdict, n, right), file=sys.stderr)


main()
