"""Writes files that are correct in form but ask for as much work or memory as they can.

Usage: make_hostile.py OUT_DIR
Random damage seldom finds these. MP4 files have a hole in place of the media data, which takes no space on the
disk; the transport streams together take about 2 GB.
"""
import os
import struct
import sys

SPS = bytes.fromhex("6764000cacd941419f9f011000000300100000030320f1429960")
PPS = bytes.fromhex("68ef8fcb")


def box(kind, *parts):
    body = b"".join(parts)
    return struct.pack(">I4s", len(body) + 8, kind.encode()) + body


def full(kind, version, flags, *parts):
    return box(kind, struct.pack(">I", version << 24 | flags), *parts)


def table(*rows):
    return struct.pack(">I", len(rows)) + b"".join(struct.pack(">" + "I" * len(r), *r) for r in rows)


MATRIX = struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
AVCC = box("avcC", b"\x01\x64\x00\x0c\xff\xe1", struct.pack(">H", len(SPS)), SPS, b"\x01", struct.pack(">H", len(PPS)), PPS)
MP4A = box("mp4a", struct.pack(">6xHHHIHHHHI", 1, 0, 0, 0, 2, 16, 0, 0, 48000 << 16),
           full("esds", 0, 0, bytes.fromhex("0319000200" "0411" "4015000000" "00000000" "00000000" "0502" "1190" "060102")))


def picture_entry(avcc):
    return box("avc1", struct.pack(">6xH16xHHIIIH32xHH", 1, 320, 180, 0x480000, 0x480000, 0, 1, 24, 0xFFFF), avcc)


def track(number, handler, packets, size, offsets, rate=1000, delta=1, stsc=None, keys=None, avcc=AVCC):
    entry = MP4A if handler == b"soun" else picture_entry(avcc)
    parts = [full("stsd", 0, 0, struct.pack(">I", 1), entry), full("stts", 0, 0, table((packets, delta))),
             full("stsc", 0, 0, table(*(stsc or [(1, packets, 1)]))), full("stsz", 0, 0, struct.pack(">II", size, packets)),
             full("stco", 0, 0, table(*[(o,) for o in offsets]))]
    if keys is not None:
        parts.append(full("stss", 0, 0, table(*[(k,) for k in keys])))
    kind = full("smhd", 0, 0, bytes(4)) if handler == b"soun" else full("vmhd", 0, 1, bytes(8))
    minf = box("minf", kind, box("dinf", full("dref", 0, 0, struct.pack(">I", 1), full("url ", 0, 1))), box("stbl", *parts))
    length = min(packets * delta, 0x7FFFFFFF)
    mdia = box("mdia", full("mdhd", 0, 0, struct.pack(">IIIIHH", 0, 0, rate, length, 0x55C4, 0)),
               full("hdlr", 0, 0, struct.pack(">I4s12x", 0, handler), b"x\0"), minf)
    tkhd = full("tkhd", 0, 3, struct.pack(">IIIII8xHHHH", 0, 0, number, 0, length, 0, 0, 0, 0), MATRIX, struct.pack(">II", 320 << 16, 180 << 16))
    return box("trak", tkhd, mdia)


def save(path, media, *tracks, content=b""):
    """A file whose media data is `content` and then a hole."""
    mvhd = full("mvhd", 0, 0, struct.pack(">IIIIIH10x", 0, 0, 1000, 1000, 0x10000, 0x100), MATRIX, bytes(24), struct.pack(">I", 99))
    with open(path, "wb") as f:
        f.write(box("ftyp", b"isom", struct.pack(">I", 512), b"isom"))
        f.write(struct.pack(">I4sQ", 1, b"mdat", media + 16))
        f.write(content)
        f.seek(media - len(content), 1)
        f.write(box("moov", mvhd, *tracks))


