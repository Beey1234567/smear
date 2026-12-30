"""A Matroska file whose DTS packets lack their first bytes ("header stripping", as mkvmerge writes it): stripped.py IN.dts OUT.mkv
The bytes stand once in the track header (RFC 9559, ContentCompSettings)."""
import struct, sys

src, at, frames = open(sys.argv[1], "rb").read()[:3000000], 0, []
while at + 96 < len(src):
    n = (int.from_bytes(src[at + 5:at + 8], "big") >> 4 & 0x3FFF) + 1
    frames.append(src[at:at + n])
    at += n
frames = [f for f in frames if len(f) == len(frames[0])]


def element(name, body):
    if isinstance(body, int):
        body = body.to_bytes(max(1, (body.bit_length() + 7) // 8), "big")
    n = bytes.fromhex(name)
    return n + (len(body) | 1 << 56).to_bytes(8, "big") + body


front = frames[0][:4]
track = b"".join([element("D7", 1), element("73C5", 1), element("83", 2), element("86", b"A_DTS"), element("E1", element("B5", struct.pack(">d", 48000.0)) + element("9F", 6)),
                  element("6D80", element("6240", element("5031", 0) + element("5032", 1) + element("5033", 0) + element("5034", element("4254", 3) + element("4255", front))))])
clusters = b""
for k in range(0, len(frames), 100):
    blocks = b"".join(element("A3", b"\x81" + struct.pack(">h", round(i * 512 / 48)) + b"\x80" + f[4:]) for i, f in enumerate(frames[k:k + 100]))
    clusters += element("1F43B675", element("E7", round(k * 512 / 48)) + blocks)
head = element("1A45DFA3", element("4286", 1) + element("42F7", 1) + element("42F2", 4) + element("42F3", 8) + element("4282", b"matroska") + element("4287", 4) + element("4285", 2))
open(sys.argv[2], "wb").write(head + element("18538067", element("1549A966", element("2AD7B1", 1000000)) + element("1654AE6B", element("AE", track)) + clusters))
open(sys.argv[2] + ".dts", "wb").write(b"".join(frames))
print(len(frames), "frames without", front.hex())
