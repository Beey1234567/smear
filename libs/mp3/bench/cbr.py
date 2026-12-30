"""Compare CBR distortion and wall time with an earlier build and FFmpeg's libmp3lame.

python3 libs/mp3/bench/cbr.py ./before ./after [--wav song.wav] [--threads 4] [--runs 5]
Generated clips last about ten seconds at 48 kHz. The optional WAV is used as-is.
SI-SDR discounts constant gain changes. It is a waveform metric, not a listening test.
"""
import argparse
import json
import statistics
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np


SIGNALS = {
    "tones": "aevalsrc=0.5*cos(2*PI*t*439)|0.5*cos(2*PI*t*991):s=48000:d=10",
    "sweep": "aevalsrc=0.5*cos(2*PI*t*(40+1078*t))|0.5*cos(2*PI*t*(21600-1078*t)):s=48000:d=10",
    "pink": "anoisesrc=color=pink:amplitude=0.6:seed=13:duration=10,pan=stereo|c0=c0|c1=c0,adelay=0|2",
}
FFMPEG = ["ffmpeg", "-nostdin", "-v", "error", "-y"]


def pcm(path, channels):
    raw = subprocess.check_output(FFMPEG + ["-i", path, "-f", "f32le", "-"])
    return np.frombuffer(raw, "<f4").astype(float).reshape(-1, channels)


def si_sdr(x, y):
    if y.shape != x.shape:
        raise ValueError(f"expected {x.shape}, got {y.shape}")
    target = x * ((x * y).sum(axis=0) / np.maximum((x * x).sum(axis=0), 1e-30))
    signal = (target * target).sum(axis=0)
    noise = ((y - target) ** 2).sum(axis=0)
    return np.round(10 * np.log10((signal + 1e-30) / (noise + 1e-30)), 2).tolist()


def compare(args, src, out):
    with wave.open(str(src)) as wav:
        channels, rate = wav.getnchannels(), wav.getframerate()
    x = pcm(src, channels)
    for kbps in (128, 192, 320):
        commands = {
            name: [exe, "encode", src, "--bitrate", str(kbps), "--threads", str(args.threads), "-o", out]
            for name, exe in [("before", args.before), ("after", args.after)]
        }
        commands["lame"] = FFMPEG + ["-i", src, "-c:a", "libmp3lame", "-b:a", f"{kbps}k", out]
        times = {name: [] for name in commands}
        scores = {}
        for i in range(args.runs + 1):
            # Alternate order and skip the first timing of each encoder.
            for name in list(commands)[::1 if i % 2 == 0 else -1]:
                out.unlink(missing_ok=True)
                start = time.perf_counter()
                subprocess.run(commands[name], stdout=subprocess.DEVNULL, check=True)
                elapsed = time.perf_counter() - start
                if i:
                    times[name].append(elapsed)
                else:
                    y = pcm(out, channels)
                    scores[name] = {"si_sdr_db": si_sdr(x, y)}
                    if src.stem == "sweep":
                        scores[name]["tail_db"] = si_sdr(x[-2 * rate:], y[-2 * rate:])
        for name in commands:
            scores[name]["median_ms"] = round(1000 * statistics.median(times[name]), 2)
        print(json.dumps(dict(clip=src.name, kbps=kbps, threads=args.threads, runs=args.runs,
                              seconds=len(x) / rate, scores=scores)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--wav", type=Path, action="append", default=[])
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    if args.runs < 1 or args.threads < 1:
        parser.error("runs and threads must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.mp3"
        for name, signal in SIGNALS.items():
            src = Path(tmp) / (name + ".wav")
            subprocess.run(FFMPEG + ["-f", "lavfi", "-i", signal, src], check=True)
            compare(args, src, out)
        for src in args.wav:
            compare(args, src, out)
