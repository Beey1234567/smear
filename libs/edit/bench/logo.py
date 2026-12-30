"""Draws a logo with soft edges, a half-transparent body and a colour gradient. python3 logo.py WIDTH HEIGHT OUT.png"""
import math, struct, sys, zlib

w, h, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rows = bytearray()
for y in range(h):
    rows.append(0)
    for x in range(w):
        # A ring and a rounded plate, each with an edge three pixels wide.
        u, v = (x + 0.5) / h, (y + 0.5) / h
        dx, dy = max(abs(u - w / h / 2) - w / h / 2 + 0.2, 0), max(abs(v - 0.5) - 0.3, 0)
        plate = min(1, max(0, (0.18 - math.hypot(dx, dy)) * h / 3))
        ring = min(1, max(0, (0.06 - abs(math.hypot(u - 0.5, v - 0.5) - 0.28)) * h / 3))
        a = plate * 0.6 * (1 - ring) + ring
        r = 230 * ring + (1 - ring) * 255 * u * h / w
        g = 60 * ring + (1 - ring) * 160 * v
        b = 20 * ring + (1 - ring) * 255 * (1 - u * h / w)
        rows += bytes((int(r), int(g), int(b), int(a * 255 + 0.5)))
chunk = lambda n, d: struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
open(out, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))
