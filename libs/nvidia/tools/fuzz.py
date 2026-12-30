#!/usr/bin/env python3
"""Damaged files through bbnvidia with the stand-in driver, for some minutes.

    python3 -I fuzz.py BBNVIDIA MINUTES FOLDER SEED_FILE...

Bytes are changed, removed, doubled or set to values that are often trouble, in the headers and in the video. Every run has to end within 30
seconds with status 0 or 1; status 1 needs a message and no new file. Files that do something else are kept in FOLDER.
"""
import os
import random
import subprocess
import sys
import threading
import time

tool, minutes, folder, seeds = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4:]
os.makedirs(folder, exist_ok=True)
end = time.time() + 60 * minutes
files = [(s, open(s, "rb").read()) for s in seeds]
count, said, bad = {}, {}, []
lock = threading.Lock()


def damage(r, b):
    b = bytearray(b)
    moov = b.find(b"moov")
    for _ in range(r.choice((1, 1, 2, 4, 16))):
        at = r.randrange(moov, len(b)) if moov > 0 and r.random() < 0.7 else r.randrange(len(b))
        kind = r.randrange(6)
        if kind == 0:
            b[at] ^= 1 << r.randrange(8)
        elif kind == 1:
            b[at] = r.randrange(256)
        elif kind == 2:
            b[at:at + 4] = r.choice((b"\0\0\0\0", b"\xff\xff\xff\xff", b"\x7f\xff\xff\xff", b"\0\0\0\1", b"\x80\0\0\0"))
        elif kind == 3:
            del b[at:at + r.randrange(1, 64)]
        elif kind == 4:
            b[at:at] = b[at:at + r.randrange(1, 64)]
        elif r.random() < 0.2:
            del b[at:]
        moov = b.find(b"moov")
        if len(b) < 100:
            break
    return bytes(b)


def work(number):
    r = random.Random(number)
    i = 0
    while time.time() < end:
        i += 1
        name, data = r.choice(files)
        path, out = os.path.join(folder, "in-%d.mp4" % number), os.path.join(folder, "out-%d.mp4" % number)
        with open(path, "wb") as f:
            f.write(damage(r, data))
        if os.path.exists(out):
            os.remove(out)
        job = ["sdr", "--size", "160x90"] if "hdr" in name else ["denoise", "--patch", "3", "--range", "3"]
        try:
            p = subprocess.run([tool] + job + ["--parts", str(r.choice((1, 2, 3))), path, out], capture_output=True, timeout=30)
            status, text = p.returncode, p.stderr.decode(errors="replace").strip().split("\n")[-1]
        except subprocess.TimeoutExpired:
            status, text = "too long", ""
        good = (status == 0 and os.path.exists(out)) or (status == 1 and text.startswith("bbnvidia: ") and not os.path.exists(out))
        with lock:
            count[status] = count.get(status, 0) + 1
            short = "".join(c for c in text if not c.isdigit())[:90]
            said[short] = said.get(short, 0) + 1
            if not good:
                kept = "bad-%d-%d.mp4" % (number, i)
                os.replace(path, os.path.join(folder, kept))
                bad.append((kept, status, text))
                print("BAD", kept, job, status, text[-200:], flush=True)


threads = [threading.Thread(target=work, args=(n,)) for n in range(1, 1 + max(1, (os.cpu_count() or 2) - 1))]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("%d files in %g minutes, status %s, %d bad" % (sum(count.values()), minutes, count, len(bad)))
for text, n in sorted(said.items(), key=lambda x: -x[1])[:40]:
    print("%6d  %s" % (n, text))
raise SystemExit(bool(bad))
