#!/usr/bin/env python3
"""Check overlay, literal text, SubRip transitions and video error handling.

Run film_filters.py SMEAR with ffmpeg (including drawtext and subtitles)
on PATH. No media downloads or Python packages are needed.
"""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def check(binary, root):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("SMEAR_") and k != "FFREPORT"}
    (root / "empty").mkdir()
    standalone = dict(env, PATH=str(root / "empty"), SMEAR_SAY="1")
    width, height = 640, 360

    def run(*args, native=False, success=True):
        command = [binary if native else "ffmpeg", *args]
        proc = subprocess.run(command, cwd=root, env=standalone if native else env,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
        assert proc.returncode == (0 if success else 127), (command, proc.stderr[-1500:])
        if native:
            assert (b"done by smear" in proc.stderr) == success, proc.stderr
            assert b"ended unexpectedly" not in proc.stderr, proc.stderr
            assert not list(root.glob(".*smear*")), list(root.iterdir())
        return proc.stdout

    run("-f", "lavfi", "-i", f"color=black:size={width}x{height}:rate=30:d=9.1",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=9.1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
        "-c:a", "aac", "film.mp4")
    run("-f", "lavfi", "-i", "color=red@0.6:s=200x100,format=rgba",
        "-frames:v", "1", "-threads", "1", "logo.png")
    (root / "words.srt").write_text("1\n00:00:01,000 --> 00:00:04,000\nHello there\n\n"
                                   "2\n00:00:05,000 --> 00:00:09,000\nA second line\n")
    tasks = [s.split(" | ", 1)[1] for s in Path(__file__).with_name("everyday.txt")
             .read_text().splitlines() if s and not s.startswith("#")]

    def masks(movie, frames, threshold):
        select = "select=" + "+".join(f"eq(n\\,{n})" for n in frames)
        raw = run("-v", "error", "-xerror", "-i", movie, "-vf", select + ",extractplanes=y",
                  "-fps_mode", "passthrough", "-f", "rawvideo", "-")
        size = width * height
        assert len(raw) == size * len(frames)
        for start in range(0, len(raw), size):
            yield {i for i, v in enumerate(raw[start:start + size]) if v > threshold}

    def bounds(mask):
        xs = [i % width for i in mask]
        return min(xs), min(mask) // width, max(xs), max(mask) // width

    for case in (56, 57, 58):
        words = shlex.split(tasks[case - 1])
        frames = [0, 29, 30, 119, 120, 149, 150, 269, 270] if case == 58 else [0, 250]
        threshold = 32 if case == 56 else 95
        run(*words[:-1], "ref.mp4")
        run(*words, native=True)
        pairs = zip(masks("ref.mp4", frames, threshold), masks(words[-1], frames, threshold))
        for n, (reference, actual) in zip(frames, pairs):
            shown = case != 58 or 30 <= n < 120 or 150 <= n < 270
            assert bool(reference) == bool(actual) == shown, (case, n, len(reference), len(actual))
            if not shown:
                continue
            if case == 56:
                assert len(actual & reference) >= 19990
                assert bounds(actual) == (10, 10, 209, 109)
            else:
                # Different rasterizers may hint the same glyph a few pixels apart.
                a, b = bounds(reference), bounds(actual)
                assert max(abs(x - y) for x, y in zip(a, b)) <= 5, (case, n, a, b)
                assert 0.6 <= len(actual) / len(reference) <= 1.6, (case, n, a, b)
        (root / words[-1]).unlink()

    for extra in [("-level:v", "3.1"), ("-c:a", "libmp3lame"),
                  ("-vf", "subtitles=missing.srt"),
                  ("-vf", "drawtext=text=Hello:fontfile=missing.ttf"),
                  ("-vf", "drawtext=text=Hello:fontsize=24:shadowx=1"),
                  ("-vf", "crop=320:240,notafilter")]:
        run("-y", "-i", "film.mp4", *extra, "failed.mp4", native=True, success=False)
        assert not (root / "failed.mp4").exists(), extra


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
    print("Overlay, text, cue boundaries and whole-command fallback passed")
