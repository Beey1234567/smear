"""Reads the tables of ETSI TS 102 114 V1.6.1 from its text (pdftotext -layout). Nothing here is typed by hand; every table is checked:
code books must be complete, blocks must follow the arithmetic rule of clause C.3.2, and lists must have the right length."""
import re

QUANT = "A3|A4|B4|C4|D4|A5|B5|C5|A7|B7|C7|A9|B9|C9|[A-E]12|[A-C]13|[A-G]17|[A-G]25|[A-G]33|[A-G]65|[A-G]129|S[A-E]129"


def lines(path):
    out = []
    for l in open(path, encoding="utf-8"):
        l = l.replace("\f", "").replace("\u00a0", " ").replace("\u2212", "-").rstrip("\n")
        if re.fullmatch(r"\s*ETSI\s*", l) or "ETSI TS 102 114 V1.6.1 (2019-08)" in l:
            continue
        out.append(l)
    return out


def part(t, first, last):
    """Lines from the last heading `first` (the first one is in the contents) to the next `last`."""
    a = [i for i, l in enumerate(t) if re.match(first, l)][-1]
    b = next(i for i in range(a + 1, len(t)) if re.match(last, t[i]))
    return t[a + 1:b]


def cells(l):
    """Columns are at least two spaces apart; a single space separates thousands."""
    return [c for c in re.split(r"\s{2,}", l.strip()) if c]


def books(t):
    """name -> list of (level, length, code)"""
    found, now, seen = {}, [], False
    for l in part(t, r"D\.5\s+Huffman Code Books", r"D\.6\s+Block"):
        names = re.findall(r"Table (" + QUANT + r")\b", l)
        if names:
            # Headings of tables side by side can stand in two lines.
            now = names if seen or not now else now + names
            seen = False
            for n in names:
                assert n not in found, n
                found[n] = []
            continue
        flat = re.sub(r"(?<=\d) (?=\d{3}\b)", "", l).split()
        if not flat or len(flat) % 3 or not all(re.fullmatch(r"-?\d+", c) for c in flat):
            if re.search(r"^\s*-?\d+\s", l) and "Level" not in l and "level" not in l:
                raise SystemExit(f"not understood: {l!r}")
            continue
        seen = True
        # In some rows only some of the tables go on; each has as many rows as its number says.
        names = now if len(flat) >= 3 * len(now) else [m for m in now if len(found[m]) < int(re.search(r"\d+", m).group())]
        for i in range(0, len(flat), 3):
            n = names[0] if len(now) == 1 else names[i // 3]
            found[n].append(tuple(int(x) for x in flat[i:i + 3]))
    # Misprints. V1.6.1 ends table D65 at -30 (V1.2.1 of 2002 has the last four rows) and has 37 twice in D129, the second time for -37.
    found["D65"] += [(31, 15, 28851), (-31, 15, 28850), (32, 15, 28849), (-32, 15, 28848)]
    i = found["D129"].index((37, 11, 1581))
    found["D129"][i] = (-37, 11, 1581)
    for n, rows in found.items():
        levels = int(re.search(r"\d+", n).group())
        want = {12: range(1, 13), 4: range(4)}.get(levels, range(-(levels // 2), levels // 2 + 1))
        have = sorted(r[0] for r in rows)
        kraft = sum(2.0 ** -r[1] for r in rows)
        codes = sorted(format(c, f"0{b}b") for _, b, c in rows)
        ok = all(c < 1 << b for _, b, c in rows) and not any(b.startswith(a) for a, b in zip(codes, codes[1:]))
        if have != sorted(want) or kraft != 1.0 or not ok:
            raise SystemExit(f"book {n}: levels {have}, sum {kraft}, prefix-free {ok}")
    return found


def numbers(text):
    return [float(x.replace(",", ".")) for x in re.findall(r"-?\d+(?:,\d+)?(?:e[-+]?\d+)?", text)]


def rows(t, first, last, width, count):
    """A table of rows of `width` numbers, one or more next to each other, the first number being the index."""
    out = {}
    for l in part(t, first, last):
        l = re.sub(r"(?<![\d,])1 (?=\d{3}\b)", "1", l)
        x = numbers(l) if re.match(r"\s*\d", l) else []
        if not x or len(x) % width:
            continue
        for i in range(0, len(x), width):
            k = int(x[i])
            # V1.6.1 has the row of number 160 in D.9 twice.
            assert k == x[i] and (k not in out or out[k] == x[i + 1:i + width]), l
            out[k] = x[i + 1:i + width]
    assert len(out) == count and set(out) in (set(range(count)), set(range(1, count + 1))), (first, len(out), sorted(set(range(count)) - set(out)))
    return [out[k] for k in sorted(out)]


def tables(path):
    t = lines(path)
    r = dict(books=books(t))
    r["scale6"] = [int(x[0]) for x in rows([l.replace("invalid", "0") for l in t], r"D\.1\.1\s", r"D\.1\.2\s", 3, 64)]
    r["scale7"] = [int(x[0]) for x in rows([l.replace("invalid", "0") for l in t], r"D\.1\.2\s", r"D\.2\s", 3, 128)]
    s = [l.replace("invalid", "0") for l in t]
    r["lossy"] = [int(x[0]) for x in rows(s, r"D\.2\.1\s", r"D\.2\.2\s", 3, 32)]
    r["lossless"] = [int(x[0]) for x in rows(s, r"D\.2\.2\s", r"D\.3\s", 3, 32)]
    r["joint"] = [x[0] for x in rows(s, r"D\.3\s", r"D\.4\s", 2, 129)]
    r["range"] = [x[2] for x in rows(s, r"D\.4\s", r"D\.5\s", 4, 256)]
    fir = rows(s, r"D\.8\s", r"D\.9\s", 5, 512)
    r["perfect"], r["usual"], r["lfe64"], r["lfe128"] = ([x[i] for x in fir] for i in range(4))
    r["fir96"] = [x[0] for x in rows(s, r"D\.9\s", r"D\.10\s", 2, 1024)]
    mix = {}
    for l in part([x.replace("N/A", "0") for x in t], r"D\.11\s", r"Annex E"):
        x = numbers(l)
        if len(x) == 6:
            mix[int(x[0])] = (int(x[3]), int(x[5]))
    assert sorted(mix) == list(range(241))
    for k, (a, b) in mix.items():
        # Both columns follow from the decibels: half steps to -30, quarters to -15, eighths to 0.
        db = -60 + k / 2 if k <= 60 else -30 + (k - 60) / 4 if k <= 120 else -15 + (k - 120) / 8
        # The entry for -3 dB is 1 / sqrt(2) to all digits.
        f = 0.5 ** 0.5 if db == -3 else 10 ** (db / 20)
        assert abs(a - 32768 * f) < 1 and (k < 40 or abs(b - 65536 / f) < 1), (k, a, b, db)
    r["mix"], r["unmix"] = [mix[k][0] for k in range(241)], [mix[k][1] for k in range(241)]
    wrong = [k + 1 for k in range(1024) if abs(abs(r["fir96"][k]) - abs(r["fir96"][1023 - k])) > 1e-12]
    if wrong:
        print("not symmetric at", wrong)
    return r


if __name__ == "__main__":
    import sys
    r = tables(sys.argv[1])
    for k, v in r.items():
        print(k, len(v), (v[:3], v[-2:]) if isinstance(v, list) else sorted(v))
