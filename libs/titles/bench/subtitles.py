"""Compares which title is seen on which picture, and its lines, with ffmpeg's filter subtitles (libass).
python3 subtitles.py BBTITLES DIR [NAME...]
DIR holds subtitle files in UTF-8 and may hold a file LIST with lines: name, pictures per second, font file, options.
ffmpeg does not move pairs of letters together in subtitles, so --no-kerning is given; it changes no line ends. ffmpeg's outline is
about 1.2 times as wide as its style says; that is most of what remains as a difference of samples.
If the text of a title stands on the line of its times, ffmpeg loses it; its copy of the file is repaired, and that is told.
Both programs draw on the same gray pictures of 768x432, with the same font. A run is a stretch of equal pictures. All runs
must begin at the same pictures, and in each the text must have the same borders within TOLERANCE pixels, and nearly the same samples, slightly blurred, after moving one text over the other by less than that, in steps of a quarter pixel."""
import os, re, shutil, subprocess, sys, tempfile, threading
from multiprocessing import Pool
import numpy as np

W, H, TOLERANCE, LIMIT = 768, 432, 3, 0.25
FAULTS = int(os.environ.get("FAULTS", "6"))
F = "/usr/share/fonts/truetype/"
SIZE = W * H * 3 // 2


def last_time(path):
    best = 0
    b = open(path, "rb").read()
    for l in b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8").splitlines():
        if "-->" in l:
            try:
                p = l.split("-->")[1].split()[0].replace(",", ".").split(":")
                best = max(best, sum(float(x) * 60 ** i for i, x in enumerate(reversed(p))))
            except (ValueError, IndexError):
                pass
    return best


def runs(cmd, count):
    """Feeds `count` gray pictures; returns [first picture, luma] for each stretch of equal pictures."""
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    gray = bytes([128]) * SIZE

    def feed():
        try:
            for _ in range(count):
                p.stdin.write(gray)
            p.stdin.close()
        except BrokenPipeError:
            pass
    t = threading.Thread(target=feed)
    t.start()
    got, n, last = [], 0, None
    while True:
        b = p.stdout.read(SIZE)
        if len(b) < SIZE:
            break
        if b != last:
            got.append((n, np.frombuffer(b, np.uint8, W * H).reshape(H, W).astype(int)))
            last = b
        n += 1
    said = p.stderr.read().decode(errors="replace")
    t.join()
    if p.wait() or n != count:
        return None, f"exit {p.returncode}, {n} of {count} pictures: {said.strip()[-300:]}"
    return got, said


def shifted(a, x, axis):
    """Moves a picture by part of a pixel."""
    n = int(np.floor(x))
    p = np.roll(a, n, axis)
    return p if x == n else p * (1 - x + n) + np.roll(p, 1, axis) * (x - n)


def soft(a):
    """Each sample as the mean of 3 x 3, so that a text that lies half a pixel off is still the same text."""
    a = a.astype(float)
    a = a + np.roll(a, 1, 0) + np.roll(a, -1, 0)
    return (a + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 9


def border(a):
    """Upper, lower, left and right border of what differs from the gray."""
    ink = np.abs(a) > 24
    r, c = np.nonzero(ink.any(1))[0], np.nonzero(ink.any(0))[0]
    return (r[0], r[-1], c[0], c[-1]) if len(r) else None


def differ(a, b):
    """Nothing, or what is different; and the part of the samples that does not agree."""
    p, q = border(a - 128), border(b - 128)
    if p is None or q is None:
        return ("" if p == q else "a title in one of the two only"), 0
    if any(abs(x - y) > TOLERANCE for x, y in zip(p, q)):
        return f"the text lies at {p}, not {q}", 1
    y0, y1, x0, x1 = min(p[0], q[0]), max(p[1], q[1]), min(p[2], q[2]), max(p[3], q[3])
    a, b = (soft(np.pad(v[y0:y1 + 1, x0:x1 + 1] - 128, 6)) for v in (a, b))
    whole = np.abs(a).sum() + np.abs(b).sum()
    part, dy, dx = min((np.abs(a - shifted(shifted(b, y, 0), x, 1)).sum() / whole, y, x) for y in range(-2, 3) for x in range(-2, 3))
    part = min(np.abs(a - shifted(shifted(b, dy + y / 4, 0), dx + x / 4, 1)).sum() / whole for y in range(-3, 4) for x in range(-3, 4))
    return f"samples differ by {part:.2f}" if part > LIMIT else "", part


def check(job):
    tool, folder, name, fps, fonts, options = job
    path = f"{folder}/{name}"
    n, d = (int(x) for x in (fps + "/1").split("/")[:2])
    count = int(last_time(path) * n / d) + n // d + 2
    with tempfile.TemporaryDirectory() as t:
        for f in fonts:
            shutil.copy(F + f, t)
        copy = f"{t}/x{os.path.splitext(name)[1]}"
        b = open(path, "rb").read()
        with open(copy, "wb") as f:  # ffmpeg's filter does not take UTF-16
            b = b.decode("utf-16").encode() if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b
            b, glued = re.subn(rb"(-->[ \t]*[0-9:]+[,.]\d{3})([^\s\d])", rb"\1\n\2", b)
            f.write(b)
        family = subprocess.run(["fc-scan", "-f", "%{family[0]}\n", F + fonts[0]], capture_output=True, text=True).stdout.split("\n")[0]
        style = f"FontName={family}" + ",Bold=1" * ("Bold" in fonts[0]) + ",Italic=1" * ("Italic" in fonts[0])
        mine, e1 = runs([tool, "--size", f"{W}x{H}", "--fps", fps, "--subs", path] + sum((["--font", F + f] for f in fonts), []) + options + ["--no-kerning", "-", "-o", "-"], count)
        his, e2 = runs(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", fps, "-i", "-", "-vf", f"subtitles={copy}:fontsdir={t}:force_style='{style}'", "-f", "rawvideo", "-"], count)
    if mine is None or his is None:
        return name, False, f"bbtitles: {e1 if mine is None else 'fine'}; ffmpeg: {e2 if his is None else 'fine'}", 0, 0, 0
    note = f"({glued} titles repaired for ffmpeg) " if glued else ""
    a, b = {x: y for x, y in mine}, {x: y for x, y in his}
    faults = [f"picture {k}: only in {'bbtitles' if k in a else 'ffmpeg'}" for k in sorted(set(a) ^ set(b))]
    parts = [0]
    for k in sorted(set(a) & set(b)):
        e, part = differ(a[k], b[k])
        parts.append(part)
        if e:
            faults.append(f"picture {k}: {e}")
    return name, not faults, note + "; ".join(faults[:FAULTS]) + (f" and {len(faults) - FAULTS} more" if len(faults) > FAULTS else ""), count, len(b), max(parts)


def jobs(tool, folder, names):
    r = []
    for l in open(f"{folder}/LIST"):
        p = l.split()
        if p and (not names or p[0] in names):
            r.append((tool, folder, p[0], p[1], p[2].split(","), p[3:]))
    return r


def main():
    todo = jobs(os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:])
    good = pictures = changes = 0
    with Pool(3) as p:
        for name, ok, why, n, k, most in p.imap(check, todo):
            good += ok
            pictures += n
            changes += k
            print(f"{'same ' if ok else 'WRONG'} {name}: {n} pictures, {k} stretches, furthest {most:.2f} {why}", flush=True)
    print(f"{good} of {len(todo)} files the same, {pictures} pictures, {changes} stretches")


if __name__ == "__main__":
    main()
