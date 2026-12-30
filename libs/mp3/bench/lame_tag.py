"""Check the two CRC-16 fields of an Info/Xing frame in raw bbmp3 output."""

import struct


def crc16(data):
    """Reference bit-at-a-time CRC-16/ARC, reflected polynomial 0x8005."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return crc


def check_lame_crc(raw):
    word = int.from_bytes(raw[:4], "big")
    assert word >> 16 == 0xFFFB
    rate = (44100, 48000, 32000)[(word >> 10) & 3]
    kbps = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)[(word >> 12) & 15]
    first = 144000 * kbps // rate + ((word >> 9) & 1)
    off = 21 if (word >> 6) & 3 == 3 else 36
    assert raw[off:off + 4] in (b"Info", b"Xing")
    assert int.from_bytes(raw[off + 4:off + 8], "big") == 15
    assert off + 156 <= first < len(raw)
    music, tag = struct.unpack_from(">HH", raw, off + 152)
    assert music == crc16(memoryview(raw)[first:]), "incorrect music CRC"
    assert tag == crc16(raw[:off + 154]), "incorrect tag CRC"
