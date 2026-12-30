"""Files made by hand to waste time or memory: hostile.py BBVORBIS OUT.json [WORDS_IN_THE_NAME]
Each is given to the tool, with /dev/null as output; a crash, more than 5 s or more than 512 MB is a fault. Files with days of
sound in a few bytes take longer than 5 s because there is so much to decode; for them the time for a day of sound is given."""
import json, os, struct, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_streams import Pen, crc, float32, ilog

tool, book = os.path.abspath(sys.argv[1]), sys.argv[2]
want = sys.argv[3] if len(sys.argv) > 3 else ""
NONE = 0xFFFFFFFFFFFFFFFF


def page(flags, granule, number, segments, body, serial=1):
    h = b"OggS\0" + bytes([flags]) + struct.pack("<QIII", granule, serial, number, 0) + bytes([len(segments)]) + bytes(segments) + body
    return h[:22] + struct.pack("<I", crc(h)) + h[26:]


def first(channels=2, rate=48000, b0=8, b1=13):
    return page(2, 0, 0, [30], b"\x01vorbis" + struct.pack("<IBIiii", 0, channels, rate, 0, 0, 0) + bytes([b0 | b1 << 4, 1]))


def put_book(p, words, dims, kind=0, count=0):
    """A codebook with codes of equal length in few bytes; words is a power of two."""
    p.put(0x564342, 24); p.put(dims, 16); p.put(words, 24)
    l = ilog(words) - 1
    if l == 0:
        p.put(0, 2); p.put(0, 5)
    else:
        p.put(1, 1); p.put(l - 1, 5); p.put(words, ilog(words))
    p.put(kind, 4)
    if kind:
        p.put(float32(-1.0), 32); p.put(float32(0.5), 32); p.put(0, 4); p.put(0, 1)
        p.put((1 << count) - 1, count)


def third(books=lambda p: put_book(p, 2, 1), nbooks=1, mode_long=1, floor0=None, residue=None):
    p = Pen()
    p.put(nbooks - 1, 8)
    books(p)
    p.put(0, 6); p.put(0, 16)
    p.put(0, 6)
    if floor0:
        order, size, book = floor0
        p.put(0, 16); p.put(order, 8); p.put(44100, 16); p.put(size, 16); p.put(1, 6); p.put(1, 8); p.put(0, 4); p.put(book, 8)
    else:
        p.put(1, 16); p.put(0, 5); p.put(0, 2); p.put(5, 4)
    begin, end, part, classes, class_book, cascade, vq = residue or (0, 0, 1, 1, 0, 0, 0)
    p.put(0, 6); p.put(2, 16); p.put(begin, 24); p.put(end, 24); p.put(part - 1, 24); p.put(classes - 1, 6); p.put(class_book, 8)
    for _ in range(classes):
        p.put(cascade & 7, 3); p.put(1, 1); p.put(cascade >> 3, 5)
    for _ in range(classes * bin(cascade).count("1")):
        p.put(vq, 8)
    p.put(0, 6); p.put(0, 16); p.put(0, 2); p.put(0, 2); p.put(0, 24)
    p.put(0, 6); p.put(mode_long, 1); p.put(0, 40); p.put(1, 1)
    return b"\x05vorbis" + p.bytes()


