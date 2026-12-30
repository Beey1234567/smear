"""Checks recordings of a live stream against the file that was sent.

Usage: check_live.py SOURCE.mp4 RECORDING...
Every picture of a recording is decoded and every sound frame taken out as it is. Both must be a stretch of the source
without a gap and without anything twice, in the same order, and the time of each must be that of the source plus one
number that is the same for picture and sound. Prints one line for each recording; exit status 1 if one is wrong.
The hashes of the source are kept in SOURCE.mp4.frames for the next time.
"""
import concurrent.futures
import os
import subprocess
import sys
from fractions import Fraction


def framemd5(path, kind):
    args = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-copyts", "-i", path]
    args += ["-map", "0:v:0", "-fps_mode", "passthrough", "-enc_time_base", "1:90000"] if kind == "v" else ["-map", "0:a:0", "-c", "copy"]
    if kind == "a" and not path.endswith(".mp4"):
        args += ["-bsf:a", "aac_adtstoasc"]
    r = subprocess.run(args + ["-f", "framemd5", "-"], capture_output=True, text=True)
    return r.stdout, r.stderr.strip()[:200]


def frames(path, kind, keep=False):
    """(time, hash) of each picture, or of each raw AAC frame."""
    store = f"{path}.frames.{kind}"
    if keep and os.path.exists(store) and os.path.getmtime(store) > os.path.getmtime(path):
        text, message = open(store).read(), ""
    else:
        text, message = framemd5(path, kind)
        if keep:
            open(store, "w").write(text)
    base, out = None, []
    for line in text.splitlines():
        if line.startswith("#tb 0:"):
            base = Fraction(line.split(":")[1].strip())
        elif line and line[0] != "#":
            p = [x.strip() for x in line.split(",")]
            out.append((int(p[2]) * base, p[5]))
    return out, message


def runs(source, found):
    """Splits what was found into stretches of the source: (first number, count), and the shifts of time."""
    where = {}
    for i, (_, h) in enumerate(source):
        where.setdefault(h, []).append(i)
    out, shifts, unknown, last = [], [], 0, None
    for t, h in found:
        places = where.get(h)
        if not places:
            unknown += 1
            continue
        i = last + 1 if last is not None and last + 1 in places else places[0]
        if last is not None and i == last + 1:
            out[-1][1] += 1
        else:
            out.append([i, 1])
        last = i
        shifts.append(t - source[i][0])
    return out, shifts, unknown


def main():
    paths = sys.argv[1:]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = {(p, k): pool.submit(frames, p, k, p == paths[0]) for p in paths for k in "va"}
    bad = False
    for p in paths[1:]:
        line, middles, good = [], [], True
        for k in "va":
            found, message = jobs[p, k].result()
            r, shifts, unknown = runs(jobs[paths[0], k].result()[0], found)
            if not shifts:
                line.append(f"{k}: nothing found {message}")
                good = False
                continue
            spread = float(max(shifts) - min(shifts)) * 1000
            middles.append(float(shifts[0]) * 1000)
            line.append(f"{'pictures' if k == 'v' else 'sound frames'} {len(found)} from {r[0][0]} in {len(r)} stretch(es), unknown {unknown}, times spread {spread:.2f} ms")
            if len(r) != 1 or spread > 1.1 or unknown > 0:
                good = False
                line.append(f"stretches {r[:6]}")
        if len(middles) == 2:
            line.append(f"sound against picture {middles[1] - middles[0]:+.2f} ms")
            good = good and abs(middles[1] - middles[0]) < 21.4
        bad |= not good
        print("right" if good else "WRONG", p, "; ".join(line), flush=True)
    sys.exit(bad)


main()
