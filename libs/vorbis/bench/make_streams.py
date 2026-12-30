"""Makes valid Vorbis streams that no encoder writes: make_streams.py OUT_DIR FIRST COUNT [KIND]
Written from the Vorbis I specification. The setup is random within the rules: floors of kind 0 and 1, residues of kind 0, 1 and 2,
all block lengths, ordered and sparse codebooks, both kinds of value lists, several submaps, couplings and modes, 1 to 8 channels.
The codes of a codebook fill their tree, so any bits are a valid packet: the packets are random bits. Many end in the middle.
KIND limits the choice: floor0, floor1, plain (packets are long enough), chain, trim, paged
(a page for each packet), uneven (parts of residue 2 that begin with any
channel), empty (the first residue has no books). The same number gives the same file."""
import math, os, random, struct, sys

NOTES = "NOTES" in os.environ
T = []
for i in range(256):
    c = i << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else c << 1
    T.append(c)


def crc(b):
    c = 0
    for x in b:
        c = ((c << 8) & 0xFFFFFFFF) ^ T[(c >> 24) ^ x]
    return c


def note(*a):
    """What was chosen, with NOTES in the environment."""
    if NOTES:
        print(*a, file=sys.stderr)


def ilog(x):
    return x.bit_length() if x > 0 else 0


