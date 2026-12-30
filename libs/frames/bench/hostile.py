"""Strange sizes, short and endless input, a full disk, missing folders, failing ffmpeg, and minutes of random pictures.
python3 hostile.py BBFRAMES MINUTES
Every file is read back with Pillow (its PNG reader is not FFmpeg's) and compared byte by byte. Needs sudo for the small
file system that fills up."""
import io, os, random, resource, shutil, signal, subprocess, sys, time
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
tool, minutes = os.path.abspath(sys.argv[1]), float(sys.argv[2])
D = "/dev/shm/frames_hostile"
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
BPP = {"rgb24": 3, "rgba": 4, "gray": 1}
MODE = {"rgb24": "RGB", "rgba": "RGBA", "gray": "L"}
failed = 0


def say(ok, what, more=""):
    global failed
    failed += not ok
    print(("ok    " if ok else "WRONG ") + what + (": " + more if more else ""), flush=True)


def run(args, data=None, **kw):
    r = subprocess.run([tool] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, **kw)
    return r.returncode, r.stderr.decode(errors="replace").strip()


def clean():
    for f in os.listdir(D):
        os.remove(D + "/" + f)


def same(w, h, f, data, level, threads=4):
    clean()
    size = w * h * BPP[f]
    code, said = run(["png", "--size", f"{w}x{h}", "--format", f, "--level", level, "--threads", str(threads), "-", "-o", D + "/%d.png"], data)
    n = len(data) // size
    if code or said or len(os.listdir(D)) != n:
        return f"exit {code}, {len(os.listdir(D))} of {n} files, said '{said}'"
    for i in range(n):
        im = Image.open(f"{D}/{i + 1}.png")
        if im.mode != MODE[f] or im.size != (w, h) or im.tobytes() != data[i * size:(i + 1) * size]:
            return f"picture {i + 1} differs"
    return ""


rng = np.random.default_rng(3)
wrong = []
for f in BPP:
    for level in ("fast", "small"):
        for w, h in [(1, 1), (1, 2), (2, 1), (1, 1000), (1000, 1), (3, 3), (7, 5), (17, 1), (31, 9), (33, 9), (127, 3), (641, 359), (1919, 1079), (1366, 768), (65535, 1), (1, 65535), (7680, 4320)]:
            size = w * h * BPP[f]
            n = 1 if size > 5000000 else 3
            for data in (rng.integers(0, 256, size * n, dtype=np.uint8).tobytes(), bytes(size * n), np.resize(np.arange(251, dtype=np.uint8), size * n).tobytes()):
                e = same(w, h, f, data, level)
                if e:
                    wrong.append((w, h, f, level, e))
say(not wrong, "17 sizes from 1x1 to 8K, 3 formats, 2 levels, 3 kinds of content", str(wrong[:5]) if wrong else "")

small = rng.integers(0, 256, 100 * 100 * 3, dtype=np.uint8).tobytes()
for name, data, want in [("no input", b"", 0), ("one byte", b"x", 0), ("a picture and a half", small + small[:15000], 1), ("one byte short", small * 3 + small[:-1], 3)]:
    clean()
    code, said = run(["png", "--size", "100x100", "-", "-o", D + "/%d.png"], data)
    files = sorted(os.listdir(D))
    say(code == 1 and said.startswith("bbframes: ") and all(x.endswith(".png") for x in files) and len(files) <= want, name, f"exit {code}, {len(files)} files, '{said}'")

for name, args in [("missing folder", ["png", "--size", "10x10", "-", "-o", D + "/none/%d.png"]), ("folder is a file", ["png", "--size", "10x10", "-", "-o", "/etc/passwd/%d.png"]),
                   ("folder not writable", ["png", "--size", "10x10", "-", "-o", "/proc/%d.png"]), ("missing video", ["png", D + "/none.mp4", "-o", D + "/%d.png"]),
                   ("not a video", ["png", "/etc/passwd", "-o", D + "/%d.png"]), ("missing raw file", ["png", "--size", "10x10", D + "/none.rgb", "-o", D + "/%d.png"]),
                   ("too large", ["png", "--size", "65535x65535", "-", "-o", D + "/%d.png"])]:
    clean()
    code, said = run(args, bytes(900))
    say(code == 1 and "bbframes: " in said and not os.listdir(D), name, f"exit {code}, '{said.splitlines()[-1]}'")
code, said = run(["png", "x.mp4", "-o", D + "/%d.png"], env={"PATH": "/nowhere"})
say(code == 1 and "not found" in said, "no ffmpeg", f"'{said}'")

