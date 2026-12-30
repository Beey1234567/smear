"""Check MP3 VBR structure, decoding and speed against FFmpeg/libmp3lame.

python3 libs/mp3/bench/vbr.py ./bbmp3 --validate
python3 libs/mp3/bench/vbr.py ./bbmp3 --wav media/song.wav --quality 0 3 6 9 --runs 5
"""
import argparse
import concurrent.futures
import itertools
import json
import statistics
import struct
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from cbr import FFMPEG, SIGNALS, pcm, si_sdr
from lame_tag import check_lame_crc

RATES = (44100, 48000, 32000)
KBPS = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
FORMATS = ("pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le")
LENGTHS = (0, 1, 94, 95, 96, 575, 576, 1151, 1152, 1153, 1247, 1248, 300001, 590130, 887221)


def make_signals(directory):
    paths = []
    for key, expression in SIGNALS.items():
        path = directory / f"{key}.wav"
        subprocess.run(FFMPEG + ["-f", "lavfi", "-i", expression, path], check=True)
        paths.append(path)

    # A changing harmonic source with irregularly overlapping bursts of filtered, independent noise.
    rng = np.random.default_rng(291)
    rate = 48000
    t = np.arange(rate * 8) / rate

    def noise(low, high):
        f = np.fft.rfftfreq(len(t), 1 / rate)
        spectrum = np.fft.rfft(rng.normal(size=len(t)))
        spectrum *= ((f >= low) & (f < high)) / (1 + (f / 1500) ** 1.5)
        x = np.fft.irfft(spectrum)
        return x / np.max(np.abs(x))

    def put(name, x):
        path = directory / f"{name}.wav"
        with wave.open(str(path), "wb") as out:
            out.setparams((2, 2, rate, 0, "NONE", ""))
            out.writeframes(np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes())
        paths.append(path)

    phase = np.cumsum(2 * np.pi * (160 + 40 * np.sin(2 * np.pi * 1.2 * t)) / rate)
    voice = sum(np.sin(k * phase) / (1 + .06 * k * k) for k in range(1, 26))
    voice *= .125 * (1 + np.sin(2 * np.pi * 4 * t)) * (np.sin(2 * np.pi * .6 * t) > -.5)
    hiss = np.column_stack([noise(40, 14000), noise(300, 16000)])
    put("transient", voice[:, None] + .25 * np.exp(-12 * (t % .22))[:, None] * hiss)
    clicks = np.zeros_like(hiss)
    clicks[::rate // 3, 0] = .9
    clicks[::rate // 5, 1] = .8
    put("clicks", clicks)
    return paths


def check_xing(raw, rate, channels, samples, quality):
    check_lame_crc(raw)
    off = 21 if channels == 1 else 36
    tag, flags, frames, size = struct.unpack_from(">4sIII", raw, off)
    assert tag == b"Xing" and flags == 15 and size == len(raw)
    assert struct.unpack_from(">I", raw, off + 116)[0] == 100 - quality * 10
    delay, pad = divmod(int.from_bytes(raw[off + 141:off + 144], "big"), 4096)
    assert delay + pad + samples == frames * 1152
    pos, starts, rates = 0, [], set()
    while pos < size:
        word = struct.unpack_from(">I", raw, pos)[0]
        assert word >> 16 == 0xFFFB and RATES[(word >> 10) & 3] == rate
        assert (1 if (word >> 6) & 3 == 3 else 2) == channels
        kbps = KBPS[(word >> 12) & 15]
        assert kbps
        if pos:
            rates.add(kbps)
            starts.append(pos)
        pos += 144000 * kbps // rate + ((word >> 9) & 1)
    assert pos == size and len(starts) == frames
    toc = bytes([0] + [starts[frames * i // 100] * 256 // size for i in range(1, 100)])
    assert raw[off + 16:off + 116] == toc
    return sorted(rates)


def validate(bb, sources):
    def one(job):
        i, (rate, channels, q, samples) = job
        with tempfile.TemporaryDirectory() as tmp:
            wav, mp3, back = (Path(tmp) / name for name in ("in.wav", "out.mp3", "back.wav"))
            # Include isolated clicks in short files, which used to be mistaken for elementary video streams.
            src = sources[-1] if samples < 1500 and i % 3 == 0 else sources[i % len(sources)]
            subprocess.run(FFMPEG + ["-stream_loop", "-1", "-i", src, "-ar", str(rate), "-ac", str(channels),
                                     "-af", f"aresample={rate},atrim=end_sample={samples}",
                                     "-c:a", FORMATS[i % len(FORMATS)], wav], check=True)
            cmd = [bb, "encode", wav, "-o", mp3, "--quality", str(q), "--threads"]
            result = json.loads(subprocess.check_output(cmd + ["1"]))
            data = mp3.read_bytes()
            assert result["samples"] == samples and result["bytes"] == len(data)
            check_xing(data, rate, channels, samples, q)
            subprocess.check_output(cmd + ["4"])
            assert mp3.read_bytes() == data
            note = json.loads(subprocess.check_output([bb, "decode", mp3, "--format", "f32", "-o", back]))
            assert note["samples"] == samples and note["lost_granules"] == 0 and note["junk_bytes"] == 0
            native = np.frombuffer(back.read_bytes(), "<f4", offset=56)
            assert native.size == channels * samples
            worst = 0.0
            for cmd in (FFMPEG + ["-i", mp3, "-f", "f32le", "-"], ["mpg123", "-q", "-e", "f32", "-s", mp3]):
                result = subprocess.run(cmd, capture_output=True, check=True)
                assert not result.stderr, (job, result.stderr)
                audio = np.frombuffer(result.stdout, "<f4")
                assert audio.size == native.size, (job, cmd[0], audio.size, native.size)
                error = float(np.max(np.abs(native - audio), initial=0))
                assert error < 2 / 32768, (job, cmd[0], error)
                worst = max(error, worst)
            return worst

    cases = itertools.product(RATES, (1, 2), range(10), LENGTHS)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        errors = list(pool.map(one, enumerate(cases)))
    print(json.dumps(dict(passed=len(errors), worst_decoder_difference=max(errors))))


def compare(args, wav, mp3):
    with wave.open(str(wav)) as info:
        channels, rate, samples = info.getnchannels(), info.getframerate(), info.getnframes()
    x = pcm(wav, channels)
    for q in args.quality:
        commands = {
            "native": [args.encoder, "encode", wav, "--quality", str(q), "--threads", str(args.threads), "-o", mp3],
            "lame": FFMPEG + ["-i", wav, "-c:a", "libmp3lame", "-q:a", str(q), mp3],
        }
        times = {k: [] for k in commands}
        scores = {}
        for i in range(args.runs + 1):
            for name in list(commands)[::1 if i % 2 == 0 else -1]:
                mp3.unlink(missing_ok=True)
                start = time.perf_counter()
                subprocess.run(commands[name], check=True, stdout=subprocess.DEVNULL)
                elapsed = time.perf_counter() - start
                if i:
                    times[name].append(elapsed)
                else:
                    scores[name] = dict(si_sdr_db=si_sdr(x, pcm(mp3, channels)),
                                        kbps=round(8 * mp3.stat().st_size * rate / samples / 1000, 2))
                    if name == "native":
                        scores[name]["frame_kbps"] = check_xing(mp3.read_bytes(), rate, channels, samples, q)
        for name in commands:
            scores[name]["median_ms"] = round(1000 * statistics.median(times[name]), 2)
        print(json.dumps(dict(clip=wav.name, quality=q, threads=args.threads, runs=args.runs,
                              seconds=samples / rate, scores=scores)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder")
    parser.add_argument("--wav", type=Path, action="append", default=[])
    parser.add_argument("--quality", type=int, nargs="+", default=[0], choices=range(10))
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.runs < 1 or args.threads < 1:
        parser.error("runs and threads must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        sources = make_signals(Path(tmp))
        if args.validate:
            validate(args.encoder, sources)
        else:
            for wav in sources + args.wav:
                compare(args, wav, Path(tmp) / "out.mp3")