def lace(n):
    return [255] * (n // 255) + [n % 255]


def heads(t=None, second=b"\x03vorbis" + bytes(8) + b"\1", **k):
    t = t or third()
    segs, body = lace(len(second)) + lace(len(t)), second + t
    out, n, going = [first(**k)], 1, 0
    while segs:
        now, segs = segs[:255], segs[255:]
        s = sum(now)
        out.append(page(going, 0, n, now, body[:s]))
        body, going, n = body[s:], int(now[-1] == 255), n + 1
    return b"".join(out), n


def many(n, body):
    """The same page of 255 packets again and again."""
    return page(0, NONE, 7, [len(body)] * 255, body * 255) * n


def write(f, name):
    if name.startswith("eight million packets"):
        f.write(heads(b0=6, b1=6)[0] + many(31000, b"\x06"))
    elif name.startswith("nine million packets"):
        f.write(heads(b0=6, b1=6)[0] + many(36000, b"\x06"))
    elif name == "ten million empty packets":
        f.write(heads()[0] + many(40000, b""))
    elif name.startswith("a day of silence"):
        f.write(heads(channels=8)[0] + many(3971, b"\x06"))
    elif name.startswith("a day of floors of kind 0"):
        t = third(lambda p: put_book(p, 2, 1, 1, 2), floor0=(255, 65535, 0))
        f.write(heads(t, channels=1)[0] + many(3971, b"\xaa" * 36)[:])
    elif name.startswith("a day of residues"):
        t = third(lambda p: (put_book(p, 2, 1), put_book(p, 2, 1, 1, 2)), 2, residue=(0, 65536, 1, 1, 0, 0xFF, 1))
        f.write(heads(t, channels=8)[0] + many(400, b"\xf6" + b"\xff" * 50))
    elif name == "pages that each jump ten seconds":
        h, n = heads()
        f.write(h + b"".join(page(0, i * 480000 + 4096, n + 2 * i, [1], b"\x06") for i in range(30000)))
    elif name == "a hundred thousand streams":
        h, n = heads()
        f.write((h + page(4, 4096, n, [1, 1], b"\x06\x06")) * 100000)
    elif name == "streams that each ask for the largest codebooks":
        for i in range(3000):
            # Never the same setup twice.
            t = third(lambda p: (put_book(p, 262144, 16, 1, 2), put_book(p, 2, 1 + i % 60000)), 2)
            h, n = heads(t)
            f.write(h + page(4, 4096, n, [1, 1], b"\x06\x06"))
    elif name == "the largest codebooks that are allowed":
        f.write(heads(third(lambda p: (put_book(p, 262144, 16, 2, 4194304), put_book(p, 524288, 1)), 2))[0] + many(10, b"\x06"))
    elif name == "a book with 16 million words in a few bytes":
        f.write(heads(third(lambda p: put_book(p, 8388608, 1)))[0] + many(1, b"\x06"))
    elif name == "a book with 65535 dimensions":
        f.write(heads(third(lambda p: put_book(p, 2, 65535, 1, 1)))[0] + many(10, b"\x06"))
    elif name == "a comment of 200 MB":
        f.write(heads(second=b"\x03vorbis" + bytes(200_000_000))[0] + many(1, b"\x06"))
    elif name == "a setup of 100 MB":
        f.write(heads(third() + bytes(100_000_000))[0] + many(1, b"\x06"))
    elif name == "a packet of 100 MB":
        h, n = heads()
        f.write(h)
        for i in range(1540):
            f.write(page(1 if i else 0, NONE, n + i, [255] * 255, b"\x06" + bytes(65024)))
    elif name == "64 MB of page starts":
        f.write(heads()[0] + b"OggS\0" * 13000000)
    elif name == "pages inside of pages that are all damaged":
        inner = b"OggS\0" + bytes(21) + bytes([255]) + bytes([255] * 255)
        f.write(heads()[0] + (inner * 200000)[:40_000_000])
    elif name == "granule positions at the limit":
        h, n = heads()
        f.write(h + page(0, 0x7FFFFFFFFFFFFFFF, n, [1, 1], b"\x06\x06") + page(4, 0xFFFFFFFFFFFFFFFE, n + 5, [1, 1], b"\x06\x06"))
    elif name == "a hundred million samples in a second":
        h, n = heads(rate=100_000_000, channels=8)
        f.write(h + b"".join(page(0, i * 900_000_000, n + 2 * i, [1, 1], b"\x06\x06") for i in range(2000)))


NAMES = ["eight million packets of the shortest blocks", "nine million packets of the shortest blocks", "ten million empty packets", "a day of silence, 8 channels", "a day of floors of kind 0 with 255 coefficients",
         "a day of residues, 8 passes, 8 channels, a tenth of it", "pages that each jump ten seconds", "a hundred thousand streams", "streams that each ask for the largest codebooks",
         "the largest codebooks that are allowed", "a book with 16 million words in a few bytes", "a book with 65535 dimensions",
         "a comment of 200 MB", "a setup of 100 MB", "a packet of 100 MB", "64 MB of page starts",
         "pages inside of pages that are all damaged", "granule positions at the limit", "a hundred million samples in a second"]
rows = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    for name in [n for n in NAMES if want in n]:
        with open(t + "/in", "wb") as f:
            write(f, name)
        a = time.perf_counter()
        # `time` measures the tool alone; a child of this program begins with the memory of its parent.
        p = subprocess.run(["/usr/bin/time", "-f", "%M", "-o", t + "/mb", tool, "decode", t + "/in", "-o", "/dev/null"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = p.stdout.decode("latin1").strip()
        rows.append(dict(name=name, bytes=os.path.getsize(t + "/in"), exit=p.returncode, seconds=round(time.perf_counter() - a, 2), mb=round(int(open(t + "/mb").read().split()[-1]) / 1024), says=text[-260:]))
        print(rows[-1], flush=True)
json.dump(rows, open(book, "w"), indent=0)
