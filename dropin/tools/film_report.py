#!/usr/bin/env python3
"""Check standalone film descriptions and progress. Run film_report.py SMEAR."""
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def check(tool, root):
    def source(*args):
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", *args], cwd=root, check=True, timeout=20)

    # Audio first so the input numbers differ from the destinations. Sixteen
    # pictures and thirty 1024-sample AAC frames last exactly 640 ms.
    source("-f", "lavfi", "-i", "testsrc2=size=320x192:rate=25",
           "-f", "lavfi", "-i", "sine=sample_rate=48000", "-map", "1:a", "-map", "0:v",
           "-t", "0.64", "-c:v", "libx264", "-threads", "2", "-ac", "2", "-c:a", "aac", "in.mp4")
    source("-f", "lavfi", "-i", "color=red:size=48x32,format=rgba", "-frames:v", "1", "logo.png")

    (root / "empty").mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("SMEAR_") and k != "FFREPORT"}
    env["PATH"] = str(root / "empty")

    def run(name, *args, quiet=False):
        out = root / name
        flags = ["-v", "error"] if quiet else ["-hide_banner"]
        p = subprocess.run([tool, "-y", *flags, "-progress", "pipe:1", "-i", "in.mp4", *args, name],
                           cwd=root, env=env, capture_output=True, text=True, timeout=30)
        assert p.returncode == 0 and out.is_file(), (args, p.stderr)
        blocks = [dict(line.split("=", 1) for line in b.splitlines())
                  for b in p.stdout.split("progress=continue\n")]
        assert blocks[-1]["progress"] == "end", p.stdout
        for key in ("frame", "total_size", "out_time_us"):
            values = [int(b[key]) for b in blocks]
            assert values == sorted(values), p.stdout
        last = blocks[-1]
        assert int(last["total_size"]) == out.stat().st_size and 550000 <= int(last["out_time_us"]) <= 680000
        streams = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", out]))["streams"]
        v = streams[0]
        assert int(last["frame"]) == int(v["nb_read_frames"]) == 16
        assert Fraction(v["avg_frame_rate"]) == 25
        if quiet:
            assert not p.stderr, p.stderr
            return
        assert "ffmpeg version" not in p.stderr and p.stderr.count("Input #0,") == 1, p.stderr
        before, after = p.stderr.split("Stream mapping:\n")
        mapping, output = after.split("Output #0,")
        assert "Duration: 00:00:00.64" in before and "320x192" in before, before
        assert f"to '{name}'" in output and "25 fps" in output and re.search(r"frame= *16 ", output)
        assert f"Video: {v['codec_name']}" in output and v["pix_fmt"] in output, output
        assert f"(tv, progressive), {v['width']}x{v['height']}" in output, output
        if len(streams) == 2:
            assert f"Audio: {streams[1]['codec_name']}" in output and "48000 Hz, stereo" in output, output
            assert "#0:0 -> #0:1" in mapping, mapping
        else:
            assert "Audio:" not in output and "#0:1 -> #0:0" in mapping, mapping
        return before, mapping, output

    _, mapping, output = run("out.mp4", "-vf", "scale=256:128", "-c:a", "aac", "-b:a", "128k")
    assert "#0:1 -> #0:0 (h264 (native) -> h264 (libx264))" in mapping
    assert "aac (native) -> aac (native)" in mapping and "SAR 5:6 DAR 5:3" in output
    before, mapping, _ = run("overlay.mp4", "-i", "logo.png", "-filter_complex", "overlay=10:10", "-c:a", "copy")
    assert "Input #1, png_pipe" in before and "48x32" in before
    assert "#0:1 (h264) -> overlay" in mapping and "#1:0 (png) -> overlay" in mapping
    assert "overlay:default -> Stream #0:0 (libx264)" in mapping and "#0:0 -> #0:1 (copy)" in mapping
    _, mapping, output = run("out.mov", "-c:v", "prores_ks", "-profile:v", "3", "-c:a", "pcm_s16le")
    assert "prores (HQ) (apch" in output
    assert "prores (prores_ks)" in mapping and "pcm_s16le (native)" in mapping and "sowt" in output
    _, mapping, output = run("out.webm", "-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0")
    assert "vp9 (libvpx-vp9)" in mapping and "opus (libopus)" in mapping and "1k tbn" in output
    _, mapping, output = run("hevc.mp4", "-c:v", "libx265", "-tag:v", "hvc1", "-an")
    assert "hevc (libx265)" in mapping and "hvc1" in output
    run("quiet.mp4", "-an", quiet=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(), Path(folder))
    print("Film reporting checks passed")