def fragments(folder):
    """A segment with one picture, and initialization segments with a million boxes and with a very large one."""
    entry = full("stsd", 0, 0, struct.pack(">I", 1), picture_entry(AVCC))
    tables_ = [full(k, 0, 0, bytes(8 if k == "stsz" else 4)) for k in ("stts", "stsc", "stsz", "stco")]
    minf = box("minf", full("vmhd", 0, 1, bytes(8)), box("dinf", full("dref", 0, 0, struct.pack(">I", 1), full("url ", 0, 1))),
               box("stbl", entry, *tables_))
    mdia = box("mdia", full("mdhd", 0, 0, struct.pack(">IIIIHH", 0, 0, 1000, 0, 0x55C4, 0)),
               full("hdlr", 0, 0, struct.pack(">I4s12x", 0, b"vide"), b"x\0"), minf)
    tkhd = full("tkhd", 0, 3, struct.pack(">IIIII8xHHHH", 0, 0, 1, 0, 0, 0, 0, 0, 0), MATRIX, struct.pack(">II", 320 << 16, 180 << 16))
    mvhd = full("mvhd", 0, 0, struct.pack(">IIIIIH10x", 0, 0, 1000, 0, 0x10000, 0x100), MATRIX, bytes(24), struct.pack(">I", 99))
    mvex = box("mvex", full("trex", 0, 0, struct.pack(">IIIII", 1, 1, 0, 0, 0)))
    for name, extra in (("boxes", box("free") * 1_000_000), ("large", box("free", bytes(20 << 20)))):
        with open(os.path.join(folder, name + ".mp4"), "wb") as f:
            f.write(box("ftyp", b"iso6", bytes(4), b"iso6") + box("moov", mvhd, box("trak", tkhd, mdia), mvex, extra))

    def moof(at):
        return box("moof", full("mfhd", 0, 0, struct.pack(">I", 1)),
                   box("traf", full("tfhd", 0, 0x20000, struct.pack(">I", 1)), full("tfdt", 0, 0, bytes(4)),
                       full("trun", 0, 0x701, struct.pack(">IiIII", 1, at, 100, 20, 0x2000000))))
    with open(os.path.join(folder, "a.m4s"), "wb") as f:
        f.write(moof(len(moof(0)) + 8) + box("mdat", struct.pack(">I", 16) + b"\x65\x88" + bytes([7]) * 14))


def crc(d):
    c = 0xFFFFFFFF
    for b in d:
        c ^= b << 24
        for _ in range(8):
            c = (c << 1 ^ 0x04C11DB7 if c & 0x80000000 else c << 1) & 0xFFFFFFFF
    return struct.pack(">I", c)


def packet(pid, number, payload, start=False):
    """One transport packet; a short payload is filled up in front."""
    head = struct.pack(">BHB", 0x47, (0x4000 if start else 0) | pid, 0x10 | number & 15)
    if len(payload) == 184:
        return head + payload
    n = 183 - len(payload)
    return head[:3] + bytes([0x30 | number & 15, n]) + (b"\0" + b"\xff" * (n - 1) if n else b"") + payload


def tables(streams):
    pat = bytes.fromhex("00b00d0001c100000001e100")
    body = b"\x02" + struct.pack(">H", 0xB000 | 13 + 5 * len(streams)) + bytes.fromhex("0001c10000e101f000")
    for kind, pid in streams:
        body += struct.pack(">BHH", kind, 0xE000 | pid, 0xF000)
    full_ = [b"\0" + x + crc(x) for x in (pat, body)]
    return b"".join(packet(pid, 0, x + b"\xff" * (184 - len(x)), True) for pid, x in zip((0, 0x100), full_))


def clock(t):
    return bytes([0x21 | t >> 29 & 14]) + struct.pack(">HH", (t >> 15 & 0x7FFF) << 1 | 1, (t & 0x7FFF) << 1 | 1)


