"""Search for differences in SILK: silk_search.py VECTOR BBOPUS OUT.json [CASES [FIRST]]
Makes loud, tonal and saturating sounds, codes each with the installed libopus (6 to 20 kbit/s, narrow, medium and wide band, 10 to
60 ms, one and two channels; constant, variable, and with gaps), and decodes it twice: `bbopus decode --format f32` against libopus
(opus_decode_float), and once more with every tenth packet lost, the tool opus.vector (16 bits)
against libopus (rounded here: the 16-bit output of libopus has a limiter of its own).
Constant rates and gaps matter: there the encoder sends frames of one byte, which a decoder has to make up.
At the lowest constant rates the encoder may choose CELT; such files count only without losses, and there .5 steps are allowed
instead of .02, because CELT is computed in floating point and its made-up frames have another method (docs/opus.md).
Where the encoder changes the bandwidth it sends CELT frames for the joint, therefore losses may differ by one step.
libopus is used through its public functions only. Differences are in steps of 16 bits."""
import ctypes, json, os, random, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
import numpy as np

RATE = 48000
SOUNDS = ["dying tones", "chord", "square", "clipped sweep", "bursts", "words", "clicks", "clipped noise"]
P = ctypes.POINTER(ctypes.c_int)


def library():
    lib = ctypes.CDLL("libopus.so.0")
    lib.opus_encoder_create.restype = lib.opus_decoder_create.restype = ctypes.c_void_p
    lib.opus_get_version_string.restype = ctypes.c_char_p
    lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int32]
    lib.opus_decode_float.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int32, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.opus_encoder_destroy.argtypes = lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    return lib


def sound(kind, rng, n):
    t = np.arange(n) / RATE
    f = rng.uniform(80, 900)
    beat = rng.uniform(.15, .9)
    fall = np.exp(-(t % beat) * rng.uniform(2, 25))
    if kind == "dying tones":
        x = sum(rng.uniform(.3, 1) * np.sin(2 * np.pi * f * k * t) for k in (1, 1.5, 2, 3.01)) * fall
    elif kind == "chord":
        x = sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6)) for k in (1, 1.26, 1.5, 2))
    elif kind == "square":
        x = np.sign(np.sin(2 * np.pi * f * t)) * (fall if rng.random() < .5 else 1)
    elif kind == "clipped sweep":
        x = 3 * np.sin(2 * np.pi * (60 * t + rng.uniform(50, 400) * t * t))
    elif kind == "bursts":
        x = 2 * np.sin(2 * np.pi * f * t) * ((t % beat) < beat * rng.uniform(.2, .7))
    elif kind == "words":
        buzz = ((t * rng.uniform(80, 250) * (1 + .1 * np.sin(5 * t))) % 1) - .5
        x = 2 * buzz * np.maximum(0, np.sin(2 * np.pi * rng.uniform(.5, 3) * t)) * np.sin(2 * np.pi * f * t)
    elif kind == "clicks":
        x = 8 * np.exp(-(t % beat) * 400) * np.sin(2 * np.pi * 3 * f * t)
    else:
        x = np.random.default_rng(rng.randrange(1 << 30)).normal(0, 1.5, n) * fall
    noise = np.random.default_rng(rng.randrange(1 << 30)).normal(0, rng.choice([0, 1e-4, 3e-3, 3e-2]), n)
    return np.clip((x * rng.choice([.2, .7, 1, 2]) + noise) * 32767, -32768, 32767).astype("<i2")


def crc(b):
    c = 0
    for x in b:
        c = ((c << 8) & 0xffffffff) ^ TABLE[(c >> 24) ^ x]
    return c


TABLE = []
for i in range(256):
    c = i << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7) & 0xffffffff if c & 0x80000000 else (c << 1) & 0xffffffff
    TABLE.append(c)


