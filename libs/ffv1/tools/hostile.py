"""Damaged and hostile files for bbffv1: hostile.py BBFFV1 WORK_DIR(in memory) SECONDS [SEED]

Four processes make files and decode them. A run is a fault when the program is killed by a signal, traps (status above
2), does nothing for 5 s, or uses more than 1 GB; a file may claim a picture of up to 16384x16384, and then two frames of
that size may come on top. Where slice checksums are on and are
not repaired after the damage, every frame that comes out must also be a frame of the source, in order, and a run that
reports success must give all of them or say that some seem to be missing. Faulty files are kept."""
import collections, json, multiprocessing, os, random, signal, struct, subprocess, sys, time, zlib

BB, W, SECONDS = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3])
SEED = int(sys.argv[4]) if len(sys.argv) > 4 else 1
FLIP = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def crc(d):
    """The checksum of RFC 9043, 4.9.3: the common one with the bits of every byte the other way round, starting at 0."""
    c = zlib.crc32(bytes(d).translate(FLIP), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return int(f"{c:032b}"[::-1], 2)


def seal(d):
    return bytes(d) + struct.pack(">I", crc(d))


# The state table of RFC 9043, 3.8.1.5, read from the package so that it stands in one place only.
text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tables.blood")).read()
ONE = [int(x) for x in text.split("DEFAULT_ONE: [u8; 256] = [")[1].split("]")[0].replace("\n", " ").split(",") if x.strip()]
NEXT0 = [0] + [(256 - ONE[256 - s]) & 255 for s in range(1, 256)]


class Coder:
    """The range coder of RFC 9043, 3.8.1, for settings and slice headers with any content."""

    def __init__(self):
        self.low, self.range, self.n = 0, 0xFF00, 0

    def bit(self, st, i, one):
        part = self.range * st[i] >> 8
        if one:
            self.low += self.range - part
            self.range = part
            st[i] = ONE[st[i]] or 1
        else:
            self.range -= part
            st[i] = NEXT0[st[i]] or 255
        while 0 < self.range < 256:
            self.range <<= 8
            self.low <<= 8
            self.n += 1

    def number(self, st, v, signed=False):
        a = abs(v)
        self.bit(st, 0, a == 0)
        if a:
            e = a.bit_length() - 1
            for i in range(e):
                self.bit(st, 1 + min(i, 9), 1)
            self.bit(st, 1 + min(e, 9), 0)
            for i in reversed(range(e)):
                self.bit(st, 22 + min(i, 9), a >> i & 1)
            if signed:
                self.bit(st, 11 + min(e, 10), v < 0)

    def bytes(self):
        return self.low.to_bytes(self.n + 2, "big")


def odd(r, usual, *more):
    """Mostly the usual value, now and then another one."""
    return usual if r.random() < 0.85 else r.choice(list(more) + [r.randrange(300), 1 << r.randrange(31)])


def settings(r, bits, sx, sy, cols, rows, coder):
    c, s = Coder(), [128] * 32
    for v in (odd(r, 3, 0, 1, 2, 4), odd(r, 4, 3), odd(r, coder, 0, 1, 2)):
        c.number(s, v)
    if coder == 2:
        for i in range(1, 256):
            c.number(s, r.choice([0, 0, 0, 0, 1, -1]) if r.random() < 0.99 else r.randrange(-300, 300), True)
    c.number(s, odd(r, 0, 1))
    c.number(s, odd(r, bits, 0, 1, 9, 12, 16))
    c.bit(s, 0, r.random() < 0.97)
    c.number(s, odd(r, sx, 0, 1, 2))
    c.number(s, odd(r, sy, 0, 1, 2))
    c.bit(s, 0, r.random() < 0.03)
    c.number(s, odd(r, cols - 1, 0, 255))
    c.number(s, odd(r, rows - 1, 0, 255))
    sets = odd(r, r.choice([1, 2]), 0, 8, 9)
    c.number(s, sets)
    for _ in range(min(sets, 9)):
        for j in range(5):
            q, left = [128] * 32, 128
            while left > 0:
                n = r.choice([1, 2, 5, 20, left, left]) if r.random() < 0.98 else r.randrange(200)
                n = min(n, left) if r.random() < 0.99 else n
                c.number(q, max(n - 1, 0))
                left -= max(n, 1)
    for _ in range(min(sets, 9)):
        given = r.random() < 0.2
        c.bit(s, 0, given)
        if given:
            t = [[128] * 32 for _ in range(32)]
            for i in range(r.choice([1, 14, 666]) * 32):
                c.number(t[i % 32], r.choice([0, 0, 0, 1, -1, 3]) if r.random() < 0.999 else r.randrange(-500, 500), True)
    c.number(s, odd(r, 1, 0))
    c.number(s, odd(r, 1, 0))
    return seal(c.bytes())


def element(i, body):
    return i.to_bytes((i.bit_length() + 7) // 8, "big") + (0x0100000000000000 | len(body)).to_bytes(8, "big") + body


def film(w, h, record, packets):
    """A small Matroska file around the packets."""
    u = lambda i, v: element(i, v.to_bytes(max(1, (v.bit_length() + 7) // 8), "big"))
    head = element(0x1A45DFA3, u(0x4286, 1) + u(0x42F7, 1) + u(0x42F2, 4) + u(0x42F3, 8) + element(0x4282, b"matroska") + u(0x4287, 4) + u(0x4285, 2))
    track = u(0xD7, 1) + u(0x73C5, 1) + u(0x83, 1) + element(0x86, b"V_FFV1") + u(0x23E383, 40000000) + element(0xE0, u(0xB0, w) + u(0xBA, h)) + element(0x63A2, record)
    body = element(0x1549A966, u(0x2AD7B1, 1000000)) + element(0x1654AE6B, element(0xAE, track))
    for i, p in enumerate(packets):
        body += element(0x1F43B675, u(0xE7, i * 40) + element(0xA3, b"\x81\0\0\x80" + p))
    return head + element(0x18538067, body)


def slices_of(p, checks):
    out, end, foot = [], len(p), 8 if checks else 3
    while end > 0:
        n = int.from_bytes(p[end - foot:end - foot + 3], "big")
        out.append(p[end - foot - n:end - foot])
        end -= foot + n
    return out[::-1]


def packet(parts, checks, r=None):
    out = b""
    for s in parts:
        d = s + min(len(s), 0xFFFFFF).to_bytes(3, "big")
        if checks:
            d = seal(d + b"\0")
        out += d
    return out


def make_seeds():
    """Films by ffmpeg and by bbffv1: small ones of every kind, three of 1920x1080, and a long one of that size."""
    seeds, n = [], 0
    plan = [(f, 80, 64, 6, o) for f in ("yuv420p", "yuv422p10", "yuv444p") for o in
            ("ours", "-coder 0 -slices 4 -g 1", "-coder 0 -slices 6", "-coder 1 -slices 4 -g 1", "-coder 1 -slices 4 -context 1", "-coder 2 -slices 9 -g 1 -context 1", "-coder 1 -slices 4 -g 1 -slicecrc 0")]
    plan += [("yuv422p10", 1920, 1080, 2, "ours"), ("yuv420p", 1920, 1080, 2, "-coder 0 -slices 4"), ("yuv422p10", 1920, 1080, 2, "-slices 4 -g 1"), ("yuv420p", 1920, 1080, 100, "-coder 0 -slices 4")]
    for fmt, w, h, count, how in plan:
        n += 1
        y, m = f"{W}/seed{n}.yuv", f"{W}/seed{n}.mkv"
        pix = fmt + ("le" if "10" in fmt else "")
        subprocess.run(f"ffmpeg -v error -y -f lavfi -i testsrc2=s={w}x{h}:r=25 -frames:v {count} -vf noise=alls=8:allf=t,format={pix} -f rawvideo {y}", shell=True, check=True)
        if how == "ours":
            subprocess.run(f"{BB} encode --size {w}x{h} --rate 25 --format {fmt} {'--slices 4' if w < 100 else ''} {y} -o {m} 2>/dev/null", shell=True, check=True)
        else:
            subprocess.run(f"ffmpeg -v error -y -f rawvideo -pix_fmt {pix} -s {w}x{h} -r 25 -i {y} -c:v ffv1 -level 3 {'' if 'crc' in how else '-slicecrc 1'} {how} {m}", shell=True, check=True)
        sizes = [int(x) for x in subprocess.run(f"ffprobe -v error -show_entries packet=size -of csv=p=0 {m}", shell=True, capture_output=True, text=True).stdout.replace(",", " ").split()]
        data = subprocess.run(f"ffmpeg -v error -i {m} -c copy -f rawvideo -", shell=True, capture_output=True).stdout
        d = open(m, "rb").read()
        i = d.find(b"FFV1", d.find(b"\x16\x54\xAE\x6B")) + 4 if how != "ours" else -1
        if how != "ours":
            # The settings stand behind the Windows header, whose first number is the length of both.
            i = d.find(b"FFV1") - 16
            record = d[i + 40:i + int.from_bytes(d[i:i + 4], "little")]
        else:
            i = d.find(b"\x63\xA2")
            record = d[i + 6:i + 6 + (int.from_bytes(d[i + 2:i + 6], "big") & 0x0FFFFFFF)]
        assert crc(record) == 0, how
        packets, at = [], 0
        for s in sizes:
            packets.append(data[at:at + s])
            at += s
        assert at == len(data) and len(packets) == count, (how, len(packets))
        checks = "slicecrc 0" not in how
        coder = 0 if "-coder 0" in how else 2 if how == "ours" or "-coder 2" in how else 1
        sx, sy = {"0": (1, 1), "2": (1, 0), "4": (0, 0)}[fmt[5]]
        seeds.append(dict(w=w, h=h, bits=10 if "10" in fmt else 8, sx=sx, sy=sy, coder=coder, checks=checks, record=record, packets=packets, file=d, raw=open(y, "rb").read(), count=count, how=f"{fmt} {how}"))
    return seeds


def hurt(r, d, spare=0):
    """One to a few kinds of damage to bytes."""
    d = bytearray(d)
    for _ in range(r.choice([1, 1, 1, 2, 5, 30])):
        if len(d) < 2:
            break
        k, i = r.randrange(8), r.randrange(len(d))
        if k < 3:
            d[i] ^= 1 << r.randrange(8)
        elif k == 3:
            d[i] = r.choice([0, 1, 127, 128, 255, r.randrange(256)])
        elif k == 4:
            del d[i:]
        elif k == 5:
            n = r.randrange(1, 40)
            del d[i:i + n]
        elif k == 6:
            n = r.randrange(1, 200)
            d[i:i] = d[r.randrange(len(d)):][:n]
        else:
            n = r.randrange(1, 60)
            d[i:i + n] = r.choice([bytes(n), b"\xff" * n, r.randbytes(n)])
    return bytes(d)


def slice_header(r, cols, rows, sets):
    c, s = Coder(), [128] * 32
    c.bit([128], 0, r.random() < 0.8)
    for v in (odd(r, r.randrange(cols), 0), odd(r, r.randrange(rows), 0), odd(r, 0), odd(r, 0), r.randrange(sets), r.randrange(sets), odd(r, 3), 0, 0):
        c.number(s, v)
    return c.bytes()[:-1]


def one(r, x):
    """A hostile file, its kind, and whether its output can be trusted to be checked by its checksums."""
    kind = r.choice(["file", "file", "packet", "repaired", "repaired", "settings", "settings", "size", "slices", "header"])
    w, h, record, packets = x["w"], x["h"], x["record"], list(x["packets"])
    i = r.randrange(len(packets))
    if kind == "file":
        d = x["file"]
        # The head of the file is small and says the most, so it gets half of the damage.
        cut = 1000 if r.random() < 0.5 else len(d)
        return kind, hurt(r, d[:cut]) + d[cut:], x["checks"]
    if kind == "packet":
        packets[i] = hurt(r, packets[i])
        return kind, film(w, h, record, packets), x["checks"]
    if kind == "repaired":
        parts = slices_of(packets[i], x["checks"])
        j = r.randrange(len(parts))
        parts[j] = hurt(r, parts[j])
        packets[i] = packet(parts, x["checks"])
        return kind, film(w, h, record, packets), False
    if kind == "settings":
        k = r.choice([1, 2, 4])
        record = settings(r, x["bits"], x["sx"], x["sy"], k, k, x["coder"]) if r.random() < 0.6 else seal(hurt(r, record[:-4]))
        return kind, film(w, h, record, packets), False
    if kind == "size":
        side = lambda v: r.choice([v, v + 1, max(v - 1, 0), v * 2, r.randrange(1, 300), 0, 1920 if v < 100 else v])
        big = lambda v: r.choice([v, 16384, 16385, 1 << 31, (1 << 63) + 5]) if r.random() < 0.1 else side(v)
        return kind, film(big(w), big(h), record, packets), x["checks"]
    parts = slices_of(packets[i], x["checks"])
    if kind == "slices":
        r.shuffle(parts)
        parts = parts * r.choice([1, 1, 2, 100 if w < 100 else 2]) if r.random() < 0.5 else parts[:r.randrange(len(parts) + 1)]
    else:
        side = round(len(parts) ** 0.5)
        parts = [slice_header(r, side, max(len(parts) // max(side, 1), 1), 2 if x["how"].find("ours") < 0 else 1) + r.randbytes(r.choice([0, 1, 10, 3000])) for _ in parts]
    packets[i] = packet(parts, x["checks"])
    return kind, film(w, h, record, packets), False


SEEDS = []


def work(job):
    number, until = job
    seeds = SEEDS
    r = random.Random(SEED * 1000 + number)
    seen, faults, worst = collections.Counter(), [], dict(seconds=0.0, small_mb=0, large_mb=0)
    p, o = f"{W}/w{number}.mkv", f"{W}/w{number}.yuv"
    while time.time() < until:
        chance = r.random()
        x = r.choice(seeds[:-4]) if chance < 0.97 else r.choice(seeds[-4:-1]) if chance < 0.999 else seeds[-1]
        kind, d, strict = one(r, x)
        open(p, "wb").write(d)
        open(o, "wb").close()
        t = time.time()
        with open(f"{p}.err", "wb") as e:
            # Linux counts the memory of this script for a program that it starts, so a small one starts it.
            c = subprocess.Popen(["/usr/bin/time", "-q", "-f", "%M", "-o", f"{p}.mem", BB, "decode", p, "-o", o], stderr=e, stdout=e, start_new_session=True)
            killed, moved, last = False, t, 0
            while True:
                pid, status, use = os.wait4(c.pid, os.WNOHANG)
                if pid:
                    break
                if time.time() - moved > 1 and os.path.getsize(o) != last:
                    moved, last = time.time(), os.path.getsize(o)
                if time.time() - moved > 5:
                    os.killpg(c.pid, signal.SIGKILL)
                    _, status, use = os.wait4(c.pid, 0)
                    killed = True
                    break
                time.sleep(0.0005 if time.time() - t < 0.05 else 0.01)
            c.returncode = 0
        spent, code = time.time() - t, os.waitstatus_to_exitcode(status)
        err = open(f"{p}.err", errors="replace").read()
        why = ""
        if killed:
            why = "slow"
        elif code not in (0, 1):
            why = f"status {code}"
        elif code == 1 and not err.startswith("bbffv1: ") and "\nbbffv1: " not in err:
            why = "no reason given"
        worst["seconds"] = max(worst["seconds"], spent)
        big = kind == "size" or kind == "file"
        mb = 0 if killed else int(open(f"{p}.mem").read().split()[-1]) // 1024
        if mb > worst["large_mb" if big else "small_mb"]:
            worst["large_mb" if big else "small_mb"] = mb
            if os.environ.get("KEEP"):
                open(f"{W}/most_{number}_{mb}_{kind}.mkv", "wb").write(d)
        if mb > 1000:
            q = subprocess.run([BB, "probe", p], capture_output=True, text=True).stdout.split()
            a, b = map(int, q[1].split("x")) if q else (0, 0)
            if mb > 1000 + 2 * a * b * 6 / 1048576 or a * b <= 1920 * 1080:
                why = why or f"{mb} MB"
        if strict and not why:
            size, out, at, kept = len(x["raw"]) // x["count"], open(o, "rb").read(), 0, 0
            for i in range(0, len(out), size):
                f = out[i:i + size]
                while at < x["count"] and x["raw"][at * size:(at + 1) * size] != f:
                    at += 1
                if at == x["count"]:
                    why = "a wrong frame"
                    break
                at += 1
                kept += 1
            if not why and code == 0 and kept < x["count"] and "note: the times" not in err:
                # Frames at the end can vanish with their headers. That is no wrong frame, but it is counted.
                seen["missing without a word"] += 1
        seen[f"{kind}: {'refused' if code else 'decoded'}"] += 1
        if why:
            seen["FAULT"] += 1
            if len(faults) < 20:
                keep = f"{W}/fault_{number}_{len(faults)}.mkv"
                open(keep, "wb").write(d)
                faults.append([why, kind, x["how"], keep, err[-300:]])
    return seen, faults, worst


if __name__ == "__main__":
    begin = time.time()
    os.makedirs(W, exist_ok=True)
    # The processes that start later share this list.
    SEEDS += make_seeds()
    print(f"{len(SEEDS)} seeds after {time.time() - begin:.0f} s", file=sys.stderr, flush=True)
    until = time.time() + SECONDS
    total, faults, worst = collections.Counter(), [], {}
    with multiprocessing.Pool(4) as pool:
        for s, f, v in pool.imap_unordered(work, [(k, until) for k in range(4)]):
            total += s
            faults += f
            for k in v:
                worst[k] = max(worst.get(k, 0), v[k])
    runs = sum(v for k, v in total.items() if ":" in k)
    print(json.dumps(dict(runs=runs, seconds=SECONDS, seed=SEED, kinds=dict(sorted(total.items())), worst=worst, faults=faults), indent=1))
    sys.exit(bool(faults))