def pes(kind, t, body):
    return b"\0\0\1" + bytes([kind, 0, 0, 0x80, 0x80, 5]) + clock(t) + body


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    many = 1_400_000
    at = lambda name: os.path.join(out, name)
    # Every packet is said to be a keyframe, but the pictures are zeros or units that say nothing.
    save(at("false_keys.mp4"), many * 300, track(1, b"vide", many, 300, [36]))
    save(at("false_keys_large.mp4"), 1 << 33, track(1, b"vide", many, 6000, [36], stsc=[(1, many, 1)]))
    save(at("small_keys.mp4"), many * 120, track(1, b"vide", many, 120, [36]))
    # As many segments as there can be, each with one real keyframe.
    idr = struct.pack(">I", 16) + b"\x65\x88" + bytes([7]) * 14
    n = 19_500
    save(at("many_segments.mp4"), n * 20, track(1, b"vide", n, 20, [36], rate=10), content=idr * n)
    n = 1_000_000
    save(at("too_many_segments.mp4"), n * 20, track(1, b"vide", n, 20, [36], rate=10), content=idr * n)
    # Pictures 9.9 s apart, with more than a hundred packets for the clock between two of them.
    save(at("pauses.mp4"), many * 20, track(1, b"vide", many, 20, [36], delta=9900, keys=[1]), content=idr * many)
    save(at("pauses_many_keys.mp4"), many * 20, track(1, b"vide", many, 20, [36], delta=9900), content=idr * many)
    # Parameter sets of 2 MB in front of each keyframe.
    large = SPS + bytes([7]) * (65535 - len(SPS))
    n = 100_000
    save(at("large_sets.mp4"), n * 20, track(1, b"vide", n, 20, [36], avcc=box("avcC", b"\x01\x64\x00\x0c\xff\xff",
         (struct.pack(">H", len(large)) + large) * 31, b"\x01", struct.pack(">H", len(PPS)), PPS)), content=idr * n)
    # Sound and picture packets of one byte.
    save(at("small_sound.mp4"), many, track(1, b"soun", many, 1, [36], rate=48000, delta=1024))
    save(at("one_long_segment.mp4"), 40_000_000, track(1, b"vide", many // 2, 20, [36], keys=[1]),
         track(2, b"soun", many // 2, 1, [36], rate=48000, delta=1024), content=idr * (many // 2))
    # All packets are the same large part of the file.
    n = 20_000
    save(at("same_place.mp4"), 30 << 20, track(1, b"vide", n, 30 << 20, [36] * n, stsc=[(1, 1, 1)]))
    # The same with a real keyframe in every packet, so that each is a segment of its own.
    save(at("same_key.mp4"), 30 << 20, track(1, b"vide", n, 30 << 20, [36] * n, rate=10, stsc=[(1, 1, 1)]),
         content=struct.pack(">I", (30 << 20) - 4) + b"\x65\x88" + bytes([7]) * 14)
    # Nothing but boxes: empty ones, and such that hold 64 others.
    os.makedirs(at("often"), exist_ok=True)
    for name, unit in (("boxes", box("free")), ("often/only_boxes", box("free")), ("items", box("meta", bytes(4), box("free") * 64))):
        with open(at(name + ".mp4"), "wb") as f:
            f.write(box("ftyp", b"iso6", bytes(4), b"iso6"))
            for _ in range(100):
                f.write(unit * ((1 << 20) // len(unit)))
    # Pictures of nothing but empty units.
    save(at("empty_units.mp4"), 1 << 30, track(1, b"vide", 32, 32 << 20, [36]), content=idr)

    both = [(0x1B, 0x101), (0x0F, 0x102)]
    head = tables(both)
    slices = b"\0\0\0\1\x09\xf0" + b"\0\0\0\1" + SPS + b"\0\0\0\1" + PPS + b"\0\0\1\x65\x88"
    # A picture in every packet, or many in one.
    with open(at("small_pictures.ts"), "wb") as f:
        f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True))
        block = b"".join(packet(0x101, i, pes(0xE0, i * 100, b"\0\0\1\x41\x9a\7"), True) for i in range(1, 17))
        for _ in range(1_450_000 // 16):
            f.write(block)
    with open(at("tiny_pictures.ts"), "wb") as f:
        f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True))
        body = (b"\0\0\1\x41\x9a" * 40)[:184]
        for _ in range(100_000 // 16):
            f.write(b"".join(packet(0x101, i, body) for i in range(1, 17)))
    # Nothing but start codes, and nothing but zeros.
    for name, body in (("start_codes.ts", (b"\0\0\1" * 62)[:184]), ("zeros.ts", bytes(184)), ("one_picture.ts", b"\7" * 184)):
        with open(at(name), "wb") as f:
            f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True))
            block = b"".join(packet(0x101, i, body) for i in range(1, 17)) * 64
            for _ in range(1000):
                f.write(block)
    # New parameter sets for every picture.
    with open(at("new_settings.ts"), "wb") as f:
        f.write(head)
        for i in range(100_000):
            body = b"\0\0\1" + SPS + b"\0\0\1" + PPS + struct.pack(">I", i | 0x01010101) + b"\1\0\0\1\x65\x88\7"
            f.write(packet(0x101, i, pes(0xE0, i * 3600, body), True))
    # Sound without end while the first picture never comes, and frames of the smallest size.
    frame = lambda n: struct.pack(">HBBBBB", 0xFFF1, 0x4C, 0x80 | n >> 11, n >> 3 & 255, (n & 7) << 5 | 0x1F, 0xFC) + b"\7" * (n - 7)
    for name, size in (("sound_first.ts", 170), ("small_frames.ts", 8)):
        with open(at(name), "wb") as f:
            f.write(head)
            body = pes(0xC0, 0, b"")
            body += frame(size) * ((184 - len(body)) // size)
            block = b"".join(packet(0x102, i, body, True) for i in range(16)) * 64
            for _ in range(1000):
                f.write(block)
    # The clock starts anew with every packet.
    with open(at("jumps.ts"), "wb") as f:
        f.write(head)
        for i in range(200_000):
            f.write(packet(0x101, i, pes(0xE0, i * 2_000_003 % (1 << 33), slices), True))
            f.write(packet(0x102, i, pes(0xC0, i * 3_000_017 % (1 << 33), frame(100)), True))
    # Sync bytes everywhere, but never a packet; the last one so that a search has to look far each time.
    with open(at("sync_bytes.ts"), "wb") as f:
        f.write(head + b"\x47" * (200 << 20))
    with open(at("lost.ts"), "wb") as f:
        f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True) + (b"\x47" * 187 + b"\0" + b"\x47" * 100 + b"\0") * 700_000)
    # Tables without end.
    with open(at("tables.ts"), "wb") as f:
        body = b"\0" + (bytes.fromhex("00b3fd0001c10000") + b"".join(struct.pack(">HH", i + 1, 0xE000 | i + 32) for i in range(253)) + b"abcd")
        block = b"".join(packet(0, i, body[(i % 6) * 184:(i % 6 + 1) * 184].ljust(184, b"\xff"), i % 6 == 0) for i in range(48))
        for _ in range(30_000):
            f.write(block)

    # Playlists that name one file very often, or are nothing but lines.
    os.makedirs(at("often"), exist_ok=True)
    with open(at("often/a.ts"), "wb") as f:
        f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True) + packet(0x102, 0, pes(0xC0, 0, frame(100)), True))
    with open(at("often/large.ts"), "wb") as f:
        f.write(head + packet(0x101, 0, pes(0xE0, 0, slices), True) + packet(0x102, 0, pes(0xC0, 0, frame(100)), True))
        f.write(packet(0x1FFF, 0, b"\xff" * 184) * 50_000)
    fragments(at("often"))
    again = "#EXT-X-DISCONTINUITY\n#EXTINF:1,\na.m4s\n"
    top = "#EXTM3U\n#EXT-X-TARGETDURATION:1\n"
    for name, line, count in (("files", "#EXTINF:1,\na.ts\n", 100_000), ("breaks", "#EXT-X-DISCONTINUITY\n#EXTINF:1,\na.ts\n", 100_000),
                              ("large", "#EXTINF:1,\nlarge.ts\n", 100_000), ("large_allowed", "#EXTINF:1,\nlarge.ts\n", 30),
                              ("boxes", "#EXTINF:1,\nonly_boxes.mp4\n", 1),
                              ("heads", "#EXT-X-MAP:URI=\"boxes.mp4\"\n" + again, 30), ("heads_many", "#EXT-X-MAP:URI=\"boxes.mp4\"\n" + again, 50_000),
                              ("heads_large", "#EXT-X-MAP:URI=\"large.mp4\"\n" + again, 12),
                              ("ranges", "#EXTINF:1,\n#EXT-X-BYTERANGE:752@0\na.ts\n", 100_000), ("lines", "\n", 15_000_000),
                              ("tags", "#EXT-X-MAP:URI=\"a.ts\"\n", 600_000), ("long", "#" + "=," * 7_000_000, 1)):
        with open(at("often/%s.m3u8" % name), "w") as f:
            f.write(top + line * count + ("\n#EXTINF:1,\na.ts\n" if count > 100_000 or count == 1 else "") + "#EXT-X-ENDLIST\n")


main()
