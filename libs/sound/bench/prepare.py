"""Makes the sounds for timing: prepare.py BBSOUND DIR WHAT

hour    hour.wav (speech, music under speech, speech), bed.wav (music), the halves h1.wav and h2.wav, and the lists for ffmpeg
half    half-s24.wav and half-f32.wav, the first half of the hour
talk    talk.wav and talk2.wav, one hour made of the recording RECORDING over and over"""
import os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../loud/bench"))
BB, D, WHAT = sys.argv[1:4]
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]


def run(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL)


if WHAT == "hour":
    import numpy as np
    from media import music, speech, write_wav
    g = np.random.default_rng(100)
    one = speech(g, 48000 * 60)
    two = music(np.random.default_rng(101), 48000 * 60) * 0.5
    three = speech(g, 48000 * 60)
    write_wav(f"{D}/hour.wav", [one, two + one * 0.5, three] * 20, "s16")
    write_wav(f"{D}/bed.wav", [two * 0.5] * 60, "s16")
    run(BB, "cut", f"{D}/hour.wav", "--to", "1800", "-o", f"{D}/h1.wav")
    run(BB, "cut", f"{D}/hour.wav", "--from", "1800", "-o", f"{D}/h2.wav")
    for k in (0, 32, 64, 256):
        with open(f"{D}/list{k or ''}.txt", "w") as f:
            for i in (1, 2):
                f.write(f"file '{D}/h{i}.wav'\n" + (f"option max_size {k * 1024}\n" if k else ""))
elif WHAT == "half":
    for k in ("s24", "f32"):
        run(*FF, "-i", f"{D}/h1.wav", "-c:a", f"pcm_{k}le", f"{D}/half-{k}.wav")
else:
    r = os.environ["RECORDING"]
    run(*FF, "-stream_loop", "-1", "-i", r, "-t", "3600", "-c:a", "pcm_s16le", f"{D}/talk.wav")
    run(*FF, "-stream_loop", "-1", "-i", r, "-ss", "100", "-t", "3600", "-c:a", "pcm_s16le", f"{D}/talk2.wav")
