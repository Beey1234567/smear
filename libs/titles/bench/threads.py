"""Whether the output is the same for any number of threads, in files and in pipes.   python3 threads.py BBTITLES MEDIA"""
import hashlib, os, shutil, subprocess, sys

tool, media = os.path.abspath(sys.argv[1]), sys.argv[2]
D = "/dev/shm/titles_threads"
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
wrong = 0
for clip, w, h in (("pattern-1080", 1920, 1080), ("fractal-2160", 3840, 2160)):
    raw = open(f"{media}/{clip}.yuv", "rb").read(w * h * 3 // 2 * 20)
    open(f"{D}/raw", "wb").write(raw)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", "30", "-i", f"{D}/raw", "-f", "yuv4mpegpipe", "-y", f"{D}/y4m"], check=True)
    for kind, more in (("raw", ["--size", f"{w}x{h}", "--fps", "30"]), ("y4m", [])):
        for what, how in (("subtitles", ["--subs", f"{media}/{clip}.srt"]), ("text in a box", ["--text", "<b>Bold</b> and <i>leaned</i>\\Nin two lines", "--box", "--color", "yellow@0.8", "--place", "center"])):
            seen = {}
            for t in (1, 2, 3, 4):
                base = [tool] + more + how + ["--font", F, "--threads", str(t)]
                subprocess.run(base + [f"{D}/{kind}", "-o", f"{D}/out"], check=True)
                seen[f"file to file, {t}"] = open(f"{D}/out", "rb").read()
                seen[f"pipe to pipe, {t}"] = subprocess.run(base + ["-", "-o", "-"], stdin=open(f"{D}/{kind}", "rb"), stdout=subprocess.PIPE, check=True).stdout
                os.remove(f"{D}/out")
            first = next(iter(seen.values()))
            bad = [k for k, v in seen.items() if v != first]
            wrong += bool(bad)
            print(f"{'WRONG' if bad else 'same '} {clip} {kind}, {what}: {len(seen)} ways, {len(first)} bytes, SHA-256 {hashlib.sha256(first).hexdigest()[:16]} {bad}")
            if first == (raw if kind == "raw" else b""):
                sys.exit("nothing was drawn")
shutil.rmtree(D)
sys.exit(wrong != 0)
