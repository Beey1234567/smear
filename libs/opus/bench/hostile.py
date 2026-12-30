"""Files made by hand to waste time or memory: hostile.py BBOPUS OUT.json
Each is given to the tool; a crash, more than 5 s or more than 512 MB is a fault."""
import json, os, struct, subprocess, sys, tempfile, time

tool, book = os.path.abspath(sys.argv[1]), sys.argv[2]
T = []
for i in range(256):
    c = i << 24
    for _ in range(8):
        c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if c & 0x80000000 else c << 1
    T.append(c)


def page(flags, granule, number, segments, body, serial=1):
    h = b"OggS\0" + bytes([flags]) + struct.pack("<QIII", granule, serial, number, 0) + bytes([len(segments)]) + bytes(segments) + body
    c = 0
    for b in h:
        c = ((c << 8) & 0xFFFFFFFF) ^ T[(c >> 24) ^ b]
    return h[:22] + struct.pack("<I", c) + h[26:]


def head(channels=2, skip=0, gain=0):
    return page(2, 0, 0, [19], b"OpusHead\1" + bytes([channels]) + struct.pack("<HIhB", skip, 48000, gain, 0)) + page(0, 0, 1, [16], b"OpusTags" + bytes(8))


def many(n, samples, body, serial_from=2):
    """The same page again and again; only the first one has the right number, so gaps are looked for at each."""
    p = page(0, 0xFFFFFFFFFFFFFFFF, serial_from, [len(body)] * 255, body * 255)
    return p * n


def write(path, name):
    f = open(path, "wb")
    if name == "seven million packets of one byte (nothing to say)":
        f.write(head() + many(27500, 0, b"\xfc"))
    elif name == "nine million packets":
        f.write(head() + many(36000, 0, b"\xfc"))
    elif name == "packets of 120 ms of silence, one byte each, 3 days":
        f.write(head() + many(8000, 0, b"\xff\x06"))
    elif name == "a million empty packets of 2.5 ms behind one of SILK":
        f.write(head() + page(0, 960, 2, [20], b"\x08" + b"\xb5\x37\x12\x2e\x07\x90\xe4\xc6\x3b\xe5\xca\xd9\x54\x64\x29\x13\xf0\x40\x00") + many(4000, 0, b"\xe0"))
    elif name == "pages that each jump ten seconds":
        for i in range(3000):
            f.write((head() if i == 0 else b"") + page(0, i * 480960 + 960, 2 + 2 * i, [1], b"\xfc"))
    elif name == "a hundred thousand streams":
        one = head() + page(4, 960, 2, [1], b"\xfc")
        f.write(one * 100000)
    elif name == "one packet over 1000 pages":
        f.write(head())
        for i in range(1000):
            f.write(page(1 if i else 0, 0xFFFFFFFFFFFFFFFF, 2 + i, [255] * 255, bytes(65025)))
    elif name == "64 MB of page starts":
        f.write(head() + b"OggS\0" * 13000000)
    elif name == "granule positions at the limit":
        f.write(head(skip=65535, gain=32767) + page(0, 0x7FFFFFFFFFFFFFFF, 2, [3], b"\xfc\xff\xfe") + page(4, 0xFFFFFFFFFFFFFFFE, 9, [3], b"\xfc\xff\xfe"))
    elif name == "a WAV file that claims 2^63 bytes":
        f.write(b"RF64\xff\xff\xff\xffWAVEds64\x1c\0\0\0" + struct.pack("<QQQI", 1 << 63, 1 << 63, 1 << 62, 0) + b"fmt \x10\0\0\0" + struct.pack("<HHIIHH", 1, 2, 48000, 192000, 4, 16) + b"data\xff\xff\xff\xff" + bytes(1000))
    elif name == "a WAV file at 8001 Hz":
        f.write(b"RIFF\xff\xff\xff\x7fWAVEfmt \x10\0\0\0" + struct.pack("<HHIIHH", 1, 1, 8001, 16002, 2, 16) + b"data" + struct.pack("<I", 2000000) + bytes(2000000))
    elif name == "a WAV file at 191999 Hz":
        f.write(b"RIFF\xff\xff\xff\x7fWAVEfmt \x10\0\0\0" + struct.pack("<HHIIHH", 1, 1, 191999, 383998, 2, 16) + b"data" + struct.pack("<I", 8000000) + os.urandom(8000000))
    f.close()


NAMES = ["seven million packets of one byte (nothing to say)", "nine million packets", "packets of 120 ms of silence, one byte each, 3 days", "a million empty packets of 2.5 ms behind one of SILK",
         "pages that each jump ten seconds", "a hundred thousand streams", "one packet over 1000 pages", "64 MB of page starts", "granule positions at the limit", "a WAV file that claims 2^63 bytes",
         "a WAV file at 8001 Hz", "a WAV file at 191999 Hz"]
rows = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    for name in NAMES:
        write(t + "/in", name)
        a = time.perf_counter()
        p = subprocess.Popen([tool, "encode" if "WAV" in name else "decode", t + "/in", "-o", "/dev/null"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = p.stdout.read().decode("latin1").strip()
        _, status, u = os.wait4(p.pid, 0)
        rows.append(dict(name=name, bytes=os.path.getsize(t + "/in"), exit=os.waitstatus_to_exitcode(status), seconds=round(time.perf_counter() - a, 2), mb=round(u.ru_maxrss / 1024), says=text[-230:]))
        print(rows[-1], flush=True)
json.dump(rows, open(book, "w"), indent=0)
