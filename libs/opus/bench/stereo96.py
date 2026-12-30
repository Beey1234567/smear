#!/usr/bin/env python3
"""Compare stereo WAV to Ogg Opus on generated signals. Requires NumPy and FFmpeg."""
import argparse
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
import wave

import numpy as np


RATE = 48000
N = RATE * 24 // 5  # One independent Opus encoding part per signal.


def signals():
    t = np.arange(N) / RATE
    rng = np.random.default_rng(32401)

    def tone(freq):
        return np.sin(2 * np.pi * freq * t)

    def noise(power):
        f = np.fft.rfftfreq(N, 1 / RATE)
        spectrum = np.fft.rfft(rng.normal(size=N))
        y = np.fft.irfft(spectrum * np.maximum(100, f) ** (-power / 2) * (f < 16000))
        return y / y.std()

    def stereo(left, right):
        x = np.column_stack([left, right])
        return np.rint(x * (28000 / np.max(abs(x)))).astype("<i2")

    yield "single", stereo(tone(833), tone(833))
    yield "opposed", stereo(tone(1291), -tone(1291))
    yield "sweep", stereo(tone(200 + 880 * t), tone(202 + 855 * t))
    yield "multiple", stereo(tone(721) + .3 * tone(5305), tone(501) + .4 * tone(7391))
    yield "pink", stereo(noise(1), noise(1))
    yield "brown", stereo(noise(2), noise(2))
    yield "hum", stereo(tone(50) + .08 * noise(1), tone(100) + .08 * noise(1))
    phase = np.cumsum(112 + 21 * tone(2.3) + 3 * tone(11)) / RATE
    buzz = sum(np.sin(2 * np.pi * k * phase) / k for k in range(1, 42))
    yield "buzz", stereo(buzz, np.roll(buzz, 17))
    shape = np.maximum(0, tone(4.1))
    voice = shape * (buzz - np.roll(buzz, 9))
    yield "voiced", stereo(voice + .014 * noise(1), np.roll(voice, 27) + .014 * noise(1))
    hiss = (.5 + .5 * tone(3.7)) ** 9
    yield "hiss", stereo(voice + hiss * noise(0), voice + hiss * noise(0))
    pulse = np.exp(-45 * (t % .237))
    yield "impacts", stereo(pulse * noise(1), np.roll(pulse, 72) * noise(1))
    yield "mixed", stereo(voice + .25 * noise(2) + .2 * pulse * noise(0),
                          np.roll(voice, 13) + .25 * noise(2) + .2 * pulse * noise(0))


def measure(engine, exe, repeats, source, path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SMEAR_")}
    if engine != "ffmpeg":
        env["PATH"] = "/nonexistent"
        env["SMEAR_USE"] = "ours"
    args = [exe, "-y", "-i", source, "-c:a", "libopus", "-b:a", "96k", path]
    durations = []
    for _ in range(repeats):
        path.unlink(missing_ok=True)
        start = time.monotonic()
        result = subprocess.run(args, env=env, stderr=subprocess.PIPE)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        durations.append(time.monotonic() - start)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-"])
    return np.frombuffer(raw, "<f4").reshape(-1, 2), statistics.median(durations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    engines = {"candidate": args.candidate.resolve(), "ffmpeg": "ffmpeg"}
    if args.previous:
        engines["previous"] = args.previous.resolve()
    clips = dict(signals())
    data = np.concatenate(list(clips.values()))
    original = data.astype(float).reshape(-1, N, 2) / 32768
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "in.wav"
        with wave.open(str(source), "wb") as wav:
            wav.setparams((2, 2, RATE, 0, "NONE", ""))
            wav.writeframes(data.tobytes())
        scores = {}
        for name, exe in engines.items():
            path = Path(folder) / (name + ".opus")
            decoded, elapsed = measure(name, exe, args.runs, source, path)
            if decoded.shape != data.shape:
                raise ValueError(f"{name} decoded {decoded.shape}, expected {data.shape}")
            residual = original - decoded.reshape(original.shape)
            scores[name] = 10 * np.log10((original ** 2).sum((1, 2)) / (residual ** 2).sum((1, 2)))
            size = path.stat().st_size
            rate = size * .008 * RATE / len(data)
            print(f"{name:10} {elapsed:.4f} s {len(data)} samples/ch {size} bytes {rate:.2f} kbit/s")
        print(f"{'SNR dB':10}", *(f"{e:>10}" for e in scores))
        for i, key in enumerate(clips):
            print(f"{key:10}", *(f"{v[i]:10.2f}" for v in scores.values()))


if __name__ == "__main__":
    main()
