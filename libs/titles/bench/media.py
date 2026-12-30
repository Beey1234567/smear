"""Makes the raw pictures and subtitle files for timing. python3 media.py DIR
From ffmpeg's own generators (test pattern, Mandelbrot fractal); nothing is downloaded. The fractals have other titles than
the patterns: more words, and a new one more often."""
import os, subprocess, sys

d = sys.argv[1]
os.makedirs(d, exist_ok=True)
CLIPS = {"pattern-1080": ("testsrc2", "1920x1080", 240), "fractal-1080": ("mandelbrot", "1920x1080", 240), "pattern-2160": ("testsrc2", "3840x2160", 72), "fractal-2160": ("mandelbrot", "3840x2160", 72)}
WORDS = "We have been walking since the morning and nobody has seen the river yet but the old map says it must be behind that hill".split()


def stamp(ms):
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def dialogue(path, seconds, each, words):
    """Titles one after another with a small gap, one line and two lines in turn."""
    with open(path, "w") as f:
        i, t, at = 1, 200, 0
        while t < seconds * 1000:
            lines = []
            for _ in range(1 + i % 2):
                lines.append(" ".join(WORDS[(at + k) % len(WORDS)] for k in range(words)))
                at += words
            f.write(f"{i}\n{stamp(t)} --> {stamp(t + each)}\n" + "\n".join(lines) + "\n\n")
            t += each + 120
            i += 1


for name, (source, size, n) in CLIPS.items():
    p = f"{d}/{name}.yuv"
    if not os.path.exists(p):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"{source}=s={size}:r=30", "-frames:v", str(n), "-pix_fmt", "yuv420p", "-f", "rawvideo", "-y", p], check=True)
    dialogue(f"{d}/{name}.srt", n / 30, *((1500 if n > 100 else 700, 6) if source == "testsrc2" else (700 if n > 100 else 400, 8)))
