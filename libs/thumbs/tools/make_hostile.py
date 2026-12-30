#!/usr/bin/env python3
"""Makes films that ask for much memory or time, all allowed by the syntax, and runs bbthumbs on them.

    python3 -I make_hostile.py BBTHUMBS DIR [NAME...]

With names only those films are tried. Memory is told by /usr/bin/time, because a child of this script would count the script's own.
"""
import os
import struct
import subprocess
import sys
import time

tool, top, only = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(top, exist_ok=True)


def atom(kind, *body):
    b = b"".join(body)
    return struct.pack(">I4s", 8 + len(b), kind) + b


def n(*xs):
    return struct.pack(">%dI" % len(xs), *[x & 0xFFFFFFFF for x in xs])


def settings(path):
    """The avc1 entry of a film that x264 made."""
    d = open(path, "rb").read()
    i = d.index(b"avc1", d.index(b"stsd")) - 4
    return d[i:i + struct.unpack(">I", d[i:i + 4])[0]]


def film(name, entry, stts, stsz, stsc, stco, stss=None, edits=b"", mdat=b"\0" * 64, scale=1000):
    head = atom(b"ftyp", b"isom", n(0))
    table = atom(b"stbl", atom(b"stsd", n(0, 1), entry), atom(b"stts", stts), atom(b"stsc", stsc), atom(b"stsz", stsz), atom(b"stco", stco), *([atom(b"stss", stss)] if stss is not None else []))
    mdia = atom(b"mdia", atom(b"mdhd", n(0, 0, 0, scale, 1000, 0)), atom(b"hdlr", n(0, 0), b"vide", n(0, 0, 0, 0)), atom(b"minf", table))
    trak = atom(b"trak", atom(b"tkhd", n(0, 0, 0, 1, 0, 1000, 0, 0, 0, 0, 65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30, 0, 0)), edits and atom(b"edts", atom(b"elst", edits)), mdia)
    with open(os.path.join(top, name), "wb") as f:
        f.write(head + atom(b"mdat", mdat) + atom(b"moov", atom(b"mvhd", n(0, 0, 0, 1000, 1000)), trak))


def main():
    small, large = os.path.join(top, "small.mp4"), os.path.join(top, "large.mp4")
    for path, size in ((small, "64x64"), (large, "4096x2304")):
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "testsrc2=s=%s:d=0.2" % size, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path], check=True)
    e = settings(small)
    many = 12_000_000
    # Every packet has one byte and is a key frame; one chunk holds them all.
    film("many_keys.mp4", e, n(0, 1, many, 1), n(0, 1, many), n(0, 1, 1, many, 1), n(0, 1, 24), mdat=b"\0" * many)
    film("many_packets.mp4", e, n(0, 1, 400_000_000 // 8, 1), n(0, 1, 400_000_000 // 8), n(0, 1, 1, 400_000_000 // 8, 1), n(0, 1, 24), stss=n(0, 1, 1), mdat=b"\0" * (400_000_000 // 8))
    count = 100_000
    film("edits.mp4", e, n(0, 1, count, 1), n(0, 1, count), n(0, 1, 1, count, 1), n(0, 1, 24), edits=n(0, 90_000) + n(1, 5, 65536) * 90_000, mdat=b"\0" * count)
    film("edits_few.mp4", e, n(0, 1, count, 1), n(0, 1, count), n(0, 1, 1, count, 1), n(0, 1, 24), stss=n(0, 1, 1), edits=n(0, 4_900) + n(1, 5, 65536) * 4_900, mdat=b"\0" * count)
    # Packets that lie over each other: each is most of the file.
    film("overlap.mp4", e, n(0, 1, 5000, 1), n(0, 0, 5000) + n(*[30_000_000] * 5000), n(0, 1, 1, 1, 1), n(0, 5000) + n(*[24] * 5000), mdat=b"\0" * 30_000_000)
    film("units.mp4", e, n(0, 1, 40, 1), n(0, 0, 40) + n(*[20_000_000] * 40), n(0, 1, 1, 1, 1), n(0, 40) + n(*[24] * 40), mdat=(b"\0\0\0\1\x09" * 4_000_000))
    film("not_keys.mp4", e, n(0, 1, 200_000, 1), n(0, 5, 200_000), n(0, 1, 1, 200_000, 1), n(0, 1, 24), mdat=b"\0\0\0\1\x41" * 200_000)
    film("huge_times.mp4", e, n(0, 1, 50, 0xFFFFFFFF), n(0, 1, 50), n(0, 1, 1, 50, 1), n(0, 1, 24), scale=0xFFFFFFFF)
    film("end_of_time.mp4", e, n(0, 1, 50, 0xFFFFFFFF), n(0, 1, 50), n(0, 1, 1, 50, 1), n(0, 1, 24), scale=1)
    worst = 0
    for name in sorted(os.listdir(top)):
        if not name.endswith(".mp4") or only and name[:-4] not in only:
            continue
        for more in ([], ["--exact"], ["--every", "0.000001"], ["--width", "0"]):
            start = time.time()
            p = subprocess.Popen(["/usr/bin/time", "-q", "-f", "%M", "-o", "/dev/shm/hostile", tool, os.path.join(top, name), *more, "-o", "/dev/shm/hostile%d.png"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            why = p.stderr.read().decode().strip()
            status = p.wait()
            took = time.time() - start
            worst = max(worst, took)
            print("%-18s %-18s %5.2f s %5d MB  status %s  %s" % (name, " ".join(more), took, int(open("/dev/shm/hostile").read()) // 1024, status, why[:150]), flush=True)
            if status not in (0, 1):
                print("  THIS IS A FAULT")
    print("slowest %.2f s" % worst)
    for f in os.listdir("/dev/shm"):
        if f.startswith("hostile"):
            os.remove("/dev/shm/" + f)


main()
