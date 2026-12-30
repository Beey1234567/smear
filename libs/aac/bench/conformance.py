"""The conformance streams of MPEG-4 AAC from the FATE samples: conformance.py BBAAC DIR
DIR holds the .mp4 and .s16 files of https://fate-suite.ffmpeg.org/aac/. Prints what is refused, and for the others the
difference to the reference sound that belongs to the stream and to ffmpeg's decoder, in steps of 16 bit."""
import os, subprocess, sys
import numpy as np

exe, folder = sys.argv[1:3]
sound = lambda p: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-"], stdout=subprocess.PIPE).stdout, "<i2").astype(float)
out = "/dev/shm/conformance.wav"
for f in sorted(os.listdir(folder)):
    if not f.endswith(".mp4"): continue
    r = subprocess.run([exe, "decode", f"{folder}/{f}", "-o", out], capture_output=True, text=True)
    if r.returncode:
        print(f"{f:26} {r.stderr.strip()[:150]}")
        continue
    a, b = sound(f"{folder}/{f}"), sound(out)
    n = min(len(a), len(b))
    text = f"{f:26} decoded, {len(b)} samples (ffmpeg {len(a)}); against ffmpeg RMS {np.sqrt(((a[:n] - b[:n]) ** 2).mean()):.4f}, largest {np.abs(a[:n] - b[:n]).max():.0f}"
    ref = f"{folder}/{f[:-4]}.s16"
    if os.path.exists(ref):
        c = np.fromfile(ref, "<i2").astype(float)
        n = min(len(c), len(b))
        text += f"; against the reference ({len(c)}) RMS {np.sqrt(((c[:n] - b[:n]) ** 2).mean()):.4f}, largest {np.abs(c[:n] - b[:n]).max():.0f}"
    print(text)
