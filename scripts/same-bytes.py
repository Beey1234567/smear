#!/usr/bin/env python3
"""Whether the plain Blood tools write the same bytes on every machine.

  same-bytes.py BIN_DIR WORK_DIR OUT.txt

BIN_DIR holds bbmp4, bbgif, bbmkv, bbloud, bbhls and bbmp3. The inputs are made here, without ffmpeg and
without any library, from whole numbers and plain sums and products of doubles, so they are the same
everywhere. Each line of OUT.txt is a SHA-256, a size and what it belongs to: first the inputs, then for
each command its output and what it printed. Run it on two machines and compare the files with diff.

Needs only Python 3.8 or later; about 60 MB in WORK_DIR and half a minute.
"""
import hashlib, os, shutil, struct, subprocess, sys

# --- numbers


class Noise:
    def __init__(self, seed): self.s = seed

    def __call__(self, n):
        """A whole number from 0 to n - 1."""
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        return (self.s >> 33) % n


def sine(turns):
    """Sine of a number of turns by a polynomial, because libraries for it differ in the last bit."""
    x = turns - int(turns)
    x = x - 1.0 if x > 0.5 else x
    x = 0.5 - x if x > 0.25 else -0.5 - x if x < -0.25 else x
    x = x * 6.283185307179586
    y = x * x
    return x * (1.0 - y / 6.0 * (1.0 - y / 20.0 * (1.0 - y / 42.0 * (1.0 - y / 72.0 * (1.0 - y / 110.0)))))


# --- H.264 with uncompressed macroblocks, and silent AAC


class Bits:
    def __init__(self): self.b = []

    def u(self, v, n): self.b += [v >> i & 1 for i in range(n - 1, -1, -1)]

    def ue(self, v): self.u(v + 1, 2 * (v + 1).bit_length() - 1)

    def raw(self, data):
        while len(self.b) % 8: self.b.append(0)
        for x in data: self.u(x, 8)

    def nal(self, head):
        self.b.append(1)
        while len(self.b) % 8: self.b.append(0)
        out, zeros = bytearray([head]), 0
        for i in range(0, len(self.b), 8):
            x = int("".join(map(str, self.b[i:i + 8])), 2)
            if zeros >= 2 and x <= 3:
                out.append(3)
                zeros = 0
            out.append(x)
            zeros = zeros + 1 if x == 0 else 0
        return bytes(out)


W, H = 160, 96
MBS = W // 16 * (H // 16)