class Pen:
    def __init__(p):
        p.v, p.n = 0, 0

    def put(p, v, n):
        assert 0 <= v < 1 << n or n == 0, (v, n)
        p.v |= v << p.n
        p.n += n

    def bytes(p):
        return p.v.to_bytes((p.n + 7) // 8, "little")


def float32(x):
    """A number in the packed form of the specification."""
    if x == 0:
        return 0
    s, x = (0x80000000, -x) if x < 0 else (0, x)
    e = 788
    while x < 1 << 20:
        x *= 2
        e -= 1
    while x >= 1 << 21:
        x /= 2
        e += 1
    return s | e << 21 | int(x)


def tree(r, n, most=32):
    """Lengths of n codes that fill a tree."""
    if n == 1:
        return [1]
    a = [1, 1]
    while len(a) < n:
        i = r.randrange(len(a)) if r.random() < 0.7 else a.index(min(a))
        if a[i] >= most:
            i = a.index(min(a))
        a[i] += 1
        a.insert(i, a[i])
    return a


def lattice(words, dims):
    n = 1
    while (n + 1) ** dims <= words:
        n += 1
    return n


def book(r, p, words, dims, scale=None, deep=False, common=False):
    """Writes a codebook; `scale` is the size of its values, None for none. Returns (words, dims)."""
    p.put(0x564342, 24)
    p.put(dims, 16)
    lens = tree(r, words, 32 if deep else 16)
    form = r.choice(["ordered", "sparse", "plain"])
    if form == "sparse":
        # Unused words in between.
        extra = r.randrange(0, words + 1)
        full = lens + [0] * extra
        r.shuffle(full)
        lens, words = full, len(full)
        while words and lens[-1] == 0 and r.random() < 0.5:
            lens.pop()
            words -= 1
    if form == "ordered":
        lens.sort()
    p.put(words, 24)
    p.put(form == "ordered", 1)
    if form == "ordered":
        l, at = lens[0], 0
        p.put(l - 1, 5)
        while at < words:
            k = lens.count(l)
            p.put(k, ilog(words - at))
            at += k
            l += 1
    else:
        p.put(form == "sparse", 1)
        for l in lens:
            if form == "sparse":
                p.put(l > 0, 1)
            if l > 0:
                p.put(l - 1, 5)
    if scale is None:
        p.put(0, 4)
        return words, dims
    kind = 1 if common else r.choice([1, 2])
    bits = r.randint(1, 8)
    adds = r.random() < 0.3
    if adds:
        scale /= dims
    p.put(kind, 4)
    # A power of two for the step, so that sums which should be 0 are: coupling asks for the sign.
    step = 2.0 ** round(math.log2(2 * scale / max(1, (1 << bits) - 1)))
    p.put(float32(-step * (1 << bits - 1)), 32)
    p.put(float32(step), 32)
    p.put(bits - 1, 4)
    p.put(adds, 1)
    if kind == 1:
        n = lattice(words, dims)
    else:
        n = words * dims
    for _ in range(n):
        p.put(r.getrandbits(bits), bits)
    note(f'  book {form} words {words} dims {dims} kind {kind} bits {bits} adds {adds}')
    return words, dims


def setup(r, kind, channels, b0, b1):
    p = Pen()
    # ffmpeg does not know value lists of kind 2; half of the streams have none.
    common = r.random() < 0.5
    books = []
    pens = []

    def add(words, dims, scale=None, deep=False):
        q = Pen()
        books.append(book(r, q, words, dims, scale, deep, common))
        pens.append(q)
        return len(books) - 1

    vq = [add(r.choice([1, 2, 5, 16, 81, 200, 700]), d, 0.04, r.random() < 0.3) for d in r.sample([1, 2, 3, 4, 5, 8, 16], 4)]
    # Heights of a floor of kind 1 must stay below 64, the smallest range; what happens above is left open.
    scalars = [add(r.choice([1, 2, 7, 20, 32]), 1, None, r.random() < 0.3) for _ in range(4)]
    f = Pen()
    nf = r.randint(1, 3)
    f.put(0, 6)
    f.put(0, 16)
    f.put(nf - 1, 6)
    for _ in range(nf):
        k = 0 if kind == "floor0" else 1 if kind in ("floor1", "plain", "uneven", "empty") else r.randrange(2)
        f.put(k, 16)
        note('  floor kind', k)
        if k == 0:
            # With 32 and more libvorbis calculates with numbers that are too small for it, and gives what is not a number.
            order = r.choice([1, 2, 5, 10, 17, 24])
            bits = r.randint(1, 12)
            f.put(order, 8)
            note('    order', order)
            f.put(r.choice([8000, 22050, 44100, 65535]), 16)
            f.put(r.choice([16, 100, 256, 1000, 4096]), 16)
            f.put(bits, 6)
            f.put(r.choice([2, 5, 9]), 8)
            n = r.randint(1, 3)
            f.put(n - 1, 4)
            for _ in range(n):
                # Coefficients that rise: a sum of positive steps, between 0 and pi in the end.
                q = Pen()
                d = r.choice([1, 2, 3, 4, 7])
                w = r.choice([4, 16, 60])
                books.append(lsp_book(r, q, w, d, 3.1 / (order + 1) / 1.1, common))
                pens.append(q)
                f.put(len(books) - 1, 8)
        else:
            bits = r.randint(4, max(4, b1 - 1))
            parts = r.randint(0, 8)
            classes = r.randint(1, 4)
            of = [r.randrange(classes) for _ in range(parts)]
            f.put(parts, 5)
            note('    range bits', bits, 'parts', of)
            for c in of:
                f.put(c, 4)
            classes = max(of) + 1 if of else 0
            dims = [r.randint(1, 8) for _ in range(classes)]
            while sum(dims[c] for c in of) > min(63, (1 << bits) - 1):
                dims = [max(1, d - 1) for d in dims]
                if max(dims) == 1 and parts > (1 << bits) - 1:
                    raise ValueError
            for c in range(classes):
                f.put(dims[c] - 1, 3)
                sub = r.randrange(4)
                f.put(sub, 2)
                if sub:
                    f.put(r.choice(scalars), 8)
                for _ in range(1 << sub):
                    f.put(0 if r.random() < 0.2 else r.choice(scalars) + 1, 8)
            # Not the range of 86: the first two heights are read with 7 bits and could leave it.
            f.put(r.choice([0, 1, 3]), 2)
            f.put(bits, 4)
            for x in r.sample(range(1, 1 << bits), sum(dims[c] for c in of)):
                f.put(x, bits)
    nr = r.randint(1, 3)
    f.put(nr - 1, 6)
    for number in range(nr):
        k = r.randrange(3)
        f.put(k, 16)
        full = (1 << (b1 - 1)) * (channels if k == 2 else 1)
        begin = r.choice([0, 0, r.randrange(full)])
        end = r.choice([full, full, r.randrange(full + 1), 2 * full])
        use = r.sample(vq, r.randint(1, 3))
        part = 1
        for v in use:
            d = books[v][1]
            while part % d:
                part += 1
        lcm = 1
        for v in use:
            a, b = lcm, books[v][1]
            while b:
                a, b = b, a % b
            lcm = lcm * books[v][1] // a
        part = lcm * r.choice([1, 2, 4, 8])
        if k == 2 and kind != "uneven":
            # Parts that begin with the first channel. With others libvorbis does not do what the specification says; see "uneven".
            begin = begin // (840 * 8) * 840
            part *= math.lcm(*range(1, channels + 1))
        classes = r.randint(1, 8)
        cw = r.randint(1, 4)
        # Exactly as many words as there are choices, or some more, none of them unused.
        while classes ** cw > 3000:
            cw -= 1
        q = Pen()
        st = r.getstate()
        books.append(class_book(r, q, classes ** cw, cw))
        pens.append(q)
        note('  residue kind', k, 'begin', min(begin, end), 'end', end, 'part', part, 'classes', classes, 'per word', cw, 'dims', [books[v][1] for v in use])
        f.put(min(begin, end), 24)
        f.put(end, 24)
        f.put(part - 1, 24)
        f.put(classes - 1, 6)
        f.put(len(books) - 1, 8)
        cascade = [r.choice([0, 1, 1, 3, 5, 0x81, 7, 0x10]) for _ in range(classes)]
        if not any(cascade):
            # Without any book libvorbis does not read the classes, and the specification does; see "empty".
            cascade[0] = 1
        if kind == "empty" and number == 0:
            cascade = [0] * classes
        for c in cascade:
            f.put(c & 7, 3)
            f.put(c > 7, 1)
            if c > 7:
                f.put(c >> 3, 5)
        for c in cascade:
            for i in range(8):
                if c >> i & 1:
                    f.put(r.choice(use), 8)
    nm = r.randint(1, 3)
    f.put(nm - 1, 6)
    for _ in range(nm):
        f.put(0, 16)
        subs = r.choice([1, 1, 2, 3])
        f.put(subs > 1, 1)
        if subs > 1:
            f.put(subs - 1, 4)
        pairs = r.choice([0, 1, 2]) if channels > 1 else 0
        f.put(pairs > 0, 1)
        if pairs:
            f.put(pairs - 1, 8)
            for _ in range(pairs):
                a, b = r.sample(range(channels), 2)
                f.put(a, ilog(channels - 1))
                f.put(b, ilog(channels - 1))
        f.put(0, 2)
        mux = [r.randrange(subs) for _ in range(channels)] if subs > 1 else []
        for m in mux:
            f.put(m, 4)
        for _ in range(subs):
            fl, re = r.randrange(nf), r.randrange(nr)
            f.put(r.randrange(256), 8)
            f.put(fl, 8)
            f.put(re, 8)
            note('  mapping: mux', mux, 'pairs', pairs, 'floor', fl, 'residue', re)
    modes = [r.random() < 0.6 for _ in range(r.choice([1, 2, 2, 3, 5, 9]))]
    f.put(len(modes) - 1, 6)
    for m in modes:
        f.put(m, 1)
        f.put(0, 32)
        m2 = r.randrange(nm)
        f.put(m2, 8)
        note('  mode long', m, 'mapping', m2)
    f.put(1, 1)
    p.put(len(books) - 1, 8)
    for q in pens + [f]:
        p.put(q.v, q.n)
    return b"\x05vorbis" + p.bytes(), modes


def lsp_book(r, p, words, dims, step, common):
    """Steps between 0.9 and 1.1 times `step`, added up within a vector."""
    p.put(0x564342, 24)
    p.put(dims, 16)
    p.put(words, 24)
    p.put(0, 1)
    p.put(0, 1)
    for l in tree(r, words, 16):
        p.put(l - 1, 5)
    p.put(1 if common else 2, 4)
    p.put(float32(0.9 * step), 32)
    p.put(float32(0.2 * step / 255), 32)
    p.put(7, 4)
    p.put(1, 1)
    for _ in range(lattice(words, dims) if common else words * dims):
        p.put(r.getrandbits(8), 8)
    return words, dims


def class_book(r, p, words, dims):
    p.put(0x564342, 24)
    p.put(dims, 16)
    p.put(words, 24)
    p.put(0, 2)
    for l in tree(r, words, 16):
        p.put(l - 1, 5)
    p.put(0, 4)
    return words, dims


def page(flags, granule, serial, number, segments, body):
    h = b"OggS\0" + bytes([flags]) + struct.pack("<qIII", granule, serial, number, 0) + bytes([len(segments)]) + bytes(segments) + body
    return h[:22] + struct.pack("<I", crc(h)) + h[26:]


def lace(n):
    return [255] * (n // 255) + [n % 255]


def stream(r, kind, serial, channels, rate):
    b0 = r.randint(6, 11)
    b1 = r.randint(b0, 13)
    while True:
        try:
            third, modes = setup(r, kind, channels, b0, b1)
            break
        except ValueError:
            pass
    first = b"\x01vorbis" + struct.pack("<IBIiii", 0, channels, rate, 0, 0, 0) + bytes([b0 | b1 << 4, 1])
    second = b"\x03vorbis" + struct.pack("<I", 4) + b"none" + struct.pack("<I", 0) + b"\1"
    out = [page(2, 0, serial, 0, lace(len(first)), first)]
    number = 1
    segs, body = lace(len(second)) + lace(len(third)), second + third
    going = False
    while segs:
        now, segs = segs[:255], segs[255:]
        n = sum(now)
        out.append(page(1 if going else 0, 0 if now[-1] < 255 or not segs else -1, serial, number, now, body[:n]))
        body, going, number = body[n:], now[-1] == 255, number + 1
    # The packets.
    count = r.randint(3, 60)
    which = [r.randrange(len(modes)) for _ in range(count)]
    size = [1 << (b1 if modes[m] else b0) for m in which]
    packets = []
    for i, m in enumerate(which):
        q = Pen()
        q.put(0, 1)
        q.put(m, ilog(len(modes) - 1))
        if modes[m]:
            q.put(i == 0 or modes[which[i - 1]], 1)
            q.put(i == count - 1 or modes[which[i + 1]], 1)
        n = r.choice([5, 60, 300, 1500]) if kind not in ("plain", "uneven") else 9000 * channels
        n = n if kind in ("plain", "uneven") else r.randint(1, n)
        q.put(r.getrandbits(8 * n), 8 * n)
        packets.append(q.bytes())
    note('  blocks', 1 << b0, 1 << b1, 'packets', [(m, z, len(t)) for m, z, t in zip(which, size, packets)])
    gives = [0] + [size[i - 1] // 4 + size[i] // 4 for i in range(1, count)]
    # Pages of a few packets each. The first one can begin before 0, the last one can end early.
    offset = 0
    ends = sum(gives)
    if kind == "trim":
        offset = r.choice([0, 1000, 123456789, "less"])
        if gives[-1] > 1 and r.random() < 0.7:
            ends -= r.randrange(1, gives[-1])
    segs, body, at, done = [], b"", 0, 0
    going, i = False, 0
    per = [r.randint(1, 12) for _ in range(count)] if kind != "paged" else [1] * count
    if offset == "less":
        per[0] = 2
        offset = -r.randrange(1, gives[1]) if count > 3 else 0
    k = 0
    while i < count:
        take = packets[i:i + per[k]]
        k += 1
        i += len(take)
        segs = [s for t in take for s in lace(len(t))]
        body = b"".join(take)
        at += sum(gives[i - len(take):i])
        going = False
        while segs:
            now, segs = segs[:255], segs[255:]
            n = sum(now)
            last = i == count and not segs
            g = -1
            if any(s < 255 for s in now):
                # Which packets have ended by now.
                left = sum(1 for s in segs if s < 255)
                g = sum(gives[:i - left]) + offset
            if last:
                g = ends + offset
            out.append(page((1 if going else 0) | (4 if last else 0), g, serial, number, now, body[:n]))
            body, going, number = body[n:], now[-1] == 255, number + 1
    return b"".join(out)


def main():
    out, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    kind = sys.argv[4] if len(sys.argv) > 4 else "any"
    os.makedirs(out, exist_ok=True)
    for seed in range(first, first + count):
        r = random.Random(f"{kind} {seed}")
        channels = r.choice([1, 2, 2, 3, 4, 5, 6, 7, 8])
        rate = r.choice([8000, 22050, 44100, 48000, 96000])
        links = r.randint(2, 4) if kind == "chain" else 1
        with open(f"{out}/{kind}-{seed:05}.ogg", "wb") as f:
            for i in range(links):
                f.write(stream(r, kind, 100 + i, channels, rate))


if __name__ == "__main__":
    main()
