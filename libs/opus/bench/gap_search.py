"""Gaps in CELT and hybrid files: gap_search.py VECTOR OPUS_DEMO BBOPUS OUT.json [CASES [FIRST]]
Codes the sounds of silk_search.py in CELT and hybrid mode with the installed libopus, drops 5 to 60 % of the packets, alone and in
runs, and decodes with the tool opus.vector, with libopus and with the program of the RFC. Given is the noise against libopus in
dB below the sound, over the whole file. Made-up CELT frames come from a filter computed in floating point, so equal is about
-70 dB there; `far` counts the files above -40 dB.
A second part takes whole files of 20 to 40 s with silences, which the encoder sends as frames of one byte (DTX), and compares
`bbopus decode --format f32` with libopus: the largest difference in steps of 16 bits. There the blocks of bbopus matter."""
import ctypes, json, random, struct, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from silk_search import RATE, SOUNDS, library, ogg, save, sound

SIZES = [960, 480, 240, 120]


def case(job):
    number, vector, demo = job
    rng = random.Random(number + 77)
    lib = library()
    hybrid = number % 3 == 2
    size = SIZES[number // 3 % (2 if hybrid else 4)]
    channels = 1 + number // 24 % 2
    kind = SOUNDS[number // 48 % len(SOUNDS)]
    n = size * (3 * RATE // size)
    pcm = np.stack([sound(kind, rng, n) // rng.choice([2, 3, 8]) for _ in range(channels)], 1).astype("<i2").tobytes()
    enc = lib.opus_encoder_create(RATE, channels, 2048 if hybrid else 2051, ctypes.byref(ctypes.c_int()))
    rate = rng.choice([24000, 28000, 32000] if hybrid else [24000, 48000, 96000]) * channels
    for name, value in ((4002, rate), (4008, rng.choice([1104, 1105])), (4024, 3001 if hybrid else 3002)):
        assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), name, value) == 0
    buf = ctypes.create_string_buffer(4000)
    packets = []
    for at in range(0, n, size):
        got = lib.opus_encode(enc, pcm[at * 2 * channels:(at + size) * 2 * channels], size, buf, 4000)
        packets.append(buf.raw[:got])
    share, run = rng.choice([(.05, 1), (.1, 1), (.3, 1), (.6, 1), (.03, 5), (.01, 30)])
    gone, left = [], 0
    for i in range(len(packets)):
        if left == 0 and i > 2 and rng.random() < share:
            left = rng.randint(1, run)
        gone.append(left > 0)
        left = max(left - 1, 0)
    a = lib.opus_decoder_create(RATE, channels, ctypes.byref(ctypes.c_int()))
    f, parts = np.zeros((size, channels), "<f4"), []
    for p, g in zip(packets, gone):
        assert lib.opus_decode_float(a, None if g else p, 0 if g else len(p), f.ctypes.data, size, 0) == size
        parts.append(np.clip(np.rint(f * 32768.0), -32768, 32767))
    theirs = np.concatenate(parts).astype(float)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        with open(t + "/x.bit", "wb") as o:
            for p, g in zip(packets, gone):
                o.write(struct.pack(">II", 0 if g else len(p), 0) + (b"" if g else p))
        subprocess.run([vector, t + "/x.bit", t + "/a", str(channels), str(size)], check=True, stderr=subprocess.DEVNULL)
        subprocess.run([demo, "-d", str(RATE), str(channels), t + "/x.bit", t + "/b"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ours, rfc = (np.fromfile(t + x, "<i2").reshape(-1, channels).astype(float) for x in ("/a", "/b"))
    level = np.sqrt((theirs ** 2).mean()) + 1e-9

    def db(x):
        m = min(len(x), len(theirs))
        return round(float(20 * np.log10(np.sqrt(((x[:m] - theirs[:m]) ** 2).mean()) / level + 1e-7)), 1)
    return dict(case=number, sound=kind, mode="hybrid" if all(12 <= p[0] >> 3 < 16 for p in packets) else "CELT" if all(p[0] >> 3 >= 16 for p in packets) else "mixed",
                size=size, channels=channels, packets=len(packets), lost=sum(gone), ours_db=db(ours), rfc_db=db(rfc), length_equal=len(ours) == len(theirs))


def silences(job):
    number, tool = job
    rng = random.Random(number + 5)
    lib = library()
    size, channels = SIZES[number % 2], 1 + number // 6 % 2
    app, band, rate, signal, mode = [(2048, 1105, 28000, 3001, "hybrid"), (2048, 1104, 24000, 3001, "hybrid"), (2049, 1105, 48000, 3002, "CELT")][number // 2 % 3]
    n = size * (rng.choice([20, 40]) * RATE // size)
    on = np.arange(n) // RATE // rng.choice([1, 2, 5]) % 3 == 0
    noise = np.random.default_rng(number).normal(0, rng.choice([0, 1, 5]), n)
    pcm = np.stack([(sound(SOUNDS[number // 12 % len(SOUNDS)], rng, n) // 2 * on + noise).astype("<i2") for _ in range(channels)], 1).tobytes()
    enc = lib.opus_encoder_create(RATE, channels, app, ctypes.byref(ctypes.c_int()))
    for name, value in ((4002, rate * channels), (4008, band), (4024, signal), (4016, 1)):
        assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), name, value) == 0
    dec = lib.opus_decoder_create(RATE, channels, ctypes.byref(ctypes.c_int()))
    buf, f, packets, parts = ctypes.create_string_buffer(4000), np.zeros((size, channels), "<f4"), [], []
    for at in range(0, n, size):
        got = lib.opus_encode(enc, pcm[at * 2 * channels:(at + size) * 2 * channels], size, buf, 4000)
        packets.append(buf.raw[:got])
        assert lib.opus_decode_float(dec, packets[-1], got, f.ctypes.data, size, 0) == size
        parts.append(f * 32768.0)
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        open(t + "/x.opus", "wb").write(ogg(packets, channels, size))
        subprocess.run([tool, "decode", "--format", "f32", "-o", t + "/x.wav", t + "/x.opus"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        d = open(t + "/x.wav", "rb").read()
    x = np.frombuffer(d[d.index(b"data") + 8:], "<f4").reshape(-1, channels) * 32768.0
    y = np.concatenate(parts)
    return dict(case=number, mode=mode, size=size, channels=channels, packets=len(packets), short=sum(len(p) <= 2 for p in packets), length_equal=len(x) == len(y), most=round(float(np.abs(x[:len(y)] - y[:len(x)]).max()), 3))


if __name__ == "__main__":
    vector, demo, tool, book = sys.argv[1:5]
    count = int(sys.argv[5]) if len(sys.argv) > 5 else 768
    first = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(case, [(i, vector, demo) for i in range(first, first + count)], chunksize=4))
        quiet = list(pool.map(silences, [(i, tool) for i in range(first, first + 96)]))
    total = {}
    for mode in ("CELT", "hybrid", "mixed"):
        r = [x for x in rows if x["mode"] == mode and x["lost"]]
        if r:
            total[mode] = dict(files=len(r), lost=sum(x["lost"] for x in r), lengths_equal=all(x["length_equal"] for x in r), ours_median_db=float(np.median([x["ours_db"] for x in r])), ours_worst_db=max(x["ours_db"] for x in r),
                               ours_far=sum(x["ours_db"] > -40 for x in r), rfc_median_db=float(np.median([x["rfc_db"] for x in r])), rfc_worst_db=max(x["rfc_db"] for x in r))
    for mode in ("hybrid", "CELT"):
        r = [x for x in quiet if x["mode"] == mode]
        total["silences, " + mode] = dict(files=len(r), packets=sum(x["packets"] for x in r), short=sum(x["short"] for x in r), lengths_equal=all(x["length_equal"] for x in r), most=max(x["most"] for x in r), median=float(np.median([x["most"] for x in r])))
    print(json.dumps(total, indent=1))
    for x in sorted(rows, key=lambda x: -x["ours_db"])[:8]:
        print(x)
    save(book, dict(total=total, cases=rows, silences=quiet))