def sps():
    b = Bits()
    b.u(66, 8), b.u(0xC0, 8), b.u(30, 8), b.ue(0), b.ue(4), b.ue(2), b.ue(1), b.u(0, 1)
    b.ue(W // 16 - 1), b.ue(H // 16 - 1), b.u(1, 1), b.u(1, 1), b.u(0, 1), b.u(0, 1)
    return b.nal(0x67)


def pps():
    b = Bits()
    b.ue(0), b.ue(0), b.u(0, 2), b.ue(0), b.ue(0), b.ue(0), b.u(0, 3), b.ue(0), b.ue(0), b.ue(0), b.u(1, 1), b.u(0, 2)
    return b.nal(0x68)


def picture(i, group, noise):
    """Picture i: the first of each group whole, the others with three changed blocks."""
    b, key = Bits(), i % group == 0
    b.ue(0), b.ue(7 if key else 5), b.ue(0), b.u(i % group & 255, 8)
    if key: b.ue(i // group % 2), b.u(0, 2)
    else: b.u(0, 3)
    b.ue(0), b.ue(1)
    block = lambda k: bytes([40 + (k * 7 + i) % 150 + noise(8) for _ in range(256)] + [90 + (k + i) % 60] * 64 + [100 + k % 50] * 64)
    if key:
        for k in range(MBS): b.ue(25), b.raw(block(k))
    else:
        at = 0
        for k in sorted({noise(MBS), noise(MBS), noise(MBS)}):
            b.ue(k - at), b.ue(30), b.raw(block(k))
            at = k + 1
        if at < MBS: b.ue(MBS - at)
    return b.nal(0x65 if key else 0x41), key


SILENCE = bytes([0x21, 0x00, 0x49, 0x90, 0x02, 0x19, 0x00, 0x23, 0x80])
ASC = bytes([0x11, 0x90])


def movie(seconds, seed):
    noise = Noise(seed)
    pictures = [picture(i, 25, noise) for i in range(25 * seconds)]
    return [(struct.pack(">I", len(n)) + n, k) for n, k in pictures], [SILENCE] * (seconds * 48000 // 1024)


def avcc():
    s, p = sps(), pps()
    return bytes([1, 66, 0xC0, 30, 0xFF, 0xE1]) + struct.pack(">H", len(s)) + s + bytes([1]) + struct.pack(">H", len(p)) + p


# --- MP4


def box(name, *parts):
    d = b"".join(parts)
    return struct.pack(">I", 8 + len(d)) + name.encode() + d


def full(name, version, flags, *parts): return box(name, struct.pack(">I", version << 24 | flags), *parts)


def words(*v): return struct.pack(">%dI" % len(v), *v)


MATRIX = words(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)


def mp4(path, seconds, seed):
    pictures, sound = movie(seconds, seed)
    ftyp = box("ftyp", b"isom", words(512), b"isomiso2avc1mp41")
    media, places = [], ([], [])
    at = len(ftyp) + 8
    per = 48000 / 1024
    for s in range(seconds):
        for t, part in ((0, [p[0] for p in pictures[s * 25:(s + 1) * 25]]), (1, sound[int(s * per):int((s + 1) * per)])):
            places[t].append((at, len(part)))
            media += part
            at += sum(map(len, part))

    def table(t, sizes, step, entry, keys):
        runs = [(i + 1, n) for i, (_, n) in enumerate(places[t]) if i == 0 or n != places[t][i - 1][1]]
        return box("stbl", full("stsd", 0, 0, words(1), entry), full("stts", 0, 0, words(1, len(sizes), step)),
                   *([full("stss", 0, 0, words(len(keys), *keys))] if keys else []),
                   full("stsc", 0, 0, words(len(runs)), *[words(a, n, 1) for a, n in runs]),
                   full("stsz", 0, 0, words(0, len(sizes), *sizes)), full("stco", 0, 0, words(len(places[t]), *[a for a, _ in places[t]])))

    dinf = box("dinf", full("dref", 0, 0, words(1), full("url ", 0, 1)))
    avc1 = box("avc1", bytes(6) + struct.pack(">H", 1) + bytes(16) + struct.pack(">HH", W, H) + words(0x480000, 0x480000, 0) + struct.pack(">H", 1)
               + bytes(32) + struct.pack(">Hh", 24, -1), box("avcC", avcc()))
    dsi = bytes([5, len(ASC)]) + ASC
    dcd = bytes([4, 13 + len(dsi), 0x40, 0x15, 0, 0, 0]) + words(8000, 8000) + dsi
    es = bytes([0, 2, 0]) + dcd + bytes([6, 1, 2])
    mp4a = box("mp4a", bytes(6) + struct.pack(">H", 1) + bytes(8) + struct.pack(">HHI", 2, 16, 0) + words(48000 << 16), full("esds", 0, 0, bytes([3, len(es)]) + es))

    def trak(t, kind, scale, length, head, stbl):
        return box("trak", full("tkhd", 0, 3, words(0, 0, t + 1, 0, seconds * 1000, 0, 0, 0, 0 if t == 0 else 0x01000000), MATRIX, words(W << 16 if t == 0 else 0, H << 16 if t == 0 else 0)),
                   box("mdia", full("mdhd", 0, 0, words(0, 0, scale, length), struct.pack(">HH", 0x55C4, 0)), full("hdlr", 0, 0, words(0), kind, bytes(13)), box("minf", head, dinf, stbl)))

    keys = [i + 1 for i, p in enumerate(pictures) if p[1]]
    moov = box("moov", full("mvhd", 0, 0, words(0, 0, 1000, seconds * 1000, 0x10000), struct.pack(">H", 0x100), bytes(10), MATRIX, bytes(24), words(3)),
               trak(0, b"vide", 12800, 512 * len(pictures), full("vmhd", 0, 1, bytes(8)), table(0, [len(p[0]) for p in pictures], 512, avc1, keys)),
               trak(1, b"soun", 48000, 1024 * len(sound), full("smhd", 0, 0, bytes(4)), table(1, [len(x) for x in sound], 1024, mp4a, None)))
    open(path, "wb").write(ftyp + box("mdat", *media) + moov)


# --- Matroska


def el(number, *parts):
    d = b"".join(p if isinstance(p, bytes) else p.to_bytes(max(1, (p.bit_length() + 7) // 8), "big") for p in parts)
    n = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return n + (0x0100000000000000 | len(d)).to_bytes(8, "big") + d


def mkv(path, seconds, seed):
    pictures, sound = movie(seconds, seed)
    head = el(0x1A45DFA3, el(0x4286, 1), el(0x42F7, 1), el(0x42F2, 4), el(0x42F3, 8), el(0x4282, b"matroska"), el(0x4287, 4), el(0x4285, 2))
    info = el(0x1549A966, el(0x2AD7B1, 1000000), el(0x4D80, b"same-bytes"), el(0x5741, b"same-bytes"), el(0x4489, struct.pack(">d", seconds * 1000.0)))
    tracks = el(0x1654AE6B,
                el(0xAE, el(0xD7, 1), el(0x73C5, 1), el(0x83, 1), el(0x86, b"V_MPEG4/ISO/AVC"), el(0x63A2, avcc()), el(0xE0, el(0xB0, W), el(0xBA, H))),
                el(0xAE, el(0xD7, 2), el(0x73C5, 2), el(0x83, 2), el(0x86, b"A_AAC"), el(0x63A2, ASC), el(0xE1, el(0xB5, struct.pack(">d", 48000.0)), el(0x9F, 2))))
    # times in whole milliseconds, rounded, as other programs write them
    blocks = [(i * 40, 0, 1, *p) for i, p in enumerate(pictures)] + [((i * 1024 * 2000 + 48000) // 96000, 1, 2, x, True) for i, x in enumerate(sound)]
    clusters = {}
    for t, _, track, data, key in sorted(blocks, key=lambda b: b[:2]):
        clusters.setdefault(t // 1000, []).append(el(0xA3, bytes([0x80 | track]) + struct.pack(">hB", t % 1000, 0x80 if key else 0) + data))
    open(path, "wb").write(head + el(0x18538067, info, tracks, *[el(0x1F43B675, el(0xE7, c * 1000), *b) for c, b in sorted(clusters.items())]))


# --- sound and frames


def wav(path, kind, seconds, level, bursts, seed):
    """Chords that come and go with noise, and if asked a short loud burst every two seconds."""
    noise, out = Noise(seed), bytearray()
    size, full_scale = {"s16": (2, 32767.0), "s24": (3, 8388607.0), "f32": (4, 1.0)}[kind]
    for i in range(48000 * seconds):
        t = i / 48000.0
        swell = 0.55 + 0.45 * sine(t * 0.3)
        a = sine(t * 220.0) * 0.5 + sine(t * 331.0) * 0.3 + sine(t * 1870.0) * 0.1
        n = (noise(65536) - 32768) / 32768.0
        x, y = level * swell * (a + 0.05 * n), level * swell * (0.8 * a + 0.2 * sine(t * 97.0) - 0.05 * n)
        if bursts and i % 96000 < 2400: x, y = x + 0.75 * n, y + 0.7 * sine(t * 900.0)
        for v in (x, y):
            if kind == "f32": out += struct.pack("<f", v)
            else: out += int(v * full_scale + (0.5 if v >= 0 else -0.5)).to_bytes(size, "little", signed=True)
    fmt = struct.pack("<HHIIHH", 3 if kind == "f32" else 1, 2, 48000, 48000 * 2 * size, 2 * size, 8 * size)
    open(path, "wb").write(b"RIFF" + struct.pack("<I", 36 + len(out)) + b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(out)) + out)


def frames(path, w, h, n):
    noise, out = Noise(3), bytearray()
    for f in range(n):
        for y in range(h):
            for x in range(w):
                e = noise(9)
                inside = (x - 20 - 3 * f) ** 2 + (y - 45) ** 2 < 300
                out += bytes((230, 40 + e, 30)) if inside else bytes(((x * 3 // 2 + e) % 256, (y * 2 + f + e) % 256, (x + y + 60) % 256))
    open(path, "wb").write(out)


# --- the run


def main():
    if len(sys.argv) != 4: sys.exit(__doc__)
    tools, work, result = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    os.chdir(work)
    lines, bad = [], 0

    def note(data, what):
        lines.append("%s %9d  %s" % (hashlib.sha256(data).hexdigest(), len(data), what))

    mp4("a.mp4", 12, 1)
    mp4("b.mp4", 5, 2)
    mkv("a.mkv", 12, 1)
    wav("quiet.wav", "s16", 20, 0.2, False, 5)
    wav("bursts.wav", "s24", 20, 0.1, True, 6)
    wav("float.wav", "f32", 10, 0.3, True, 7)
    frames("f.rgb", 160, 90, 30)
    for name in sorted(os.listdir(".")): note(open(name, "rb").read(), "input " + name)

    def run(command, *outputs):
        nonlocal bad
        tool, *args = command.split()
        for o in outputs:
            if "/" in o: os.makedirs(os.path.dirname(o), exist_ok=True)
        p = subprocess.run([os.path.join(tools, tool), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        bad += p.returncode != 0
        note(p.stdout + p.stderr, "exit %d, printed by: %s" % (p.returncode, command))
        for o in outputs:
            if os.path.isdir(o):
                for name in sorted(os.listdir(o)): note(open(os.path.join(o, name), "rb").read(), "%s/%s" % (o, name))
            else: note(open(o, "rb").read() if os.path.exists(o) else b"", o)

    run("bbmp4 probe a.mp4 --packets")
    run("bbmp4 cut a.mp4 --from 2.5 --to 7.25 -o cut.mp4", "cut.mp4")
    run("bbmp4 audio a.mp4 -o sound.m4a", "sound.m4a")
    run("bbmp4 join a.mp4 b.mp4 -o join.mp4", "join.mp4")
    run("bbmp4 pack a.mp4 -o pack.mp4", "pack.mp4")
    run("bbmkv probe a.mkv --packets")
    run("bbmkv mp4 a.mkv -o from_mkv.mp4", "from_mkv.mp4")
    for form in ("ts", "fmp4"):
        os.mkdir(form)
        run("bbhls make a.mp4 --seconds 4 --%s -o %s" % (form, form), form)
        run("bbhls mp4 %s/index.m3u8 -o from_%s.mp4" % (form, form), "from_%s.mp4" % form)
    with open("a.ts", "wb") as f:
        for name in sorted(os.listdir("ts")):
            if name.endswith(".ts"): f.write(open("ts/" + name, "rb").read())
    note(open("a.ts", "rb").read(), "input a.ts, the segments of ts in one file")
    run("bbhls probe a.ts --packets")
    run("bbhls mp4 a.ts -o from_one_ts.mp4", "from_one_ts.mp4")
    for dither in ("none", "ordered", "diffusion"):
        for table in ("clip", "frame"):
            run("bbgif make --size 160x90 --fps 12 --in f.rgb --dither %s --table %s -o %s_%s.gif" % (dither, table, dither, table), "%s_%s.gif" % (dither, table))
    for name in ("quiet", "bursts", "float"):
        run("bbloud measure %s.wav" % name)
        run("bbloud level --to -16 --peak -1.5 %s.wav -o %s_level.wav" % (name, name), name + "_level.wav")
    run("bbloud level --to -23 --peak -1.5 quiet.wav -o quiet_gain.wav", "quiet_gain.wav")
    for name, rate in (("quiet", 128), ("bursts", 128), ("bursts", 320), ("float", 192)):
        run("bbmp3 encode %s.wav --bitrate %d -o %s_%d.mp3" % (name, rate, name, rate), "%s_%d.mp3" % (name, rate))
        for form in ("s16", "s24", "f32"):
            run("bbmp3 decode %s_%d.mp3 --format %s -o %s_%d_%s.wav" % (name, rate, form, name, rate, form), "%s_%d_%s.wav" % (name, rate, form))
    open(result, "w").write("\n".join(lines) + "\n")
    print(len(lines), "lines,", bad, "commands failed")
    sys.exit(bad > 0)


main()
