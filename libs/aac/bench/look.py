"""What is in the packets of an AAC-LC file: look.py FILE [ORIGINAL.wav]
Counts of windows, tools and bits; with the original also the signal to noise ratio of each band (long windows, sine).
The tables come from ../tables.blood."""
import collections, os, re, subprocess, sys
import numpy as np

T = open(os.path.dirname(os.path.abspath(__file__)) + "/../tables.blood").read()


def table(name):
    s = re.search(rf"const {name}: \[[^\]]*\] = \[(.*?)\]", T, re.S).group(1)
    return [int(x, 0) for x in s.replace("\n", " ").split(",") if x.strip()]


AT, BITS, WORDS, SB, SW = table("BOOK_AT"), table("WORD_BITS"), table("WORDS"), table("STEP_BITS"), table("STEP_WORDS")
DIM = [0, 4, 4, 4, 4, 2, 2, 2, 2, 2, 2, 2]
END = AT[1:] + [len(WORDS)]
RAD = [0, 3, 3, 3, 3, 9, 9, 8, 8, 13, 13, 17]
BOOK = [None] + [{(BITS[k], WORDS[k]): k - AT[b] for k in range(AT[b], END[b])} for b in range(1, 12)]
STEP = {(SB[i], SW[i]): i - 60 for i in range(121)}
EDGES = np.array(table("EDGES")).reshape(-1, 52)
LR, LB, SR, SHB = table("LONG_ROW"), table("LONG_BANDS"), table("SHORT_ROW"), table("SHORT_BANDS")


class In:
    def __init__(s, b): s.v, s.n = int.from_bytes(b, "big"), len(b) * 8; s.at = 0
    def get(s, n):
        s.at += n
        return (s.v >> (s.n - s.at)) & ((1 << n) - 1) if n else 0
    def word(s, book):
        v = 0
        for n in range(1, 20):
            v = v * 2 + s.get(1)
            if (n, v) in book: return book[n, v]
        raise ValueError("bad word")


def ics_info(r, sri):
    r.get(1); seq = r.get(2); shape = r.get(1)
    if seq == 2:
        used = r.get(4); g = r.get(7); sizes = [1]
        for i in range(6, -1, -1):
            if g >> i & 1: sizes[-1] += 1
            else: sizes.append(1)
        e = EDGES[SR[sri]]
    else:
        used = r.get(6); r.get(1); sizes = [1]; e = EDGES[LR[sri]]
    return dict(seq=seq, shape=shape, used=used, sizes=sizes, edge=e)


