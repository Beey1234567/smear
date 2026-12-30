"""Exactness in both directions between bbffv1 and ffmpeg: interop.py BBFFV1 WORK_DIR [PART/PARTS]

ffmpeg codes, bbffv1 decodes: all formats, sizes with odd sides, coders, contexts, slice counts, with and without frames
that build on others, with and without slice checksums. bbffv1 codes, ffmpeg decodes: all formats, sizes and slice counts.
Every decoded film must equal the source byte for byte, and ffmpeg must have no complaint. Where ffmpeg itself does not
get the source back (odd sizes, see docs/ffv1.md), its own decoder is the measure. Four cases run at a time."""
import collections, concurrent.futures, itertools, os, random, subprocess, sys

BB, W = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
PART, PARTS = map(int, sys.argv[3].split("/")) if len(sys.argv) > 3 else (0, 1)
FORMATS = ["yuv420p", "yuv422p", "yuv444p", "yuv420p10", "yuv422p10", "yuv444p10"]
SIZES = [(64, 48), (175, 143), (353, 290), (720, 486), (1919, 1079)]
FRAMES = 5


def pix(f):
    return f + "le" if f.endswith("10") else f


def source(fmt, w, h, kind):
    """Three kinds of picture: a drawing that moves, the same with noise, and noise alone over the full range."""
    p = f"{W}/{fmt}_{w}x{h}_{kind}.yuv"
    if not os.path.exists(p):
        if kind == "wild":
            sx, sy = {"0": (2, 2), "2": (2, 1), "4": (1, 1)}[fmt[5]]
            n = (w * h + 2 * (-(-w // sx)) * (-(-h // sy))) * FRAMES
            r = random.Random(w * h)
            d = r.randbytes(n)
            if "10" in fmt:
                e = r.randbytes(n)
                d = bytes(b for i in range(n) for b in (d[i], e[i] & 3))
            open(p + ".new", "wb").write(d)
        else:
            f = "null" if kind == "clean" else "noise=alls=12:allf=t"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={w + w % 2}x{h + h % 2}:r=25", "-frames:v", str(FRAMES),
                            "-vf", f"format={pix(fmt)},{f},format=yuv444p10le,crop={w}:{h}:0:0:exact=1,format={pix(fmt)}", "-f", "rawvideo", p + ".new"], check=True)
        os.rename(p + ".new", p)
    return p


def equal(cmd, src):
    r = subprocess.run(f"{cmd} | cmp - {src}", shell=True, capture_output=True, text=True, executable="/bin/bash")
    return r.returncode == 0 and not r.stdout and not r.stderr, (r.stdout + r.stderr)[:300]


def case(c):
    way, fmt, (w, h), kind, opts = c
    src, f = source(fmt, w, h, kind), f"{W}/{os.getpid()}_{hash(c) & 0xFFFFFFFF}.mkv"
    try:
        if way == "theirs":
            r = subprocess.run(f"ffmpeg -v error -y -f rawvideo -pix_fmt {pix(fmt)} -s {w}x{h} -r 25 -i {src} -c:v ffv1 -level 3 -strict experimental {opts} {f}", shell=True, capture_output=True, text=True)
            if r.returncode:
                return c, "ffmpeg does not make it", r.stderr[:200]
            ok, why = equal(f"{BB} decode {f} -o -", src)
            if not ok and "left out the last column or row" in why:
                # With some odd sizes ffmpeg leaves chroma samples out, so its own decoder cannot give the source either.
                own = f"ffmpeg -nostdin -v error -i {f} -fps_mode passthrough -f rawvideo -pix_fmt {pix(fmt)} -"
                if not equal(own, src)[0] and equal(f"{BB} decode {f} -o - 2>/dev/null", f"<({own})")[0]:
                    return c, "lost by ffmpeg, same as its decoder", ""
        else:
            r = subprocess.run(f"{BB} encode --size {w}x{h} --rate 25 --format {fmt} {opts} {src} -o {f}", shell=True, capture_output=True, text=True)
            if r.returncode:
                return c, "bbffv1 refuses" if "cannot be cut" in r.stderr else "WRONG", r.stderr[:200]
            ok, why = equal(f"ffmpeg -v error -i {f} -fps_mode passthrough -f rawvideo -pix_fmt {pix(fmt)} -", src)
            if ok:
                ok, why = equal(f"{BB} decode {f} -o -", src)
        return c, "exact" if ok else "WRONG", why
    finally:
        if os.path.exists(f):
            os.remove(f)


cases = []
for fmt, size, kind in itertools.product(FORMATS, SIZES, ["clean", "noisy", "wild"]):
    if size[0] > 1000 and kind != "noisy":
        continue
    for i, (coder, context, slices, gop, crc) in enumerate(itertools.product([0, 1, 2], [0, 1], [4, 6, 9, 12, 16, 24, 30], ["-g 1", "", "-g 300"], [0, 1])):
        # The full product is large: each picture gets every fifth combination, starting at another place.
        if (i + len(cases)) % (5 if size[0] < 1000 else 40) == 0:
            cases.append(("theirs", fmt, size, kind, f"-coder {coder} -context {context} -slices {slices} {gop} -slicecrc {crc}"))
    for n in ["", 1, 2, 4, 6, 9, 16, 30, 64]:
        cases.append(("ours", fmt, size, kind, f"--slices {n}" if n else ""))
for c in {x[1:4] for x in cases}:
    source(c[0], *c[1], c[2])
cases = cases[PART::PARTS]
seen, bad = collections.Counter(), 0
with concurrent.futures.ProcessPoolExecutor(4) as pool:
    for c, what, why in pool.map(case, cases, chunksize=4):
        seen[c[0], what] += 1
        if what == "WRONG":
            bad += 1
            if bad < 12:
                print("WRONG", c, why, flush=True)
for k, n in sorted(seen.items()):
    print(*k, n)
sys.exit(bad > 0)
