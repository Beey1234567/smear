"""Crop, rotate, flip and pad against ffmpeg, sample by sample: random chains of one to five edits on random pictures of
random size, through files and pipes, raw and Y4M, with 1 to 4 threads.
python3 check.py BBEDIT DIR CASES [SEED]        prints one line per difference and a sum; exit status 1 if there is any"""
import concurrent.futures, os, random, subprocess, sys

tool, folder, cases = sys.argv[1], sys.argv[2], int(sys.argv[3])
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-threads", "1", "-filter_threads", "1"]
os.makedirs(folder, exist_ok=True)


def size(w, h):
    return w * h + (w + 1) // 2 * ((h + 1) // 2) * 2


def chain(r, w, h):
    """Random edits that both sides accept: (our options, ffmpeg's filters, width, height)."""
    ours, theirs = [], []
    for _ in range(r.randint(1, 5)):
        kind = r.choice(["crop", "rotate", "flip", "pad"])
        if kind == "crop":
            cw, ch = r.randint(max(1, w // 3), w), r.randint(max(1, h // 3), h)
            x, y = r.randint(0, w - cw) // 2 * 2, r.randint(0, h - ch) // 2 * 2
            ours += ["--crop", f"{cw}x{ch}+{x}+{y}"]
            theirs.append(f"crop={cw}:{ch}:{x}:{y}:exact=1")
            w, h = cw, ch
        elif kind == "rotate":
            a = r.choice([90, 180, 270])
            ours += ["--rotate", str(a)]
            theirs.append({90: "transpose=clock", 180: "hflip,vflip", 270: "transpose=cclock"}[a])
            if a != 180:
                w, h = h, w
        elif kind == "flip":
            a = r.choice("hv")
            ours += ["--flip", a]
            theirs.append(a + "flip")
        elif w % 2 == 0 and h % 2 == 0:
            pw, ph = w + r.randint(0, 40) * 2, h + r.randint(0, 40) * 2
            x, y = r.randint(0, pw - w) // 2 * 2, r.randint(0, ph - h) // 2 * 2
            c = r.choice(["black", "white", "gray", "red", "#3080c0", "#ffcc11"])
            if r.random() < 0.5:
                ours += ["--pad", f"{pw}x{ph}+{x}+{y}:{c}"]
                theirs.append(f"pad={pw}:{ph}:{x}:{y}:color={c}")
            else:
                ours += ["--pad", f"{pw}x{ph}:{c}"]
                theirs.append(f"pad={pw}:{ph}:(ow-iw)/2:(oh-ih)/2:color={c}")
            w, h = pw, ph
    return ours, theirs or ["null"], w, h


def one(k):
    r = random.Random(seed * 1000003 + k)
    big = k % 20 == 0
    w, h = (r.randint(600, 2000), r.randint(400, 1200)) if big else (r.randint(1, 130), r.randint(1, 130))
    n = r.randint(1, 3)
    ours, theirs, ow, oh = chain(r, w, h)
    data = r.randbytes(size(w, h) * n)
    src, dst, ref = (f"{folder}/{k}.{x}" for x in ("in", "out", "ref"))
    raw = ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-i", src]
    y4m = r.random() < 0.3
    open(src, "wb").write(data)
    f = subprocess.run(FF + raw + ["-vf", ",".join(theirs), "-f", "rawvideo", ref], capture_output=True)
    if f.returncode:
        os.remove(src)
        return "ffmpeg refuses", f"{w}x{h} {theirs}: {f.stderr.decode()[:200]}"
    want = open(ref, "rb").read()
    if y4m:
        open(src, "wb").write(b"YUV4MPEG2 W%d H%d F30000:1001 Ip A4:3 C420jpeg XTEST\n" % (w, h) + b"".join(b"FRAME" + r.choice([b"", b" Ip"]) + b"\n" + data[i * size(w, h) : (i + 1) * size(w, h)] for i in range(n)))
        turned = sum(ours[i + 1] in ("90", "270") for i in range(0, len(ours), 2)) % 2
        o = size(ow, oh)
        want = b"YUV4MPEG2 W%d H%d F30000:1001 A%s Ip C420jpeg XTEST\n" % (ow, oh, b"3:4" if turned else b"4:3") + b"".join(b"FRAME\n" + want[i * o : (i + 1) * o] for i in range(n))
    way = r.choice(["file", "in", "out", "both"])
    cmd = [tool] + ([] if y4m else ["--size", f"{w}x{h}", "--fps", "25"]) + ours + ["--matrix", "bt601", "--threads", str(r.randint(1, 4))]
    p = subprocess.run(cmd + ["-" if way in ("in", "both") else src, "-o", "-" if way in ("out", "both") else dst], input=open(src, "rb").read() if way in ("in", "both") else None, capture_output=True)
    got = p.stdout if way in ("out", "both") else open(dst, "rb").read() if os.path.exists(dst) else b""
    for x in (src, dst, ref):
        if os.path.exists(x):
            os.remove(x)
    if p.returncode or got != want:
        return "different", f"case {k}: {way} {' '.join(cmd)} / {','.join(theirs)}: {len(got)} bytes, wanted {len(want)}; {p.stderr.decode()[:200]}"
    return "equal", ""


count = {}
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for kind, text in pool.map(one, range(cases)):
        count[kind] = count.get(kind, 0) + 1
        if text and count[kind] <= 10:
            print(kind, text, flush=True)
print("seed", seed, "cases", cases, count)
sys.exit(count.get("different", 0) > 0)
