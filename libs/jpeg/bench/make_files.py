"""JPEG files with many settings, from a few pictures, for the comparison with libjpeg-turbo (compare.py).
make_files.py OUTDIR SOURCE.ppm ...     needs cjpeg and jpegtran of libjpeg-turbo, ImageMagick, ffmpeg and Pillow
CJPEG and JPEGTRAN name the programs if they are not on the path. The sources are cut to small pieces, so the files are small."""
import itertools, os, random, subprocess, sys, tempfile
from PIL import Image

out, sources = sys.argv[1], sys.argv[2:]
CJPEG, TRAN = os.environ.get("CJPEG", "cjpeg"), os.environ.get("JPEGTRAN", "jpegtran")
os.makedirs(out, exist_ok=True)
random.seed(5)
tmp = tempfile.mkdtemp()
pictures = [Image.open(s).convert("RGB") for s in sources]
made = 0


def piece(w, h, gray=False):
    p = random.choice(pictures)
    x, y = random.randrange(max(1, p.width - w)), random.randrange(max(1, p.height - h))
    c = p.crop((x, y, x + w, y + h))
    name = f"{tmp}/p.{'pgm' if gray else 'ppm'}"
    (c.convert("L") if gray else c).save(name)
    return name


def run(name, cmd):
    global made
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode or not os.path.exists(name) or os.path.getsize(name) == 0:
        print("not made:", os.path.basename(name), r.stderr[:100])
        if os.path.exists(name): os.remove(name)
    else:
        made += 1


def cj(tag, w, h, *opts, gray=False):
    run(f"{out}/{tag}.jpg", [CJPEG, *opts, "-outfile", f"{out}/{tag}.jpg", piece(w, h, gray)])


for q in (1, 3, 5, 10, 25, 40, 50, 60, 70, 75, 80, 85, 90, 93, 95, 97, 98, 99, 100):
    cj(f"quality-{q}", 333, 217, "-quality", str(q))
    cj(f"quality-{q}-prog", 333, 217, "-quality", str(q), "-progressive")
for s in ("1x1", "2x1", "1x2", "2x2", "4x1", "4x2", "1x4", "2x4", "4x4", "2x1,1x1,2x1", "2x2,2x1,1x2", "2x2,1x1,2x2", "1x1,2x1,1x1", "1x1,2x2,2x2", "3x1", "1x3", "3x3", "3x2", "3x2,1x1,2x1"):
    for extra in ((), ("-progressive",), ("-restart", "2B"), ("-optimize", "-restart", "1")):
        cj(f"factors-{s.replace(',', '_')}-{'-'.join(extra).replace('-', '') or 'plain'}", 211, 157, "-sample", s, *extra)
for w, h in [(1, 1), (1, 9), (9, 1), (2, 2), (3, 5), (7, 7), (8, 8), (9, 9), (15, 17), (16, 16), (17, 15), (31, 33), (64, 1), (1, 64), (40, 24), (127, 129), (500, 3), (3, 500)]:
    for s in ("1x1", "2x1", "2x2", "1x2"):
        cj(f"size-{w}x{h}-{s}", w, h, "-sample", s)
    cj(f"size-{w}x{h}-prog", w, h, "-progressive")
    cj(f"size-{w}x{h}-gray", w, h, gray=True)
    cj(f"size-{w}x{h}-gray-prog", w, h, "-progressive", gray=True)
for r in ("1B", "2B", "3B", "7B", "8B", "9B", "50B", "1", "2", "5"):
    cj(f"restart-{r}", 420, 300, "-restart", r)
    cj(f"restart-{r}-prog", 420, 300, "-restart", r, "-progressive")
    cj(f"restart-{r}-gray", 420, 300, "-restart", r, gray=True)
cj("rgb", 200, 150, "-rgb")
cj("rgb-prog", 200, 150, "-rgb", "-progressive")
cj("rgb-quality100", 200, 150, "-rgb", "-quality", "100")
cj("smooth", 300, 200, "-smooth", "50")
cj("steps-of-16-bits", 300, 200, "-quality", "3", "-qslots", "0,1,1")
for d in ("int", "fast", "float"):
    cj(f"transform-{d}", 300, 200, "-dct", d, "-quality", "96")
# Scans of one's own: a component alone, and unusual orders of a progressive picture.
scripts = {
    "alone": "0; 1; 2;", "luma-alone": "0; 1 2;", "colour-first": "1 2; 0;",
    "bands": "0 1 2: 0-0, 0, 0; 0: 1-5, 0, 0; 1: 1-63, 0, 0; 2: 1-63, 0, 0; 0: 6-63, 0, 0;",
    "bits": "0 1 2: 0-0, 0, 3; 0: 1-63, 0, 3; 1: 1-63, 0, 3; 2: 1-63, 0, 3; 0 1 2: 0-0, 3, 2; 0: 1-63, 3, 2; 1: 1-63, 3, 2; 2: 1-63, 3, 2;"
            "0 1 2: 0-0, 2, 1; 0: 1-63, 2, 1; 1: 1-63, 2, 1; 2: 1-63, 2, 1; 0 1 2: 0-0, 1, 0; 0: 1-63, 1, 0; 1: 1-63, 1, 0; 2: 1-63, 1, 0;",
    "one-by-one": "0 1 2: 0-0, 0, 0;" + "".join(f"{c}: {k}-{k}, 0, 0;" for c in range(3) for k in (1, 2, 3)) + "".join(f"{c}: 4-63, 0, 0;" for c in range(3)),
    "unfinished": "0 1 2: 0-0, 0, 1; 0: 1-20, 0, 2;",
}
for name, text in scripts.items():
    open(f"{tmp}/{name}.txt", "w").write(text)
    for s, r in itertools.product(("1x1", "2x2", "2x1"), ((), ("-restart", "5B"))):
        cj(f"scans-{name}-{s}{'-restart' if r else ''}", 230, 170, "-sample", s, "-scans", f"{tmp}/{name}.txt", *r)
# Other programs.
for i, (q, sub, prog, opt) in enumerate(itertools.product((20, 75, 95), (0, 1, 2), (False, True), (False, True))):
    n = f"{out}/pillow-{i}.jpg"
    Image.open(piece(320, 240)).save(n, quality=q, subsampling=sub, progressive=prog, optimize=opt)
    made += 1
for i, (sub, q) in enumerate(itertools.product(("4:4:4", "4:2:2", "4:2:0", "4:1:1", "4:4:0"), (30, 85, 98))):
    run(f"{out}/magick-{i}.jpg", ["convert", piece(300, 260), "-sampling-factor", sub, "-quality", str(q), *(["-interlace", "JPEG"] if i % 2 else []), f"{out}/magick-{i}.jpg"])
for i, (fmt, q, huff) in enumerate(itertools.product(("yuvj420p", "yuvj422p", "yuvj444p", "gray"), (2, 8, 20), ("default", "optimal"))):
    run(f"{out}/ffmpeg-{i}.jpg", ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", piece(322, 242), "-pix_fmt", fmt, "-q:v", str(q), "-huffman", huff, f"{out}/ffmpeg-{i}.jpg"])
# To be refused, by name.
run(f"{out}/refuse-cmyk.jpg", ["convert", piece(120, 90), "-colorspace", "CMYK", f"{out}/refuse-cmyk.jpg"])
cj("refuse-arithmetic", 120, 90, "-arithmetic")
cj("refuse-arithmetic-prog", 120, 90, "-arithmetic", "-progressive")
cj("refuse-12bit", 120, 90, "-precision", "12")
cj("refuse-lossless", 120, 90, "-lossless", "1")
print(made, "files")
