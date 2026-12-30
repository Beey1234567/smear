#!/usr/bin/env python3
"""Check native TS remuxing, including the default log, with no FFmpeg on the wrapper's PATH.

Run transport.py SMEAR [film.ts] with a real FFmpeg and ffprobe available for validation.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def probe(path):
    fields = ("format=duration,start_time:stream=codec_name,width,height,avg_frame_rate,sample_rate,"
              "channels,time_base,start_pts,duration_ts,nb_frames:packet=stream_index,pts,dts,duration,data_hash")
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", fields,
                                              "-show_data_hash", "sha256", "-of", "json", path]))
    # Packet interleaving can differ between muxers. Keep the original order within each stream.
    data["packets"].sort(key=lambda p: p["stream_index"])
    return data


def description(log, starts):
    # Older builds omit the per-stream start time.
    lines = [s.strip() for s in log.splitlines()
             if re.match(r" +(?:Duration:|Program |service_name|service_provider|Stream #0:[01].*: (?:Audio|Video):)", s)]
    return lines if starts else [re.sub(r", start [0-9.]+$", "", s) for s in lines]


def check(tool, folder, source):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SMEAR_") and k != "FFREPORT"}
    (folder / "empty").mkdir()
    isolated = dict(env, PATH=str(folder / "empty"), SMEAR_SAY="1")

    def remux(name, native=True):
        args = ["-y", "-i", name, "-c", "copy"]
        out = folder / (name + ".mp4")
        p = subprocess.run([tool, *args, out.name], env=isolated, cwd=folder, capture_output=True,
                           text=True, timeout=30)
        if not native:
            assert p.returncode == 127 and not out.exists() and "unexpectedly" not in p.stderr, p.stderr
            return
        assert p.returncode == 0 and "done by smear: remuxed" in p.stderr, p.stderr
        ref = folder / "reference.mp4"
        r = subprocess.run(["ffmpeg", *args, ref.name], env=env, cwd=folder,
                           capture_output=True, text=True, check=True)
        starts = bool(re.search(r", start [0-9.]+$", r.stderr, re.M))
        observed, reference = description(p.stderr, starts), description(r.stderr, starts)
        assert observed == reference, (observed, reference)
        expected = probe(ref)
        assert probe(out) == expected, name
        print(name, len(expected["packets"]), "packets matched")

    if source:
        (folder / "film.ts").symlink_to(source)
        remux("film.ts")
    for rate in (48000, 44100):
        name = f"sample-{rate}.ts"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=192x108:rate=25:d=1",
                        "-f", "lavfi", "-i", f"sine=d=1:r={rate}", "-c:v", "libx264", "-c:a", "aac",
                        "-metadata:s:a:0", "language=fra", "-metadata", "service_name=Preview", "-metadata",
                        "service_provider=Local", "-mpegts_service_id", "321", "-mpegts_start_pid", "602", name],
                       env=env, cwd=folder, check=True)
        remux(name, native=rate == 48000)
    subprocess.run(["ffmpeg", "-v", "error", "-i", "sample-48000.ts", "-map", "0", "-map", "0:a",
                    "-c", "copy", "multiple.ts"], env=env, cwd=folder, check=True)
    remux("multiple.ts", native=False)
    assert not list(folder.glob(".*smear*"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        check(Path(sys.argv[1]).resolve(), Path(root), Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None)
