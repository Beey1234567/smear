"""Files made by hand to cost time or memory: hostile.py BBFLAC OUT.json
Prints for each the exit status, seconds, peak memory and the message."""
import json, os, struct, subprocess, sys, tempfile, time

BB, OUT = os.path.abspath(sys.argv[1]), sys.argv[2]


def crc8(b):
    c = 0
    for x in b:
        c ^= x
        for _ in range(8): c = (c << 1 ^ 7) & 255 if c & 128 else c << 1
    return c


TABLE = []
for x in range(256):
    c = x << 8
    for _ in range(8): c = (c << 1 ^ 0x8005) & 0xFFFF if c & 0x8000 else c << 1
    TABLE.append(c)


def crc16(b):
    c = 0
    for x in b: c = (c << 8 & 0xFFFF) ^ TABLE[c >> 8 ^ x]
    return c


def number(v):
    if v < 128: return bytes([v])
    if v < 2048: return bytes([0xC0 | v >> 6, 128 | v & 63])
    if v < 65536: return bytes([0xE0 | v >> 12, 128 | v >> 6 & 63, 128 | v & 63])
    return bytes([0xF0 | v >> 18, 128 | v >> 12 & 63, 128 | v >> 6 & 63, 128 | v & 63])


def info(channels, depth, total, rate=44100, block=65535):
    return struct.pack(">HH", block, block) + bytes(6) + (rate << 44 | channels - 1 << 41 | depth - 1 << 36 | total).to_bytes(8, "big") + bytes(16)


def start(channels, depth, total=0, block=65535, more=b""):
    return b"fLaC" + (b"\x80" if not more else b"\0") + b"\0\0\x22" + info(channels, depth, total, block=block) + more


def head(n, channels, k):
    h = b"\xff\xf8\x70" + bytes([channels - 1 << 4]) + number(k) + struct.pack(">H", n - 1)
    return h + bytes([crc8(h)])


def frame(n, channels, k, body):
    f = head(n, channels, k) + body
    return f + struct.pack(">H", crc16(f))


def wav(chunks): return b"RIFF\xff\xff\xff\xffWAVE" + b"".join(chunks)


FMT = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 2, 44100, 176400, 4, 16)
flat = b"".join(frame(65535, 8, k, (b"\0" + b"\x12\x34\x56\x78") * 8) for k in range(300))
verbatim = head(65535, 8, 0) + b"\x02"
CASES = {
    "300 frames of 48 bytes, each 2 MB of sound": start(8, 32) + flat,
    "2^36 - 1 samples promised, one frame there": start(8, 32, 2**36 - 1) + flat[:51],
    "a frame whose first number never ends, 40 MB of zeros": start(1, 16) + head(4096, 1, 0) + b"\x10\0\0\0" + bytes(40_000_000),
    "the same with good frame headers all over the zeros": start(1, 16) + (head(4096, 1, 0) + b"\x10\0\0\0" + bytes(2000)) * 10000,
    "40 MB of good headers of large frames, 11 bytes apart": start(8, 32) + frame(65535, 8, 0, b"\0\0\0\0\0" * 8) + verbatim * 4_000_000,
    "40 MB of bytes that begin like a frame": start(2, 16) + b"\xff\xf8" * 20_000_000,
    "40 MB of 0xFF": start(2, 16) + b"\xff" * 40_000_000,
    "200,000 frames of one sample": start(1, 16, block=1) + b"".join(frame(1, 1, k, b"\0\0\1") for k in range(200_000)),
    "a million empty blocks in front": start(2, 16, more=b"\1\0\0\0" * 1_000_000 + b"\x81\0\0\0"),
    "four million empty tags": start(2, 16, more=b"\x84" + (16_000_012).to_bytes(3, "big") + bytes(4) + struct.pack("<I", 4_000_000) + bytes(16_000_004)),
    "a tag that is longer than its block": start(2, 16, more=b"\x84\0\0\x0c" + bytes(4) + b"\1\0\0\0\xff\xff\xff\xff"),
    "an ID3 tag longer than the file": b"ID3\4\0\0\x7f\x7f\x7f\x7f" + bytes(100),
    "no sound at all": start(2, 16),
    "WAV: a million chunks": wav([FMT] + [b"abcd\0\0\0\0"] * 1_000_000),
    "WAV: 4 GB promised in 1 MB": wav([FMT, b"data\xfe\xff\xff\xff", bytes(1_000_000)]),
    "WAV: a text chunk of 40 MB": wav([FMT, b"LIST" + struct.pack("<I", 40_000_004) + b"INFO" + b"INAM\0\0\0\0" * 5_000_000, b"data\4\0\0\0\1\2\3\4"]),
    "WAV: 100,000 texts": wav([FMT, b"LIST" + struct.pack("<I", 1_000_004) + b"INFO" + b"ICMT\2\0\0\0a\0" * 100_000, b"data\4\0\0\0\1\2\3\4"]),
    "WAV: 40 MB of noise": wav([FMT, b"data\xff\xff\xff\xff", os.urandom(40_000_000)]),
}
rows = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
    for name, data in CASES.items():
        open(f"{d}/in", "wb").write(data)
        cmd = [BB, "encode" if name.startswith("WAV") else "decode", f"{d}/in", "-o", f"{d}/out"]
        a = time.perf_counter()
        p = subprocess.Popen(["/usr/bin/time", "-f", "%M", *cmd], stderr=subprocess.PIPE)
        said = p.stderr.read().decode(errors="replace").splitlines()
        code, s = p.wait(), time.perf_counter() - a
        size = os.path.getsize(f"{d}/out") if os.path.exists(f"{d}/out") else None
        r = dict(case=name, bytes=len(data), exit=code, seconds=round(s, 3), mb=round(int(said[-1]) / 1024, 1), output=size, said=" | ".join(x for x in said[:-1] if not x.startswith("Command exited"))[:200])
        r["bad"] = code not in (0, 1) or s > 5 or r["mb"] > 256 or (code == 1) != (size is None)
        rows.append(r)
        print("BAD " if r["bad"] else "    ", f"{name:58} exit {code} {s:6.3f} s {r['mb']:6.1f} MB  out {size}  {r['said'][:110]}", flush=True)
        if size is not None: os.remove(f"{d}/out")
json.dump(rows, open(OUT, "w"), indent=1)
