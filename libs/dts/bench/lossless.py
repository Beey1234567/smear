"""Writes extension substreams with the lossless extension (XLL) of ETSI TS 102 114, clauses 7.5 and 8, without a core. For tests only:
it takes every path of the syntax by chance and does not try to make files small."""
import random
import numpy as np
from write import Bits

RATES = {44100: 6, 48000: 12, 88200: 7, 96000: 13, 32000: 2, 64000: 3}
RATE_CODES = {48000: 12, 96000: 13, 44100: 6, 88200: 7, 32000: 2, 64000: 3}
# Speakers one by one (table 6-22) for channel sets, and in pairs (table 7-10) for the asset: C, L R, Ls Rs, LFE, Cs, Lsr Rsr.
SPEAKERS = {1: 0x1, 2: 0x6, 3: 0x7, 4: 0x1E, 5: 0x1F, 6: 0x3F, 7: 0x7F, 8: 0x1BF}
PAIRS = {1: 0x1, 2: 0x2, 3: 0x3, 4: 0x6, 5: 0x7, 6: 0xF, 7: 0x1F, 8: 0x4F}
TANH = [0, 3070, 5110, 7140, 9156, 11154, 13132, 15085, 17010, 18904, 20764, 22588, 24373, 26117, 27818, 29474, 31085, 32648, 34164, 35631, 37049, 38418,
        39738, 41008, 42230, 43404, 44530, 45609, 46642, 47630, 48575, 49477, 50337, 51157, 51937, 52681, 53387, 54059, 54697, 55302, 55876, 56421, 56937,
        57426, 57888, 58326, 58741, 59132, 59502, 59852, 60182, 60494, 60789, 61066, 61328, 61576, 61809, 62029, 62236, 62431, 62615, 62788, 62951, 63105,
        63250, 63386, 63514, 63635, 63749, 63855, 63956, 64051, 64140, 64224, 64302, 64376, 64446, 64512, 64573, 64631, 64686, 64737, 64785, 64830, 64873,
        64913, 64950, 64986, 65019, 65050, 65079, 65107, 65133, 65157, 65180, 65202, 65222, 65241, 65259, 65275, 65291, 65306, 65320, 65333, 65345, 65357,
        65368, 65378, 65387, 65396, 65405, 65413, 65420, 65427, 65434, 65440, 65446, 65451, 65456, 65461, 65466, 65470, 65474, 65478, 65481, 65485, 65488, 65491]
PAIR_SHIFT = 3


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c


def folded(v):
    return -v * 2 - 1 if v < 0 else v * 2


def closed(b, size=None, crc=True, skip=0):
    """Pads to whole bytes, puts the check word behind; `skip` bytes in front are not covered."""
    b.put(0, -b.n % 8)
    x = b.bytes()
    return x + crc16(x[skip:]).to_bytes(2, "big") if crc else x


def coefficients(q):
    c = []
    for r in (TANH[i] if i >= 0 else -TANH[-i] for i in q):
        n = len(c)
        c = [c[m] + ((r * c[n - 1 - m] + 32768) >> 16) for m in range(n)] + [r]
    return c


def predicted(x, q):
    """Residuals of the adaptive predictor: the first samples as they are."""
    c, n = coefficients(q), len(q)
    x = [int(v) for v in x]
    out = x[:n]
    for i in range(n, len(x)):
        s = sum(c[k] * x[i - 1 - k] for k in range(n))
        out.append(x[i] + max(-1 << 23, min((1 << 23) - 1, (s + 32768) >> 16)))
    return out


def reflections(x, order):
    """Reflection coefficients by Schur's way, as numbers of the table. The document's sign: the prediction is taken away with a plus."""
    x = np.asarray(x, float) * np.hanning(len(x) + 2)[1:-1]
    r = [float(x[k:] @ x[:len(x) - k]) for k in range(order + 1)]
    if r[0] <= 0:
        return [0] * order
    a, e, out = [], r[0], []
    for k in range(order):
        g = -(r[k + 1] + sum(a[m] * r[k - m] for m in range(k))) / e
        g = max(-0.999, min(0.999, g))
        a = [a[m] + g * a[k - 1 - m] for m in range(k)] + [g]
        e *= 1 - g * g
        out.append(g)
    t = np.array(TANH) / 65536
    return [int(np.sign(g)) * int(np.abs(t - abs(g)).argmin()) for g in out]


