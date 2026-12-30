#!/usr/bin/env python3
"""The films and sounds for lists/merge.txt, as downloads of yt-dlp leave them: merge_media.py FOLDER"""
import pathlib, shutil, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ytdlp

out = pathlib.Path(sys.argv[1]).resolve()
out.mkdir(parents=True)
ytdlp.PROBE, ytdlp.YTDLP = ytdlp.PROBE or "-", ytdlp.YTDLP or "-"
with tempfile.TemporaryDirectory(dir=out.parent) as d:
    root = pathlib.Path(d)
    cases = ["small", "large", "dash", "m4a", "av1", "vp9", "webm", "mixed", "av1-webm", "vp9-opus"]
    ytdlp.generate(root, cases, 13)
    # The pieces of a stream in one file, as the downloader joins them.
    for i, name in enumerate(("dash.mp4", "dash.m4a")):
        with open(out / name, "wb") as f:
            for piece in [root / f"init-stream{i}.m4s", *sorted(root.glob(f"chunk-stream{i}-*.m4s"))]:
                f.write(piece.read_bytes())
    for f in ("v.mp4", "a.m4a", "av1.mp4", "av1.webm", "v.webm", "vp9.mp4", "a.webm"):
        shutil.copy(root / f, out / f)
for name, rate, more in (("low.webm", "24000/1001", ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8"]), ("fast.webm", "60", ["-c:v", "libsvtav1", "-preset", "12", "-svtav1-params", "lp=2"])):
    subprocess.run([ytdlp.FF, "-v", "error", "-nostdin", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r={rate}:d=2.137", *more, "-crf", "36", "-b:v", "0", str(out / name)], check=True)
for name, ch, frame in (("mono.webm", 1, 60), ("short.webm", 2, 5)):
    subprocess.run([ytdlp.FF, "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=731:r=48000:d=2.137", "-ac", str(ch), "-c:a", "libopus", "-frame_duration", str(frame), "-metadata:s:a", "language=eng", str(out / name)], check=True)