def channel(r, sri, h, n):
    a = r.at; gg = r.get(8)
    if h is None: h = ics_info(r, sri)
    n["head"] += r.at - a; a = r.at
    w = 3 if h["seq"] == 2 else 5; books = []
    for g in range(len(h["sizes"])):
        k = 0
        while k < h["used"]:
            b = r.get(4); run = 0
            while True:
                x = r.get(w); run += x
                if x != (1 << w) - 1: break
            books += [b] * run; k += run
    n["sections"] += r.at - a; a = r.at
    first = True; sf = gg; scale = []; nr = gg - 90
    for b in books:
        if b == 0: scale.append(None)
        elif b == 13:
            if first: nr += r.get(9) - 256; first = False
            else: nr += r.word(STEP)
            scale.append(nr)
        elif b in (14, 15): scale.append(None); r.word(STEP)
        else: sf += r.word(STEP); scale.append(sf)
    n["scales"] += r.at - a; a = r.at
    if r.get(1):
        r.get(2) if 0 else None
        p = r.get(2); r.get(6)
        for _ in range(p + 1): r.get(9)
        n["#pulse"] += 1
    if r.get(1):
        n["#tns"] += 1; s = h["seq"] == 2
        for _ in range(8 if s else 1):
            f = r.get(1 if s else 2)
            if f:
                res = r.get(1)
                for _ in range(f):
                    r.get(4 if s else 6); o = r.get(3 if s else 5)
                    if o:
                        r.get(1); c = r.get(1)
                        r.get(o * (3 + res - c)); n["#tns order"] += o
    assert r.get(1) == 0
    n["tools"] += r.at - a; a = r.at; i = 0
    for g, m in enumerate(h["sizes"]):
        for k in range(h["used"]):
            b = books[i]; i += 1
            n["#noise"] += b == 13; n["#empty"] += b == 0; n["#lines"] += 0 < b < 12; n["#intensity"] += b > 13
            if not 0 < b < 12: continue
            for _ in range((h["edge"][k + 1] - h["edge"][k]) * m // DIM[b]):
                p = r.word(BOOK[b])
                if b in (3, 4, 7, 8, 9, 10, 11):
                    v = []
                    for _ in range(DIM[b]): v.append(p % RAD[b]); p //= RAD[b]
                    r.get(sum(x != 0 for x in v))
                    if b == 11:
                        for x in v:
                            if x == 16:
                                e = 4
                                while r.get(1): e += 1
                                r.get(e)
    n["lines"] += r.at - a
    n["#seq%d" % h["seq"]] += 1; n["#shape%d" % h["shape"]] += 1; n["#used"] += h["used"] * len(h["sizes"]); n["#channels"] += 1
    return h


def look(path):
    d = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-c", "copy", "-f", "adts", "-"], stdout=subprocess.PIPE, check=True).stdout
    n = collections.Counter(); at = 0; sizes = []
    while at < len(d):
        size = (d[at + 3] & 3) << 11 | d[at + 4] << 3 | d[at + 5] >> 5
        sri = d[at + 2] >> 2 & 15
        r = In(d[at + 7:at + size]); at += size; sizes.append(size - 7); n["#frames"] += 1
        while True:
            i = r.get(3)
            if i == 7: break
            if i == 6:
                c = r.get(4)
                if c == 15: c += r.get(8) - 1
                r.get(8 * c); n["fill"] += 8 * c + 7; continue
            r.get(4)
            if i == 0: channel(r, sri, None, n); continue
            assert i == 1, i
            h = None
            if r.get(1):
                h = ics_info(r, sri); a = r.at; m = r.get(2); c = h["used"] * len(h["sizes"]); k = bin(r.get(c)).count("1") if m == 1 else c * (m == 2)
                n["middle/side"] += r.at - a; n["#ms"] += k; n["#ms of"] += c
            else: n["#own windows"] += 1
            for _ in range(2): channel(r, sri, h, n)
    n["all"] = 8 * sum(sizes)
    return n, sizes


def main():
    n, sizes = look(sys.argv[1]); f = n["#frames"]
    print(sys.argv[1], f, "frames; largest", max(sizes), "smallest", min(sizes))
    print("  bits per frame:", " ".join(f"{k} {n[k] / f:.0f}" for k in n if k[0] != "#"))
    print("  counts per channel and frame:", " ".join(f"{k[1:]} {n[k] / n['#channels']:.2f}" for k in sorted(n) if k[0] == "#"))
    if len(sys.argv) > 2:
        x, y = (np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "2", "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout, "<f4").reshape(-1, 2).astype(float) * 32768 for p in (sys.argv[2], sys.argv[1]))
        m = min(len(x), len(y)) // 1024 * 1024
        w = np.hanning(2048); s = []; tot = []
        for c in (0, 1):
            fr = lambda z: np.abs(np.fft.rfft(np.stack([z[i:i + 2048, c] for i in range(0, m - 2048, 1024)]) * w, axis=1)[:, :1024]) ** 2
            X, N = fr(x), fr(x[:len(y)] - y[:len(x)]) if len(x) == len(y) else fr(x[:m] - y[:m])
            e = EDGES[3][:50]
            X, N = (np.add.reduceat(q, e[:-1], axis=1) for q in (X, N))
            ok = X > X.max() * 1e-7
            s.append([10 * np.log10(X[ok[:, b], b] / (N[ok[:, b], b] + 1e-3)).mean() if ok[:, b].sum() > 10 else np.nan for b in range(49)])
        print("  dB:", " ".join(f"{v:.0f}" for v in np.nanmean(s, axis=0)))


if __name__ == "__main__": main()
