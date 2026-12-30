"""Damaged and hostile input through the whole tool. python3 hostile.py BBEDIT FOLDER MINUTES [SEED]
First named cases, then random ones: cut and changed pictures, Y4M files, logos and command lines. Every run must end within
5 s with status 0 or 1, a failed one with a message and without an output file, and no process may use more than 400 MiB for
these small pictures. Prints every case that does not; exit status 1 if there is one."""
import os, random, resource, shutil, subprocess, sys, time

tool, folder, minutes = os.path.abspath(sys.argv[1]), sys.argv[2], float(sys.argv[3])
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
D = f"/dev/shm/bbedit_hostile_{seed}"
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
OUT, IN, LOGO = D + "/out", D + "/in", D + "/logo.png"
good_logo = open(f"{folder}/logo_hd.png", "rb").read()
open(LOGO, "wb").write(good_logo)
wrong, peak, slowest = 0, 0, 0


def run(args, data=None):
    """Exit status, message, whether an output file is there."""
    global peak, slowest
    for f in (OUT, OUT + ".part"):
        if os.path.exists(f):
            os.remove(f)
    t = time.time()
    p = subprocess.Popen([tool] + args, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        said = p.communicate(data, timeout=5)[1]
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return "hang", "", False
    slowest = max(slowest, time.time() - t)
    peak = max(peak, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)
    return p.returncode, said.decode(errors="replace").strip(), os.path.exists(OUT) or os.path.exists(OUT + ".part")


def judge(what, args, data=None, want=None, quiet=False):
    global wrong
    code, said, left = run(args, data)
    ok = code in (0, 1) and (code == 0 or (said.startswith("bbedit: ") and not left)) and (want is None or code == want)
    wrong += not ok
    if not quiet or not ok:
        print("ok   " if ok else "WRONG", f"{what}: exit {code}, '{said[:150]}'" + ("" if ok else f" {args}"), flush=True)
    return code


P = random.Random(7).randbytes(64 * 48 * 3 // 2)
raw = ["--size", "64x48", "--fps", "25"]
head = b"YUV4MPEG2 W64 H48 F25:1 C420\n"
for what, data, want in [("no input", b"", 1), ("one byte", b"x", 1), ("a picture and a half", P + P[:2304], 1), ("one byte short", P * 3 + P[:-1], 1), ("three pictures", P * 3, 0)]:
    open(IN, "wb").write(data)
    judge(what + ", pipe", raw + ["--rotate", "90", "-", "-o", OUT], data, want)
    judge(what + ", file", raw + ["--rotate", "90", IN, "-o", OUT], None, want)
for what, data, want in [
    ("Y4M, good", head + (b"FRAME\n" + P) * 2, 0), ("Y4M, no pictures", head, 1), ("Y4M, no line end", b"YUV4MPEG2 W64" * 200, 1), ("Y4M, huge size", b"YUV4MPEG2 W16384 H10900\nFRAME\n" + P, 1),
    ("Y4M, larger than allowed", b"YUV4MPEG2 W999999 H999999\nFRAME\n", 1), ("Y4M, no FRAME", head + P, 1), ("Y4M, endless frame line", head + b"FRAME " + b"x" * 5000, 1), ("Y4M, cut in the picture", head + b"FRAME\n" + P[:100], 1),
    ("Y4M, cut in the frame line", head + b"FRAME\n" + P + b"FRA", 1), ("Y4M, 10 bit", b"YUV4MPEG2 W64 H48 C420p10\nFRAME\n" + P, 1), ("Y4M, bytes that are not text", b"YUV4MPEG2 W64 H48 X\xff\xfe\nFRAME\n" + P, None),
]:
    open(IN, "wb").write(data)
    judge(what + ", pipe", ["--flip", "h", "-", "-o", OUT], data, want)
    judge(what + ", file", ["--flip", "h", IN, "-o", OUT], None, want)
open(IN, "wb").write(P * 2)
for what, args, want in [
    ("missing input", [D + "/none", "-o", OUT], 1), ("input is a folder", [D, "-o", OUT], 1), ("missing folder for the output", [IN, "-o", D + "/no/out"], 1), ("output is a folder", [IN, "-o", D], 1),
    ("output may not be written", [IN, "-o", "/proc/out"], 1), ("output to /dev/full", [IN, "-o", "/dev/full"], 1), ("output is the input", [IN, "-o", IN], 0), ("missing logo", ["--logo", D + "/no.png:1:1", IN, "-o", OUT], 1),
    ("logo is a folder", ["--logo", D + ":1:1", IN, "-o", OUT], 1), ("logo is no PNG", ["--logo", IN + ":1:1", IN, "-o", OUT], 1), ("logo far outside", ["--logo", LOGO + ":-1000000:1000000", IN, "-o", OUT], 0), ("logo from /dev/zero", ["--logo", "/dev/zero:1:1", IN, "-o", OUT], 1),
    ("65 edits", ["--flip", "h"] * 65 + [IN, "-o", OUT], 1), ("64 edits", ["--rotate", "90"] * 64 + [IN, "-o", OUT], 0), ("border of 268 MB", ["--pad", "16384x10900:red", IN, "-o", OUT], 0),
]:
    judge(what, raw + args, None, want)
big = subprocess.Popen(["sh", "-c", f"exec {tool} --size 64x48 --fps 25 --flip h /dev/zero -o - | head -c 1000000 | wc -c"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
try:
    n = big.communicate(timeout=5)[0].strip()
except subprocess.TimeoutExpired:
    big.kill()
    n = b"hang"
wrong += n != b"1000000"
print("ok   " if n == b"1000000" else "WRONG", "endless input, reader leaves early:", n.decode(), flush=True)
named_peak, peak = peak, 0

rnd = random.Random(seed)
count = {0: 0, 1: 0}
end = time.time() + minutes * 60
ODD = ["0", "1", "2", "-1", "3", "63", "64", "65", "16384", "16385", "18446744073709551615", "18446744073709551616", "99999999999999999999", "", " ", "1e9", "nan", "0x10", "1.5", "é"]


def value():
    return rnd.choice(ODD) if rnd.random() < 0.3 else str(rnd.randint(0, 70))


def changed(b):
    b = bytearray(b)
    for _ in range(rnd.randint(0, 5)):
        if b:
            b[rnd.randrange(min(len(b), rnd.choice([40, 200, len(b)])))] = rnd.randrange(256)
    return bytes(b[: rnd.randrange(len(b) + 1)]) if rnd.random() < 0.3 else bytes(b)


while time.time() < end:
    args = []
    for _ in range(rnd.randint(0, 4)):
        v = value
        args += rnd.choice([
            lambda: ["--crop", f"{v()}x{v()}+{v()}+{v()}"], lambda: ["--crop", "32x32+2+4"], lambda: ["--rotate", rnd.choice(["90", "180", "270", v()])], lambda: ["--flip", rnd.choice(["h", "v", v()])],
            lambda: ["--pad", f"{rnd.choice(['100', v()])}x{rnd.choice(['100', v()])}:{rnd.choice(['red', '#123456', v()])}"], lambda: ["--logo", f"{LOGO}:{v()}:{v()}" + rnd.choice(["", ":0.5", ":" + v(), ":0.5:0-1", f":{v()}-{v()}"])],
            lambda: ["--fade", f"{rnd.choice(['in', 'out', v()])}:{v()}:{v()}" + rnd.choice(["", "f"])], lambda: [rnd.choice(["--matrix", "--range", "--threads", "--size", "--fps", "-o", "--no"]), rnd.choice(["full", "bt601", v()])],
        ])()
    # A border of the largest size is allowed and costs 400 MB of output; it is among the named cases.
    if any("16384" in a for a in args):
        continue
    if rnd.random() < 0.3:
        open(LOGO, "wb").write(changed(good_logo))
    y4m = rnd.random() < 0.4
    data = head + b"".join(b"FRAME\n" + P for _ in range(rnd.randint(0, 3))) if y4m else P * rnd.randint(0, 3)
    data = changed(data) if rnd.random() < 0.5 else data
    args = ([] if y4m else raw) + args
    if rnd.random() < 0.5:
        code = judge("random", args + ["-", "-o", OUT], data, quiet=True)
    else:
        open(IN, "wb").write(data)
        code = judge("random", args + [IN, "-o", OUT], None, quiet=True)
    count[code] = count.get(code, 0) + 1
wrong += peak > 400
print(f"random cases, seed {seed}: {sum(count.values())} ({count.get(0, 0)} done, {count.get(1, 0)} refused) in {minutes} minutes; slowest run {slowest:.2f} s; peak memory {peak:.0f} MiB, named cases {named_peak:.0f} MiB; wrong {wrong}")
shutil.rmtree(D)
sys.exit(wrong > 0)