# A video cut off in the middle, and an ffmpeg that dies half way.
clip = D + "_clip.mp4"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=8", "-pix_fmt", "yuv420p", "-movflags", "+faststart", clip], check=True)
whole = open(clip, "rb").read()
open(D + "_cut.mp4", "wb").write(whole[: len(whole) // 2])
clean()
code, said = run(["png", D + "_cut.mp4", "-o", D + "/%03d.png"])
bad = [x for x in os.listdir(D) if not x.endswith(".png")]
for x in os.listdir(D):
    Image.open(D + "/" + x).load()
say(not bad, "video cut off in the middle", f"exit {code}, {len(os.listdir(D))} whole files, last message '{said.splitlines()[-1] if said else ''}'")
os.makedirs(D + "_bin", exist_ok=True)
real = shutil.which("ffmpeg")
with open(D + "_bin/ffmpeg", "w") as f:
    f.write(f'#!/bin/bash\ncase "$*" in *pam*) exec {real} "$@";; esac\n{real} "$@" | head -c 20000000\necho "died" >&2\nexit 7\n')
os.chmod(D + "_bin/ffmpeg", 0o755)
clean()
code, said = run(["png", clip, "-o", D + "/%03d.png"], env={"PATH": D + "_bin:" + os.environ["PATH"]})
say(code == 1 and all(x.endswith(".png") for x in os.listdir(D)), "ffmpeg fails half way", f"exit {code}, {len(os.listdir(D))} files, '{said.splitlines()[-1]}'")

# A file system of 20 MB fills up.
full = D + "_full"
os.makedirs(full, exist_ok=True)
subprocess.run(["sudo", "mount", "-t", "tmpfs", "-o", "size=20m,mode=777", "tmpfs", full], check=True)
code, said = run(["png", "--size", "1000x1000", "-", "-o", full + "/%d.png"], rng.integers(0, 256, 90000000, dtype=np.uint8).tobytes())
left = os.listdir(full)
for x in left:
    Image.open(full + "/" + x).load()
say(code == 1 and "No space left" in said and all(x.endswith(".png") for x in left), "disk full", f"exit {code}, {len(left)} whole files, '{said}'")
subprocess.run(["sudo", "umount", full], check=True)


def endless(source, seconds):
    clean()
    a = subprocess.Popen(["cat", source], stdout=subprocess.PIPE)
    p = subprocess.Popen([tool, "png", "--size", "1920x1080", "-", "-o", D + "/%d.png"], stdin=a.stdout, stderr=subprocess.PIPE)
    a.stdout.close()
    end, top = time.time() + seconds, 0
    while time.time() < end and p.poll() is None:
        for line in open(f"/proc/{p.pid}/status"):
            if line.startswith("VmHWM"):
                top = max(top, int(line.split()[1]))
        time.sleep(0.2)
        names = [x for x in os.listdir(D) if x.endswith(".png")]
        if len(names) > 200:
            for x in sorted(names, key=lambda x: int(x[:-4]))[:-50]:
                os.remove(D + "/" + x)
    alive = p.poll() is None
    p.send_signal(signal.SIGKILL)
    p.wait()
    a.kill()
    a.wait()
    whole = [x for x in os.listdir(D) if x.endswith(".png")]
    for x in whole:
        Image.open(D + "/" + x).load()
    return alive, top, len(whole)


for source in ("/dev/zero", "/dev/urandom"):
    alive, top, n = endless(source, 20)
    say(alive and top < 1048576, f"endless 1080p from {source}, killed after 20 s", f"{top / 1024:.0f} MB at most, all {n} files under their own names are whole")

end = time.time() + 60 * minutes
random.seed(5)
count = pictures = 0
while time.time() < end and failed < 10:
    f, level = random.choice(list(BPP)), random.choice(("fast", "small"))
    w, h = random.choice([(random.randint(1, 40), random.randint(1, 40)), (random.randint(1, 3000), random.randint(1, 20)), (random.randint(1, 20), random.randint(1, 3000)), (random.randint(100, 900), random.randint(100, 900))])
    size = w * h * BPP[f]
    n = random.randint(1, 5)
    kind = random.randint(0, 5)
    if kind == 0:
        a = rng.integers(0, 256, size * n, dtype=np.uint8)
    elif kind == 1:
        a = rng.integers(0, random.randint(1, 8), size * n, dtype=np.uint8) * random.randint(1, 31)
    elif kind == 2:
        a = np.repeat(rng.integers(0, 256, size * n // 50 + 1, dtype=np.uint8), rng.integers(1, 100, size * n // 50 + 1))
    elif kind == 3:
        piece = rng.integers(0, 256, random.randint(1, 70000), dtype=np.uint8)
        a = np.resize(piece, size * n)
    elif kind == 4:
        a = np.cumsum(rng.integers(-2, 3, size * n)).astype(np.uint8)
    else:
        a = np.where(rng.random(size * n) < random.choice([0.001, 0.03, 0.3]), rng.integers(0, 256, size * n), 77).astype(np.uint8)
    a = np.resize(a, size * n).astype(np.uint8)
    e = same(w, h, f, a.tobytes(), level, random.randint(1, 4))
    count += 1
    pictures += n
    if e:
        say(False, f"random {w}x{h} {f} {level} kind {kind}", e)
say(failed == 0, f"{minutes:g} minutes of random pictures", f"{count} runs, {pictures} pictures, every one read back")
for x in (D, D + "_bin", full):
    shutil.rmtree(x, ignore_errors=True)
for x in (clip, D + "_cut.mp4"):
    os.remove(x)
print("ALL AS EXPECTED" if failed == 0 else f"{failed} WRONG")
sys.exit(failed != 0)
