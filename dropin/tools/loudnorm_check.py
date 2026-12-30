#!/usr/bin/env python3
"""Compare native one-pass loudnorm with FFmpeg, using only generated test signals."""

import argparse
from array import array
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave


CLEAN = {k: v for k, v in os.environ.items() if not k.startswith("SMEAR_") and k != "FFREPORT"}
FILTER = "loudnorm=I=-16:TP=-1.5:LRA=11"


def run(command, env=CLEAN):
    result = subprocess.run(command, capture_output=True, env=env)
    if result.returncode:
        raise RuntimeError(f"{command} failed\n{result.stderr.decode(errors='replace')}")
    return result


def signal(path, rate, channels, levels, hz=1000, bursts=False, partial=0):
    """Generate exact 100 ms steps. Impulses straddle successive 1.6 s worker boundaries."""
    frames = array("h")
    for db in levels:
        gain = 0 if db is None else 32767 * 10 ** (db / 20)
        for i in range(rate // 10):
            phase = math.tau * hz * i / rate
            frames.append(round(gain * math.sin(phase)))
            if channels >= 2:
                frames.append(round(gain * 0.65 * math.cos(phase)))
            if channels >= 3:
                frames.append(0)
    frames.extend([0] * (partial * channels))
    if bursts:
        for k, offset in enumerate((-5, 0, 9, -1, 3, 12)):
            i = (k + 1) * 8 * rate // 5 + offset
            ch = k % channels
            frames[i * channels + ch] = 30500
            frames[(i + rate // 40) * channels + ch] = -22000
    if sys.byteorder == "big":
        frames.byteswap()
    with wave.open(str(path), "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", ""))
        out.writeframes(frames.tobytes())


def metrics(path):
    info = run(["ffprobe", "-v", "error", "-show_entries",
                "stream=codec_name,channels,channel_layout,sample_rate,duration_ts", "-of", "json", path])
    stream, = json.loads(info.stdout)["streams"]
    # Read the input fields of the reference meter. This second normalization is discarded.
    measured = run(["ffmpeg", "-nostats", "-hide_banner", "-i", path, "-af", "loudnorm=print_format=json",
                    "-f", "null", "-"]).stderr
    meter = json.loads(measured[measured.rindex(b"{"):measured.rindex(b"}") + 1])
    samples = array("f")
    samples.frombytes(run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-"]).stdout)
    if sys.byteorder == "big":
        samples.byteswap()
    return stream, float(meter["input_i"]), float(meter["input_tp"]), samples


def check(bb, folder, key, rate, channels, levels, *, hz=1000, bursts=False, partial=0,
          codec="pcm_s16le", source="wav", effect=FILTER, ceiling=-1.5, minimum=40):
    wav = folder / f"{key}.wav"
    signal(wav, rate, channels, levels, hz, bursts, partial)
    src = wav
    if source != "wav":
        src = wav.with_suffix("." + source)
        run(["ffmpeg", "-v", "error", "-i", wav, src])
    args = ["-v", "error", "-y", "-i", src, "-af", effect, "-c:a", codec]
    ref, test = folder / f"{key}-ref.wav", folder / f"{key}-test.wav"
    run(["ffmpeg", *args, ref])
    result = run([bb, *args, test], dict(CLEAN, SMEAR_SAY="1"))
    assert b"done by smear" in result.stderr, result.stderr
    stream, il, tp, a = metrics(ref)
    other, measured, peak, b = metrics(test)
    assert stream == other, (key, stream, other)
    assert stream["sample_rate"] == "192000" and stream["channel_layout"] == ("mono" if channels == 1 else "stereo")
    assert len(a) == len(b) == stream["duration_ts"] * channels
    assert abs(il - measured) <= 0.2 and peak <= ceiling + 0.03 and abs(tp - peak) <= 0.15, (key, il, measured, tp, peak)

    # Compare the entire waveform and the gain envelope in 100 ms windows.
    errors = []
    energy = noise = 0.0
    hop = 19200 * channels
    for i in range(0, len(a), hop):
        x, y = a[i:i + hop], b[i:i + hop]
        power = sum(v * v for v in x)
        energy += power
        noise += sum((u - v) ** 2 for u, v in zip(x, y))
        if power > 1.e-8 * len(x):
            errors.append(abs(10 * math.log10(sum(v * v for v in y) / power)))
    snr = 10 * math.log10(energy / max(noise, 1.e-30))
    worst = max(errors)
    print(f"{key:12} {len(a) // channels:9d} frames  {measured:6.2f} LUFS  "
          f"{peak:6.2f} dBTP  SNR {snr:6.1f} dB  max level error {worst:.3f} dB")
    assert snr >= minimum and worst < 0.35, (key, snr, worst)


def handoffs(bb, folder):
    true = shutil.which("true")
    assert true
    env = dict(CLEAN, SMEAR_SAY="1", SMEAR_FFMPEG=true)
    for rate, channels, effect, args in [
        (22050, 1, FILTER, []), (48000, 3, FILTER, []), (48000, 1, FILTER, ["-ar", "48000"]),
        (48000, 1, FILTER, ["-ac", "2"]), (48000, 1, FILTER, ["-t", "0.5"]),
        (48000, 1, "loudnorm=dual_mono=true", []), (48000, 1, "loudnorm=measured_I=-21", []),
        (48000, 1, "loudnorm=print_format=json", []), (48000, 1, "loudnorm=I=-100", []),
        (48000, 1, "loudnorm,volume=2", []),
    ]:
        src, dst = folder / "unsupported.wav", folder / "out.wav"
        signal(src, rate, channels, [-20] * 6)
        p = run([bb, "-v", "error", "-y", "-i", src, "-af", effect, *args, dst], env)
        assert b"ffmpeg does it" in p.stderr and not dst.exists(), (rate, channels, effect, args, p.stderr)
    signal(src, 48000, 1, [], partial=63)
    p = run([bb, "-v", "error", "-y", "-i", src, "-af", FILTER, dst], env)
    assert b"too few samples for loudnorm" in p.stderr and not dst.exists(), p.stderr
    # The gain would keep dropping during the final flush. The reference clips
    # instead. Ensure this stays a handoff even if the request forces native mode.
    levels = [20 * math.log10(0.5 * (0.45 * math.cos(math.tau * 0.09 * i / 10) + 0.5) ** 4)
              for i in range(130)]
    signal(src, 48000, 1, levels, partial=1234)
    p = run([bb, "-v", "error", "-y", "-i", src, "-af", "loudnorm=I=-8:TP=-5:LRA=2", dst],
            dict(env, SMEAR_USE="ours"))
    assert b"sustained overload" in p.stderr and not dst.exists(), p.stderr
    print("unsupported inputs and options, tiny files and sustained overload handed off")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("smear", type=Path)
    bb = parser.parse_args().smear.resolve()
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        check(bb, folder, "steps", 48000, 1, [-28] * 45 + [-14] * 40 + [-35] * 25 + [-18] * 20, partial=937)
        check(bb, folder, "linked", 44100, 2, [-34] * 120, bursts=True, codec="pcm_f32le",
              effect="loudnorm=i=-19:tp=-2:lra=7", ceiling=-2, minimum=35)
        check(bb, folder, "silence", 32000, 1, [None] * 50 + [-11] * 70, codec="pcm_s24le")
        check(bb, folder, "high", 32000, 2, [-25] * 60, hz=15040, source="flac", effect="loudnorm", ceiling=-2)
        check(bb, folder, "short", 44100, 1, [-16] * 5 + [-38] * 10, partial=7)
        check(bb, folder, "mp3", 48000, 2, [-32] * 50 + [-18] * 65, hz=730, source="mp3")
        handoffs(bb, folder)


if __name__ == "__main__":
    main()
