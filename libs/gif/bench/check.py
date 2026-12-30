"""Reads GIFs back with ffmpeg and with Pillow and compares frames, count and timing; then tries odd inputs.

check.py BBGIF MEDIA_DIR"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageSequence

BB, MEDIA = os.path.abspath(sys.argv[1]), sys.argv[2]
TMP = tempfile.mkdtemp()
OUT = TMP + "/o.gif"
bad = 0


def due(i, rate, per):
    return (i * 100 * per * 2 + rate) // (rate * 2)


def say(ok, what):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", what, flush=True)


def by_ffmpeg(path, w, h):
    """Frames as shown, and the time each starts in hundredths of a second."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                         check=True, stdout=subprocess.PIPE).stdout
    t = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "frame=pts,duration", "-of", "csv=p=0", path],
                       check=True, stdout=subprocess.PIPE, text=True).stdout.split()
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 4), [tuple(int(v) for v in x.split(",")[:2]) for x in t]


def by_pillow(path):
    im = Image.open(path)
    frames, waits = [], []
    for f in ImageSequence.Iterator(im):
        frames.append(np.asarray(f.convert("RGBA")))
        waits.append(f.info["duration"])
    return np.stack(frames), waits, im.info.get("loop")


def read_back(what, w, h, n, rate, per, loop=0):
    a, times = by_ffmpeg(OUT, w, h)
    b, waits, got_loop = by_pillow(OUT)
    want = [due(i, rate, per) for i in range(n + 1)]
    say(len(a) == n and len(b) == n, f"{what}: {n} frames, ffmpeg {len(a)}, Pillow {len(b)}")
    say(a.shape == b.shape and np.array_equal(a, b), f"{what}: both readers show the same pixels")
    say(bool((a[..., 3] == 255).all()), f"{what}: no pixel is transparent")
    say([t[0] for t in times] == want[:n] and times[-1][1] == want[n] - want[n - 1], f"{what}: start times in ffmpeg")
    say(waits == [(want[i + 1] - want[i]) * 10 for i in range(n)], f"{what}: durations in Pillow")
    say(got_loop == loop, f"{what}: loop {got_loop}")
    return a[..., :3]


def make(*args, data=None, ok=True):
    r = subprocess.run([BB, "make", *map(str, args), "-o", OUT], input=data, stderr=subprocess.PIPE)
    if ok and r.returncode:
        say(False, f"{args}: exit {r.returncode} {r.stderr.decode()}")
    return r


for clip in sorted(f[:-4] for f in os.listdir(MEDIA) if f.endswith(".rgb")):
    for dither in ["none", "ordered", "diffusion"]:
        for table in ["clip", "frame"]:
            make("--size", "640x360", "--fps", 12, "--in", f"{MEDIA}/{clip}.rgb", "--dither", dither, "--table", table)
            read_back(f"{clip} {dither} {table}", 640, 360, 144, 12, 1)

rng = np.random.default_rng(1)
for w, h, n, rate, per in [(1, 1, 1, 12, 1), (1, 1, 5, 25, 1), (3, 2, 7, 30000, 1001), (641, 3, 5, 24, 1), (2, 777, 70, 100, 1), (257, 131, 35, 15, 1), (5, 5, 3, 1, 100)]:
    noise = rng.integers(0, 256, (n, h, w, 3), np.uint8)
    for dither in ["none", "ordered", "diffusion"]:
        make("--size", f"{w}x{h}", "--fps", f"{rate}/{per}", "--dither", dither, data=noise.tobytes())
        got = read_back(f"noise {w}x{h} {n} frames {rate}/{per} {dither}", w, h, n, rate, per)
        if len(np.unique(noise.reshape(-1, 3), axis=0)) <= 255:
            say(np.array_equal(got, noise), "few colours are exact")

white = np.full((4, 20, 30, 3), 255, np.uint8)
white[2, 5:9, 5:9] = (255, 0, 0)
make("--size", "30x20", "--fps", 10, "--loop", 3, data=white.tobytes())
say(np.array_equal(read_back("white", 30, 20, 4, 10, 1, 3), white), "white: exact")
make("--size", "30x20", "--fps", 10, "--loop", "no", data=white.tobytes())
read_back("plays once", 30, 20, 4, 10, 1, None)

close = np.array([[100 + i % 4, 100 + i // 4 % 4, 100 + i // 16] for i in range(255)], np.uint8)[rng.integers(0, 255, (9, 40, 50))]
for dither in ["none", "ordered", "diffusion"]:
    for table in ["clip", "frame"]:
        make("--size", "50x40", "--fps", 10, "--dither", dither, "--table", table, data=close.tobytes())
        say(np.array_equal(read_back(f"255 close colours {dither} {table}", 50, 40, 9, 10, 1), close), "255 close colours: exact")

big = f"{MEDIA}/camera.rgb"
data = open(big, "rb").read()
same = {}
for name, args, inp in [("file", ["--in", big], None), ("stdin", [], data), ("stdin, 8 MB in memory", ["--memory", 8], data), ("stdin, nothing in memory", ["--memory", 0], data), ("one thread", ["--threads", 1], data), ("3 threads", ["--threads", 3], data)]:
    make("--size", "640x360", "--fps", 12, *args, data=inp)
    same[name] = open(OUT, "rb").read()
say(len(set(same.values())) == 1, "same bytes: " + ", ".join(same))

for what, args, inp in [("empty input", ["--size", "8x8", "--fps", 5], b""), ("half a frame", ["--size", "8x8", "--fps", 5], bytes(200)), ("half a frame, table per frame", ["--size", "8x8", "--fps", 5, "--table", "frame"], bytes(200)),
                        ("no size", ["--fps", 5], bytes(192)), ("101 fps", ["--size", "8x8", "--fps", 101], bytes(192)), ("size 0", ["--size", "0x8", "--fps", 5], b""), ("65536 wide", ["--size", "65536x1", "--fps", 5], b""), ("unknown option", ["--size", "8x8", "--fps", 5, "--frobnicate", 1], b""),
                        ("missing file", ["--size", "8x8", "--fps", 5, "--in", TMP + "/none"], None), ("empty file", ["--size", "8x8", "--fps", 5, "--in", "/dev/null"], None), ("same file", ["--size", "8x8", "--fps", 5, "--in", OUT], None)]:
    r = make(*args, data=inp, ok=False)
    say(r.returncode in (1, 2) and r.stderr.startswith(b"bbgif: "), f"refused: {what}: exit {r.returncode}, {r.stderr.decode().strip()[:90]}")
print("failures:", bad)
sys.exit(bad > 0)
