"""Writes DTS core frames that follow ETSI TS 102 114 and use what ffmpeg's encoder never does: vectors, prediction, transients, joint
bands, sums and differences, every code book, both filters, both LFE rates, all lengths, check words, time stamps. For tests only: the
numbers are random or given, no sound is analysed."""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
sys.dont_write_bytecode = True
import spec

CHOICES = [0, 1, 3, 3, 3, 3, 7, 7, 7, 7, 7]
LEVELS = [0, 3, 5, 7, 9, 13, 17, 25, 33, 65, 129]
BLOCK = [0, 7, 10, 12, 13, 15, 17, 19]
MODE_CHANNELS = [1, 2, 2, 2, 2, 3, 3, 4, 4, 5]
RATES = {8000: 1, 16000: 2, 32000: 3, 11025: 6, 22050: 7, 44100: 8, 12000: 11, 24000: 12, 48000: 13}


class Bits:
    def __init__(self):
        self.v, self.n = 0, 0

    def put(self, v, n):
        assert 0 <= v < 1 << n, (v, n)
        self.v, self.n = self.v << n | v, self.n + n

    def bytes(self, size=None):
        n = -self.n % 8
        b = (self.v << n).to_bytes((self.n + n) // 8, "big")
        assert size is None or len(b) <= size, (len(b), size)
        return b if size is None else b + bytes(size - len(b))


class Books:
    def __init__(self, text):
        self.code = {n: {v: (c, l) for v, l, c in rows} for n, rows in spec.tables(text)["books"].items()}

    def put(self, b, name, v):
        b.put(*self.code[name][v])


class Channel:
    """The header fields of one channel."""
    def __init__(self, r=None, n=5, c=0, rich=True):
        self.bands, self.vectors, self.joint, self.tmode, self.scale, self.abits = 32, 32, 0, 3, 6, 6
        self.choice, self.adjust = CHOICES[:], [0] * 11
        if r:
            self.bands = r.randint(2, 32)
            self.vectors = r.randint(1, 32)
            self.joint = r.randint(1, c) if c and r.random() < 0.4 and rich else 0
            self.tmode, self.scale, self.abits = r.randint(0, 3), r.randint(0, 6), r.randint(0, 6)
            self.choice = [0] + [r.randint(0, CHOICES[a]) for a in range(1, 11)]
            self.adjust = [r.randint(0, 3) for _ in range(11)]


def set_header(b, chans, crc):
    for f, n, less in (("bands", 5, 2), ("vectors", 5, 1), ("joint", 3, 0), ("tmode", 2, 0), ("scale", 3, 0), ("abits", 3, 0)):
        for c in chans:
            b.put(getattr(c, f) - less, n)
    for a in range(1, 11):
        for c in chans:
            b.put(c.choice[a], 1 if a == 1 else 2 if a < 6 else 3)
    for a in range(1, 11):
        for c in chans:
            if c.choice[a] < CHOICES[a]:
                b.put(c.adjust[a], 2)
    if crc:
        b.put(0x1234, 16)


def put_scale(books, b, book, v, last):
    if book < 5:
        books.put(b, "S" + "ABCDE"[book] + "129", v - last)
    else:
        b.put(v, book + 1)
    return v


def quantity(books, b, c, a, q):
    """Eight numbers with ABITS a."""
    if a == 0:
        return
    if a <= 10 and c.choice[a] < CHOICES[a]:
        for v in q:
            books.put(b, "ABCDEFG"[c.choice[a]] + str(LEVELS[a]), v)
    elif a <= 7:
        for i in (0, 4):
            code = 0
            for v in reversed(q[i:i + 4]):
                code = code * LEVELS[a] + v + LEVELS[a] // 2
            b.put(code, BLOCK[a])
    else:
        for v in q:
            b.put(v & (1 << a - 3) - 1, a - 3)


def most(c, a):
    """The largest size of a number with ABITS a."""
    if a == 0:
        return 0
    if a <= 7 or (a <= 10 and c.choice[a] < CHOICES[a]):
        return LEVELS[a] // 2
    return (1 << a - 4) - 1


def random_side(r, chans, parts, quiet, top=26, predict=0.2, vq=True):
    """What the side information of a subframe says, by chance. `quiet` is the highest scale factor in 6 bit steps."""
    out = []
    for c in chans:
        s = dict(predicted=[r.random() < predict for _ in range(c.bands)], predictor=[r.randrange(4096) for _ in range(c.bands)])
        v = min(c.vectors, c.bands)
        lo, hi = (1, 12) if c.abits < 5 else (0, min(top, 15 if c.abits == 5 else 26))
        s["abits"] = [r.randint(lo, hi) for _ in range(c.vectors)]
        s["tmode"] = [r.randrange(4) if parts > 1 and s["abits"][n] and r.random() < 0.5 else 0 for n in range(c.vectors)]
        s["tmode"] = [t if t < parts else 0 for t in s["tmode"]]
        limit = quiet * 2 if c.scale == 6 else quiet
        s["scales"] = [[r.randint(0, limit) for _ in range(2)] for _ in range(max(c.bands, c.vectors))]
        s["joint_book"] = r.randint(0, 5)
        s["joint"] = [r.randint(-20, 8) if s["joint_book"] < 5 else r.randint(0, 12) for _ in range(32)]
        out.append(s)
    return out


def side(books, b, chans, sides, parts, front=()):
    """`front`: channels that are counted before these when joint bands name their source."""
    front = list(front) + list(chans)
    for c, s in zip(chans, sides):
        for n in range(c.bands):
            b.put(int(s["predicted"][n]), 1)
    for c, s in zip(chans, sides):
        for n in range(c.bands):
            if s["predicted"][n]:
                b.put(s["predictor"][n], 12)
    for c, s in zip(chans, sides):
        for n in range(c.vectors):
            if c.abits < 5:
                books.put(b, "ABCDE"[c.abits] + "12", s["abits"][n])
            else:
                b.put(s["abits"][n], c.abits - 1)
    if parts > 1:
        for c, s in zip(chans, sides):
            for n in range(c.vectors):
                if s["abits"][n]:
                    books.put(b, "ABCD"[c.tmode] + "4", s["tmode"][n])
    for c, s in zip(chans, sides):
        last = 0
        for n in range(c.vectors):
            if s["abits"][n]:
                last = put_scale(books, b, c.scale, s["scales"][n][0], last)
                if s["tmode"][n]:
                    last = put_scale(books, b, c.scale, s["scales"][n][1], last)
        for n in range(c.vectors, c.bands):
            last = put_scale(books, b, c.scale, s["scales"][n][0], last)
    for c, s in zip(chans, sides):
        if c.joint:
            b.put(s["joint_book"], 3)
    for c, s in zip(chans, sides):
        if c.joint:
            for n in range(c.bands, front[c.joint - 1].bands):
                put_scale(books, b, s["joint_book"], s["joint"][n], 0)


def samples(books, b, r, chans, sides, parts, checks, given=None):
    """The numbers of a subframe; `given(channel, band, part)` can say which."""
    for p in range(parts):
        for i, (c, s) in enumerate(zip(chans, sides)):
            for n in range(c.vectors):
                a = s["abits"][n]
                m = most(c, a)
                quantity(books, b, c, a, given(i, n, p) if given else [r.randint(-m, m) for _ in range(8)])
        if checks or p + 1 == parts:
            b.put(0xFFFF, 16)


def header(b, size, steps, mode, rate, low, normal=True, short=31, crc=0, ranges=0, time=0, more=0, ext_id=0, ext=0, checks=0, history=1, perfect=0,
           version=7, depth=6, front=0, back=0, rate_code=29, dialog=0):
    for v, n in ((0x7FFE8001, 32), (int(normal), 1), (short, 5), (crc, 1), (steps - 1, 7), (size - 1, 14), (mode, 6), (RATES[rate], 4), (rate_code, 5), (0, 1),
                 (ranges, 1), (time, 1), (more, 1), (0, 1), (ext_id, 3), (ext, 1), (checks, 1), (low, 2), (history, 1)):
        b.put(v, n)
    if crc:
        b.put(0xABCD, 16)
    for v, n in ((perfect, 1), (version, 4), (0, 2), (depth, 3), (front, 1), (back, 1), (dialog, 4)):
        b.put(v, n)


def low_part(b, r, low, parts, scale):
    for _ in range(2 * low * parts):
        b.put(r.randrange(256), 8)
    b.put(scale, 8)


def split(r, steps):
    """Subframes for that many time steps, each of 1 to 4 parts."""
    left, out = steps // 8, []
    while left:
        most_, least = min(4, left), max(1, left - 4 * (15 - len(out)))
        out.append(r.randint(max(1, min(least, most_)), most_))
        left -= out[-1]
    return out


def random_frame(books, r, mode, rate, steps, low, size, **o):
    """One frame by chance. The size grows until everything fits."""
    quiet, top, predict = o.pop("quiet", 30), o.pop("top", 26), o.pop("predict", 0.2)
    joint, vectors = o.pop("rich", True), o.pop("vectors", True)
    behind = o.pop("behind", None)
    crc, checks, ranges = o.get("crc", 0), o.get("checks", 0), o.get("ranges", 0)
    n = MODE_CHANNELS[mode]
    chans = [Channel(r, n, c, joint) for c in range(n)]
    if not vectors:
        for c in chans:
            c.vectors = 32
    b = Bits()
    # The size is put in later.
    header(b, 1, steps, mode, rate, low, **o)
    parts_list = split(r, steps)
    b.put(len(parts_list) - 1, 4)
    b.put(n - 1, 3)
    set_header(b, chans, crc)
    for parts in parts_list:
        b.put(parts - 1, 2)
        b.put(0, 3)
        sides = random_side(r, chans, parts, quiet, top, predict)
        side(books, b, chans, sides, parts)
        if ranges:
            b.put(r.randrange(256), 8)
        if crc:
            b.put(0x4321, 16)
        for c in chans:
            for _ in range(c.vectors, c.bands):
                b.put(r.randrange(1024), 10)
        if low:
            low_part(b, r, low, parts, r.randrange(2 * quiet))
        samples(books, b, r, chans, sides, parts, checks)
    if o.get("time"):
        b.put(0x01234567, 32)
    if behind:
        # Extensions begin on a multiple of four bytes, and nothing may stand behind the last one.
        b.put(0, -b.n % 32)
        x = behind(parts_list, chans)
        b.put(int.from_bytes(x, "big"), 8 * len(x))
        size = 0
    need = (b.n + 7) // 8
    size = max(size, need, 96)
    size += -size % 4
    if size > 16384:
        return None
    # FSIZE stands behind 46 bits.
    b.v += (size - 1) << b.n - 60
    return b.bytes(size)


def pack(frame, how):
    """A frame in one of the other three ways of packing."""
    if how == "be16":
        return frame
    if len(frame) % 2:
        frame += b"\0"
    if how == "le16":
        return b"".join(frame[i + 1:i + 2] + frame[i:i + 1] for i in range(0, len(frame), 2))
    n = len(frame) * 8
    words = -(-n // 14)
    v = int.from_bytes(frame, "big") << words * 14 - n
    out = bytearray()
    for i in range(words):
        w = v >> 14 * (words - 1 - i) & 0x3FFF
        w |= 0xC000 if w & 0x2000 else 0
        out += w.to_bytes(2, "big" if how == "be14" else "little")
    return bytes(out)


def set_body(books, b, r, chans, parts_list, quiet, crc=0, checks=0, predict=0.2, top=26, front=()):
    """The subframes of further channels, clauses 6.4.4 and 6.5.4: as in the core, but without the counts, the ranges and the LFE channel."""
    for parts in parts_list:
        sides = random_side(r, chans, parts, quiet, top, predict)
        side(books, b, chans, sides, parts, front)
        if crc:
            b.put(0x4321, 16)
        for c in chans:
            for _ in range(c.vectors, c.bands):
                b.put(r.randrange(1024), 10)
        samples(books, b, r, chans, sides, parts, checks)


def xch(books, r, parts_list, quiet, crc=0, checks=0, low=False):
    """The centre surround channel (XCH), clause 6.4."""
    chans, b = [Channel(r, 1, 0, False)], Bits()
    if low:
        chans[0].bands = min(chans[0].bands, 8)
        chans[0].vectors = min(chans[0].vectors, 8)
    for v, n in ((0x5A5A5A5A, 32), (0, 10), (1, 4), (0, 3)):
        b.put(v, n)
    set_header(b, chans, crc)
    set_body(books, b, r, chans, parts_list, quiet, crc, checks, top=11 if low else 26)
    b.put(0, -b.n % 8)
    size = max(96, b.n // 8)
    size += -size % 4
    if size > 1024:
        return None
    b.v |= (size - 1) << b.n - 42
    return b.bytes(size)


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c


def xxch(books, r, parts_list, quiet, core_mask, masks, checks=0, mix=None, joint=False, front=()):
    """Further channels (XXCH), clause 6.5, one channel set. `front`: the channels of the core. `mix`: (embedded, scale code, for each channel (mask, codes)). The header of
    a set has no check words for the subframes."""
    n = bin(masks).count("1")
    chans = [Channel(r, n, c + (len(front) if joint else 0), joint) for c in range(n)]
    b = Bits()
    b.put(0, 7)
    b.put(n - 1, 3)
    b.put(masks >> 6, 28 - 6)
    b.put(int(mix is not None), 1)
    if mix:
        b.put(int(mix[0]), 1)
        b.put(mix[1], 6)
        for m, _ in mix[2]:
            b.put(m, 28)
        for _, codes in mix[2]:
            for v in codes:
                b.put(v, 7)
    set_header(b, chans, 0)
    b.put(0, -b.n % 8)
    size = b.n // 8 + 2
    b.v |= (size - 1) << b.n - 7
    b.put(crc16(b.bytes()), 16)
    set_body(books, b, r, chans, parts_list, quiet, 0, checks, front=front)
    b.put(0, -b.n % 8)
    b.put(0, 8 * (-(b.n // 8) % 4))
    body = b.bytes()
    h = Bits()
    for v, k in ((0x47004A03, 32), (0, 6), (1, 1), (27, 5), (0, 2), (len(body) - 1, 14), (core_mask, 28)):
        h.put(v, k)
    h.put(0, -h.n % 8)
    size = h.n // 8 + 2
    h.v |= (size - 1) << h.n - 38
    x = h.bytes()
    x = x + crc16(x[4:]).to_bytes(2, "big") + body
    return x + bytes(-len(x) % 4)


class Wide:
    """The header fields of one channel of X96, clause 6.2.4.4."""
    def __init__(self, r=None, c=0, first=0, rich=True, fine=0):
        self.bands, self.joint, self.scale, self.abits = 64, 0, 5, 7
        self.choice = [0, 0] + [CHOICES[a - 1] if a - 1 <= 10 else 0 for a in range(2, 16)]
        if r:
            self.bands = r.randint(max(first + 1, 32), 64)
            self.joint = r.randint(1, c) if c and rich and r.random() < 0.4 else 0
            self.scale, self.abits = r.randint(0, 5), r.randint(0, 7)
            self.choice = [0, 0] + [r.randint(0, CHOICES[a - 1]) if a - 1 <= 10 else 0 for a in range(2, 16)]


def x96(books, r, parts_list, n, quiet, first=0, revision=1, fine=0, crc=0, checks=0, predict=0.2, noise=False, rich=True, given=None):
    """The extension to twice the rate, clause 6.2, as it stands in a core frame. `noise` allows bands without numbers, for which every
    decoder makes up its own. `given`: function (channel, band) -> (abits, scale, eight numbers), to send known numbers."""
    if revision >= 8:
        first = 32
    chans = [Wide(None if given else r, c, first, rich, fine) for c in range(n)]
    b = Bits()
    for v, k in ((0x1D95F262, 32), (0, 12), (revision, 4), (fine, 1)):
        b.put(v, k)
    if revision < 8:
        b.put(first, 5)
    for f, k, less in (("bands", 6, 1), ("joint", 3, 0), ("scale", 3, 0), ("abits", 3, 0)):
        for c in chans:
            b.put(getattr(c, f) - less, k)
    for a in range(2, 12 if fine else 8):
        for c in chans:
            b.put(c.choice[a], 1 if a == 2 else 2 if a < 7 else 3)
    if crc:
        b.put(0x1234, 16)
    levels = 33 if fine else 17
    for parts in parts_list:
        sides = []
        for i, c in enumerate(chans):
            s = dict(on=[not given and r.random() < predict for _ in range(64)], predictor=[r.randrange(4096) for _ in range(64)])
            low = 0 if noise else 1
            s["abits"] = [given(i, k)[0] if given else r.randint(low, 15 if fine else 7) for k in range(64)]
            s["scales"] = [given(i, k)[1] if given else r.randint(0, quiet) for k in range(64)]
            s["joint_book"] = r.randint(0, 5) if r else 5
            s["joint"] = [r.randint(-20, 8) if s["joint_book"] < 5 else r.randint(0, 12) for _ in range(64)]
            sides.append(s)
        for c, s in zip(chans, sides):
            for k in range(first, c.bands):
                b.put(int(s["on"][k]), 1)
        for c, s in zip(chans, sides):
            for k in range(first, c.bands):
                if s["on"][k]:
                    b.put(s["predictor"][k], 12)
        for c, s in zip(chans, sides):
            last = 0
            for k in range(first, c.bands):
                if c.abits < 7:
                    books.put(b, "ABCDEFG"[c.abits] + str(levels), s["abits"][k] - last)
                    last = s["abits"][k]
                else:
                    b.put(s["abits"][k], 4 if fine else 3)
        for c, s in zip(chans, sides):
            last = 0
            for k in range(first, c.bands):
                last = put_scale(books, b, c.scale, s["scales"][k], last)
        for c, s in zip(chans, sides):
            if c.joint:
                b.put(s["joint_book"], 3)
        for c, s in zip(chans, sides):
            if c.joint:
                for k in range(c.bands, chans[c.joint - 1].bands):
                    put_scale(books, b, s["joint_book"], s["joint"][k], 0)
        if crc:
            b.put(0x4321, 16)
        for c, s in zip(chans, sides):
            for k in range(first, c.bands):
                if s["abits"][k] == 1:
                    for _ in range((parts + 1) // 2):
                        b.put(r.randrange(1024), 10)
        for p in range(parts):
            for i, (c, s) in enumerate(zip(chans, sides)):
                for k in range(first, c.bands):
                    a = s["abits"][k] - 1
                    if a > 0:
                        q = Channel()
                        q.choice = [0] + c.choice[2:12]
                        m = most(q, a)
                        quantity(books, b, q, a, given(i, k)[2] if given else [r.randint(-m, m) for _ in range(8)])
            if checks or p + 1 == parts:
                b.put(0xFFFF, 16)
    b.put(0, -b.n % 32)
    size = max(96, b.n // 8)
    if size > 4096:
        return None
    b.v = b.v << 8 * size - b.n
    b.n = 8 * size
    b.v |= (size - 1) << b.n - 44
    return b.bytes()