def put_code(b, v, rice, k):
    u = folded(int(v))
    if not rice:
        if k:
            b.put(u, k + 1)
        else:
            assert u == 0
        return
    b.put(1, (u >> k) + 1)
    b.put(u & (1 << k) - 1, k)


def lossless_frame(r, sets, seg_log, segs_log, **o):
    """`sets`: list of dicts with x (list of channels of whole numbers), bits, width, rate, mask and options."""
    segs, n = 1 << segs_log, 1 << seg_log
    scal = o.get("split", r.random() < 0.5)
    fixed = r.choice([0, 0, 2, 5]) if scal else 0
    band_crc = o.get("band_crc", r.randrange(4))
    parts, heads = [], []
    for s in sets:
        ch, x = len(s["x"]), [np.array(c, dtype=np.int64) >> (s["width"] - s["bits"]) for c in s["x"]]
        scale = s["per"]
        abit = (5 if s["width"] > 16 else 4 if s["width"] > 8 else 3)
        if len(sets) > 1 and abit < 5:
            abit += 1
        h = Bits()
        h.put(0, 10)
        h.put(ch - 1, 4)
        # Ones stand for channels that need no core.
        h.put(0 if s.get("on_core") else (1 << ch) - 1, ch)
        h.put(s["bits"] - 1, 5)
        h.put(s["width"] - 1, 5)
        h.put(RATES[s["rate"]], 4)
        h.put(0, 2)
        h.put(0, 2)
        h.put(int(s.get("primary", True)), 1)
        h.put(0, 1)
        h.put(int(s.get("hierarchical", True)), 1)
        h.put(1, 1)
        h.put(s["mask"], 32)
        order_bits = 0
        while 1 << order_bits < ch:
            order_bits += 1
        pair = r.random() < 0.6 and ch > 1
        h.put(int(pair), 1)
        order, coeff = list(range(ch)), [0] * (ch // 2)
        if pair:
            r.shuffle(order)
            for c in order:
                h.put(c, order_bits)
            coeff = [r.choice([0, r.randint(-20, 20)]) for _ in range(ch // 2)]
            for c in coeff:
                h.put(int(c != 0), 1)
                if c:
                    h.put(folded(c), 7)
        # The low bits are taken off first, in the original order; then the channels change places and pairs are made different.
        low_bits, lows = [0] * ch, [None] * ch
        z = [c.copy() for c in x]
        if scal:
            for c in range(ch):
                low_bits[c] = fixed or r.choice([0, 0, 1, 3, 6])
                lows[c] = z[c] & (1 << low_bits[c]) - 1
                z[c] = z[c] >> low_bits[c]
        y = [z[c].copy() for c in order]
        for p, c in enumerate(coeff):
            y[2 * p + 1] = y[2 * p + 1] - ((c * y[2 * p] + (1 << PAIR_SHIFT - 1)) >> PAIR_SHIFT)
        ad, fx, refl = [], [], []
        for c in range(ch):
            q = reflections(y[c], r.choice([1, 2, 4, 8, 15])) if r.random() < 0.6 else []
            ad.append(len(q))
            refl.append(q)
            f = 0 if q else r.randrange(4)
            fx.append(f)
            if q:
                y[c] = predicted(y[c], q)
            for _ in range(f):
                y[c] = np.diff(np.concatenate([[0], np.asarray(y[c], dtype=np.int64)]))
        for a in ad:
            h.put(a, 4)
        for a, f in zip(ad, fx):
            if not a:
                h.put(f, 2)
        for q in refl:
            for v in q:
                h.put(folded(v), 8)
        low_size = 0
        if scal:
            low_size = (sum(low_bits) * n * scale + 7) // 8
            h.put(low_size, 20)
            for v in low_bits:
                h.put(v, 4)
            for v in low_bits:
                h.put(0, 4)
        data, m = [], n * scale
        before = None
        for g in range(segs):
            b = Bits()
            most = max(ad) if g == 0 else 0
            seg = [[int(v) for v in c[g * m:(g + 1) * m]] for c in y]
            kind = r.randrange(2)
            sets_n = 1 if kind else ch

            def best(v, rice):
                top = max((folded(t) for t in v), default=0)
                if not rice:
                    return 0 if top == 0 else max(1, top.bit_length() - 1)
                mean = sum(folded(t) for t in v) / max(1, len(v))
                k = max(0, int(mean).bit_length() - r.choice([0, 1]))
                while top >> k > 40:
                    k += 1
                return min(k, (1 << abit) - 1)
            def holds(q, i):
                cs = range(ch) if len(q) == 1 else [i]
                p = q[0 if len(q) == 1 else i]
                top = max((folded(v) for c in cs for v in seg[c]), default=0)
                if p["aux"] and top >> p["aux"]:
                    return False
                low = min(p["k"], p["k0"]) if p["first"] else p["k"]
                return top >> low <= 60 if p["rice"] else top < 1 << (low + 1 if low else 0)
            # A segment can go on with the settings of the one before, if its numbers fit.
            same = g > 0 and r.random() < 0.6 and all(holds(before, i) for i in range(ch))
            if same:
                kind = 1 if one else 0
            params = []
            for i in range(sets_n if not same else 0):
                cs = [i] if kind == 0 else range(ch)
                first = (ad[i] if kind == 0 else most) if g == 0 else 0
                a = [v for c in cs for v in seg[c][:first]]
                z = [v for c in cs for v in seg[c][first:]]
                rice = r.random() < 0.7
                aux = 0
                kr = best(z, True)
                if rice and kind == 0 and r.random() < 0.5:
                    top = max((folded(t) for t in z), default=0)
                    aux = max(1, top.bit_length())
                    if aux > 1 << abit:
                        aux = 0
                    else:
                        kr = max(0, kr - 2)
                params.append(dict(first=first, rice=rice, aux=aux, k0=best(a, rice), k=kr if rice else best(z, False)))
            if same:
                # As in the pseudo-code of 8.5.2.2, which keeps the number of samples in part 1, too; the text says otherwise.
                params = before
            before, one = params, kind == 1
            if g:
                b.put(int(same), 1)
            if not same:
                b.put(kind, 1)
            for p in params if not same else []:
                b.put(int(p["rice"]), 1)
                if kind == 0 and p["rice"]:
                    b.put(int(p["aux"] > 0), 1)
                    if p["aux"]:
                        b.put(p["aux"] - 1, abit)
            for p in params if not same else []:
                if g == 0:
                    b.put(p["k0"], abit)
                b.put(p["k"], abit)
            loci = o.get("loci", seg_log + scale.bit_length() - 1)
            for c in range(ch):
                p = params[0 if kind else c]
                for v in seg[c][:p["first"]]:
                    put_code(b, v, p["rice"], p["k0"])
                z = seg[c][p["first"]:]
                alone = [i for i, v in enumerate(z) if p["aux"] and folded(v) >> p["k"] > 6]
                if len(alone) >= 1 << loci:
                    alone = alone[:(1 << loci) - 1]
                if p["rice"] and p["aux"]:
                    b.put(len(alone), loci)
                    for i in alone:
                        b.put(i, loci)
                alone = set(alone)
                for i, v in enumerate(z):
                    if i in alone:
                        b.put(folded(v), p["aux"])
                    else:
                        put_code(b, v, p["rice"], p["k"])
            head = closed(b, crc=band_crc >= 1)
            low = b""
            if scal:
                w = Bits()
                for c in range(ch):
                    for v in lows[c][g * m:(g + 1) * m]:
                        w.put(int(v), low_bits[c])
                low = closed(w, crc=band_crc >= 2)
                assert len(low) == low_size + (2 if band_crc >= 2 else 0), (len(low), low_size)
            data.append(head + low)
        parts.append(data)
        h.put(0, -h.n % 8)
        size = h.n // 8 + 2
        h.v |= (size - 1) << h.n - 10
        heads.append(closed(h))
    navi = Bits()
    for g in range(segs):
        for d in parts:
            navi.put(len(d[g]) - 1, 20)
    navi = closed(navi)
    body = b"".join(heads) + navi + b"".join(d[g] for g in range(segs) for d in parts)
    c = Bits()
    for v, k in ((0x41A29547, 32), (0, 4), (0, 8), (23, 5), (0, 24), (len(sets) - 1, 4), (segs_log, 4), (seg_log, 4), (19, 5), (band_crc, 2), (int(scal), 1), (31, 5)):
        c.put(v, k)
    if scal:
        c.put(fixed, 4)
    c.put(0, -c.n % 8)
    size = c.n // 8 + 2
    total = size + len(body)
    total += -total % 4
    c.v |= (size - 1) << c.n - 44 | (total - 1) << c.n - 73
    x = closed(c, skip=4) + body
    return x + bytes(total - len(x))


def substream(asset, channels, rate, bits, samples, mask=0, core=False, extension=0x200, sizes=None):
    """An extension substream with one asset. Without a core the asset is lossless only."""
    d = Bits()
    d.put(0, 9)
    d.put(0, 3)
    for v in (0, 0, 0):
        d.put(v, 1)
    d.put(bits - 1, 5)
    d.put(RATE_CODES[rate], 4)
    d.put(channels - 1, 8)
    d.put(1, 1)
    if channels > 2:
        d.put(0, 1)
    if channels > 6:
        d.put(0, 1)
    d.put(1, 1)
    d.put(3, 2)
    d.put(mask, 16)
    d.put(0, 3)
    d.put(0, 1)
    d.put(0, 1)
    if core:
        d.put(0, 2)
        d.put(extension, 12)
        for v, n in sizes:
            d.put(v, n)
    else:
        d.put(1, 2)
        d.put(len(asset) - 1, 20)
        d.put(1, 1)
        d.put(0, 4)
        d.put(0, 5)
        d.put(0, 1)
        d.put(0, 20)
    if not core or extension & 0x200:
        d.put(0, 3)
    d.put(0, 2)
    d.put(0, -d.n % 8)
    d.v |= (d.n // 8 - 1) << d.n - 9
    per = 512 * max(1, rate // 48000 if rate >= 48000 else rate // 44100 if rate >= 44100 else 1)
    h = Bits()
    clock = 0 if rate in (32000, 64000) else 1 if rate in (44100, 88200) else 2
    base = {0: 32000, 1: 44100, 2: 48000}[clock]
    for v, n in ((0x64582025, 32), (0, 8), (0, 2), (1, 1), (0, 12), (0, 20), (1, 1), (clock, 2), (samples * base // rate // 512 - 1, 3), (0, 1), (0, 3), (0, 3), (1, 1), (1, 8), (0, 1),
                 (len(asset) - 1, 20)):
        h.put(v, n)
    h.put(d.v, d.n)
    h.put(int(core), 1)
    if core:
        h.put(0, 2)
        h.put(0, 3)
    h.put(0, -h.n % 8)
    size = h.n // 8 + 2
    # The whole substream ends on a multiple of four bytes, and the asset begins on one.
    grow = -size % 4
    h.put(0, 8 * grow)
    size += grow
    total = size + len(asset)
    total += -total % 4
    h.v |= (size - 1) << h.n - 55 | (total - 1) << h.n - 75
    x = h.bytes()
    x += crc16(x[5:]).to_bytes(2, "big") + asset
    return x + bytes(total - len(x))