def ogg(packets, channels, size):
    def page(flags, place, number, group):
        lace = b"".join(b"\xff" * (len(p) // 255) + bytes([len(p) % 255]) for p in group)
        h = b"OggS\0" + bytes([flags]) + struct.pack("<qIII", place, 7, number, 0) + bytes([len(lace)]) + lace + b"".join(group)
        return h[:22] + struct.pack("<I", crc(h)) + h[26:]
    out = [page(2, 0, 0, [b"OpusHead\x01" + bytes([channels]) + struct.pack("<HIhB", 0, RATE, 0, 0)]), page(0, 0, 1, [b"OpusTags" + bytes(8)])]
    for i in range(0, len(packets), 25):
        out.append(page(4 if i + 25 >= len(packets) else 0, min(i + 25, len(packets)) * size, 2 + i // 25, packets[i:i + 25]))
    return b"".join(out)


def compare(a, b, size, far):
    n = min(len(a), len(b))
    d = np.abs(a[:n] - b[:n]).max(axis=1) if n else np.zeros(1)
    bad = np.nonzero(d > far)[0]
    return dict(most=round(float(d.max()), 4), wrong_packets=len(set((bad // size).tolist())), first=[int(bad[0] // size), int(bad[0] % size)] if len(bad) else None, lengths_differ=len(a) != len(b))


def case(job):
    number, vector, tool, keep = job
    rng = random.Random(number)
    lib = library()
    kind = SOUNDS[number % len(SOUNDS)]
    band = ["narrow", "medium", "wide"][number // 8 % 3]
    ms = [10, 20, 40, 60][number // 24 % 4]
    channels = 1 + number // 96 % 2
    rate = rng.choice([6, 7, 8, 9, 10, 12, 14, 16, 20])
    mode = rng.choice(["constant", "variable", "gaps"])
    size = RATE * ms // 1000
    n = size * (6000 // ms)
    pcm = np.stack([sound(kind, rng, n) for _ in range(channels)], 1).tobytes()
    enc = lib.opus_encoder_create(RATE, channels, 2048, ctypes.byref(ctypes.c_int()))
    for name, value in ((4002, rate * 1000), (4008, {"narrow": 1101, "medium": 1102, "wide": 1103}[band]), (4024, 3001), (4006, int(mode != "constant")), (4016, int(mode == "gaps"))):
        assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), name, value) == 0
    # In every second round of 192 the encoder is made to change bandwidth, channels and rate every half second.
    restless = number // 192 % 2 == 1
    packets, states = [], []
    buf = ctypes.create_string_buffer(4000)
    for at in range(0, n, size):
        if restless and at // size % (500 // ms) == 0:
            for name, value in ((4002, rng.randrange(6, 21) * 1000), (4008, rng.choice([1101, 1102, 1103])), (4022, rng.choice([-1000, 1, channels]))):
                assert lib.opus_encoder_ctl(ctypes.c_void_p(enc), name, value) == 0
        got = lib.opus_encode(enc, pcm[at * 2 * channels:(at + size) * 2 * channels], size, buf, 4000)
        state = ctypes.c_uint32()
        lib.opus_encoder_ctl(ctypes.c_void_p(enc), 4031, ctypes.byref(state))
        packets.append(buf.raw[:got])
        states.append(state.value)
    lib.opus_encoder_destroy(enc)
    gone = [i > 3 and rng.random() < .1 for i in range(len(packets))]
    whole, holes = [], []
    a = lib.opus_decoder_create(RATE, channels, ctypes.byref(ctypes.c_int()))
    b = lib.opus_decoder_create(RATE, channels, ctypes.byref(ctypes.c_int()))
    f = np.zeros((size, channels), "<f4")
    for p, g in zip(packets, gone):
        assert lib.opus_decode_float(a, p, len(p), f.ctypes.data, size, 0) == size
        whole.append(f * 32768.0)
        assert lib.opus_decode_float(b, None if g else p, 0 if g else len(p), f.ctypes.data, size, 0) == size
        holes.append(np.clip(np.rint(f * 32768.0), -32768, 32767).astype(float))
    lib.opus_decoder_destroy(a)
    lib.opus_decoder_destroy(b)
    only_silk = all(p[0] >> 3 < 12 for p in packets)
    row = dict(case=number, sound=kind, band=band, ms=ms, channels=channels, kbps=rate, mode=mode, restless=restless, packets=len(packets), silk=sum(p[0] >> 3 < 12 for p in packets),
               short=sum(len(p) <= 2 or (p[0] & 3 == 3 and len(p) - p[2] <= 4) for p in packets), lost=sum(gone))
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        open(t + "/x.opus", "wb").write(ogg(packets, channels, size))
        with open(t + "/x.bit", "wb") as o:
            for p, z, g in zip(packets, states, gone):
                o.write(struct.pack(">II", 0 if g else len(p), z) + (b"" if g else p))
        subprocess.run([tool, "decode", "--format", "f32", "-o", t + "/x.wav", t + "/x.opus"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        d = open(t + "/x.wav", "rb").read()
        ours = np.frombuffer(d[d.index(b"data") + 8:], "<f4").reshape(-1, channels) * 32768.0
        if only_silk:
            subprocess.run([vector, t + "/x.bit", t + "/y", str(channels), str(size)], check=True, stderr=subprocess.DEVNULL)
            gaps = np.fromfile(t + "/y", "<i2").reshape(-1, channels).astype(float)
            row["with_losses"] = compare(gaps, np.concatenate(holes), size, 1.5)
        row["whole"] = compare(ours, np.concatenate(whole), size, .02 if only_silk else .5)
        if keep:
            for end in ("opus", "bit"):
                shutil.copy(f"{t}/x.{end}", f"{keep}/{number}.{end}")
    return row


def save(path, book):
    """One line for each case."""
    parts = [json.dumps(k) + ": " + (json.dumps(v) if k == "total" else "[\n" + ",\n".join(map(json.dumps, v)) + "\n]") for k, v in book.items()]
    open(path, "w").write("{\n" + ",\n".join(parts) + "\n}\n")


if __name__ == "__main__":
    vector, tool, book = sys.argv[1:4]
    count = int(sys.argv[4]) if len(sys.argv) > 4 else 384
    first = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    keep = os.environ.get("KEEP", "")
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(case, [(i, vector, tool, keep) for i in range(first, first + count)], chunksize=4))
    total = dict(libopus=library().opus_get_version_string().decode(), cases=len(rows), packets=sum(r["packets"] for r in rows), silk_packets=sum(r["silk"] for r in rows), files_with_short_frames=sum(r["short"] > 0 for r in rows))
    everything = rows
    for part, restless in (("whole", False), ("with_losses", False), ("whole", True), ("with_losses", True)):
        rows = [r for r in everything if part in r and r["restless"] == restless]
        total[part + (", restless" if restless else "")] = dict(files=len(rows), files_that_differ=sum(r[part]["wrong_packets"] > 0 or r[part]["lengths_differ"] for r in rows), wrong_packets=sum(r[part]["wrong_packets"] for r in rows), most=max((r[part]["most"] for r in rows), default=0))
        for r in [r for r in rows if r[part]["wrong_packets"] or r[part]["lengths_differ"]][:4]:
            print(part, {k: v for k, v in r.items() if k not in ("whole", "with_losses")}, r[part])
    print(json.dumps(total, indent=1))
    save(book, dict(total=total, cases=everything))
