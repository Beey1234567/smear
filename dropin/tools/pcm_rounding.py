#!/usr/bin/env python3
"""Diagnose the MP3 to WAV rounding difference in command 22.

Compare native and reference PCM with rounded, saturated float samples. Also
feed one identical float stream to FFmpeg with and without CPU optimizations
to isolate sample conversion from decoder arithmetic. This diagnostic never
changes the benchmark's output check.
"""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import tempfile

import numpy as np

from compat_check import ENV, executable, sha256


def rms(x):
    return float(np.sqrt(np.mean(x * x, dtype=np.float64)))


def nearest(x):
    return np.rint(np.clip(x * 32768, -32768, 32767))


def conversion(x, y):
    scaled = np.clip(x * 32768, -32768, 32767)
    error = y - nearest(x)
    return dict(nearest_mismatches=int(np.count_nonzero(error)),
                nearest_rms_lsb=rms(error),
                floor_mismatches=int(np.count_nonzero(y - np.floor(scaled))),
                bias_lsb=float(np.mean(y - scaled, dtype=np.float64)))


def comparison(native, reference):
    x, y = native
    a, b = reference
    return dict(float_rms=rms(x - a), float_peak=float(np.max(np.abs(x - a))),
                float_rms_lsb=rms((x - a) * 32768),
                s16_rms_lsb=rms(y - b), s16_peak_lsb=int(np.max(np.abs(y - b))),
                s16_mismatches=int(np.count_nonzero(y - b)),
                s16_vs_nearest_reference_float_rms_lsb=rms(y - nearest(a)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("smear", type=executable)
    parser.add_argument("input", type=Path)
    parser.add_argument("--ffmpeg", type=executable, default="ffmpeg")
    parser.add_argument("--ffprobe", type=executable, default="ffprobe")
    args = parser.parse_args()
    env = dict(ENV, SMEAR_SAY="1", SMEAR_FFMPEG=args.ffmpeg)
    decoders = {"native": [args.smear], "scalar": [args.ffmpeg, "-cpuflags", "0"],
                "default": [args.ffmpeg]}
    audio = {}
    layout = None
    with tempfile.TemporaryDirectory() as tmp:
        for label, command in decoders.items():
            audio[label] = []
            for fmt, dtype in (("f32le", "<f4"), ("s16le", "<i2")):
                wav = Path(tmp) / f"{label}-{fmt}.wav"
                codec = ["-c:a", "pcm_f32le"] if fmt == "f32le" else []
                result = subprocess.run([*command, "-y", "-i", args.input, *codec, wav],
                                        env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
                if result.returncode or (label == "native" and
                                        "done by smear: MP3 to WAV" not in result.stderr):
                    raise SystemExit(f"{label} conversion failed or fell back\n{result.stderr}")
                info = json.loads(subprocess.check_output([
                    args.ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries",
                    "stream=codec_name,sample_rate,channels", "-of", "json", wav]))["streams"][0]
                if info.pop("codec_name") != "pcm_" + fmt:
                    raise SystemExit(f"Unexpected WAV encoding in {wav}")
                raw = subprocess.check_output([args.ffmpeg, "-v", "error", "-i", wav,
                                               "-map", "0:a:0", "-c:a", "copy", "-f", fmt, "-"])
                data = np.frombuffer(raw, dtype=dtype).astype(np.float32, copy=False)
                info["samples"] = int(data.size)
                if not data.size or not np.isfinite(data).all() or (layout and layout != info):
                    raise SystemExit(f"Invalid or incompatible sample data in {wav}: {info}")
                layout = info
                audio[label].append(data)
    rounding = {label: conversion(*pair) for label, pair in audio.items()}
    differences = {label: comparison(audio["native"], audio[label])
                   for label in ("scalar", "default")}
    # Force planar float as at the MP3 decoder output. Both conversions see
    # the same samples, independent of any optimized MP3 decoder arithmetic.
    common_float = audio["default"][0]
    raw = common_float.tobytes()
    conversion_only = {}
    for label in ("scalar", "default"):
        pcm = subprocess.check_output([
            *decoders[label], "-v", "error", "-f", "f32le", "-ar", layout["sample_rate"],
            "-ac", str(layout["channels"]), "-i", "-", "-af", "aformat=sample_fmts=fltp",
            "-f", "s16le", "-"], input=raw)
        conversion_only[label] = conversion(common_float, np.frombuffer(pcm, dtype="<i2"))
    passed = (not conversion_only["scalar"]["nearest_mismatches"] and
              not rounding["native"]["nearest_mismatches"] and
              not rounding["scalar"]["nearest_mismatches"] and
              differences["scalar"]["s16_rms_lsb"] <= 0.05 and
              all(d["s16_vs_nearest_reference_float_rms_lsb"] <= 0.05
                  for d in differences.values()))
    version = subprocess.check_output([args.ffmpeg, "-version"], text=True).splitlines()[0]
    print(json.dumps(dict(input=args.input.name, machine=platform.machine(), version=version,
                          input_sha256=sha256(args.input), binary=sha256(Path(args.smear)),
                          reference=sha256(Path(args.ffmpeg)), probe=sha256(Path(args.ffprobe)),
                          layout=layout, rounding=rounding, native_vs=differences,
                          same_float_to_s16=conversion_only, unbiased_check_passed=passed), indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
