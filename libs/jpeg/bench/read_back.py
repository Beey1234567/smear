"""Every file that bbjpeg writes, read by libjpeg-turbo and by ffmpeg; and the same bytes for 1, 2 and 4 threads and from a pipe.
read_back.py BBJPEG TURBO DJPEG WORKDIR small:PART/PARTS|CLIP.yuv:WxH ..."""
import hashlib, os, random, re, shutil, subprocess, sys
bb, turbo, djpeg, work = sys.argv[1:5]
random.seed(1)
shutil.rmtree(work, ignore_errors=True); os.makedirs(work); os.chdir(work)
run = lambda *c, **k: subprocess.run(c, capture_output=True, **k)
SIZE = {"rgb24": lambda w, h: 3 * w * h, "yuv420p": lambda w, h: w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2), "yuv422p": lambda w, h: w * h + 2 * ((w + 1) // 2) * h, "yuv444p": lambda w, h: 3 * w * h, "gray": lambda w, h: w * h}
def small(part, parts):
    n = said = end = 0
    sizes = [(1, 1), (1, 64), (5, 9), (64, 1), (17, 33), (16, 16), (33, 300), (40, 520), (300, 31), (130, 1100), (700, 16)]
    for w, h in sizes[part::parts]:
        for f, q, kind, r in [(f, q, k, r) for f in SIZE for q in (1, 50, 85, 100) for k in ("noise", "flat", "steps") for r in ("0", "1", "3")]:
            b = SIZE[f](w, h)
            open("t.raw", "wb").write(random.randbytes(b) if kind == "noise" else bytes([77]) * b if kind == "flat" else bytes((i // 8 % 2) * 255 for i in range(b)))
            subprocess.run([bb, "encode", "--size", f"{w}x{h}", "--format", f, "--quality", str(q), "--restart", r, "t.raw", "-o", "t.jpg"], check=True)
            a, c = run(djpeg, "t.jpg"), run("ffmpeg", "-v", "warning", "-nostdin", "-i", "t.jpg", "-f", "null", "-")
            n += 1
            if a.returncode or a.stderr: said += 1; print("libjpeg-turbo:", w, h, f, q, kind, r, a.stderr[:80])
            # ffmpeg says "EOI missing" about many small, very compressible files although the marker is there, those of libjpeg-turbo for the same
            # pixels included (end_marker.py). Counted apart, and only if the marker really is at the end.
            text = c.stderr.decode()
            if text.count("\n") == 1 and "EOI missing" in text and open("t.jpg", "rb").read()[-2:] == b"\xff\xd9": end += 1
            elif c.returncode or text: said += 1; print("ffmpeg:", w, h, f, q, kind, r, text[:80])
    print(f"small pictures, sizes {sizes[part::parts]}: {n} files, {said} with a message, and {end} for which ffmpeg says 'EOI missing' although the marker is there")
def clip(item):
    raw, size = item.split(":")
    sums = {}
    for way in ("1", "2", "4", "pipe"):
        os.makedirs(way)
        cmd = [bb, "encode", "--size", size, "--format", "yuv420p"] + (["-"] if way == "pipe" else ["--threads", way, raw]) + ["-o", way + "/%05d.jpg"]
        subprocess.run(cmd, check=True, stdin=open(raw) if way == "pipe" else None)
        h = hashlib.sha256()
        for f in sorted(os.listdir(way)): h.update(open(f"{way}/{f}", "rb").read())
        sums[way] = h.hexdigest()[:16]
    files = [f"1/{f}" for f in sorted(os.listdir("1"))]
    a, c = run(turbo, "decode", "1", "lines", "0", "-", *files), run("ffmpeg", "-v", "warning", "-nostdin", "-i", "1/%05d.jpg", "-f", "null", "-")
    print(f"{os.path.basename(raw)}: {len(files)} files, libjpeg-turbo says '{a.stderr.decode()[:80]}', ffmpeg says '{c.stderr.decode()[:80]}'; 1, 2, 4 threads and a pipe: {'the same bytes' if len(set(sums.values())) == 1 else sums}", flush=True)
    for way in sums: shutil.rmtree(way)
for x in sys.argv[5:]: small(*map(int, x[6:].split("/"))) if x.startswith("small:") else clip(x)
