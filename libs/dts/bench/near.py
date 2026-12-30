"""Compares two WAV files with 32 bit floating point samples, or two of whole numbers: near.py A.wav B.wav
Prints for each channel the largest and the mean square difference in steps of 16 bits, and the gain between them."""
import sys
import numpy as np


def read(path):
    b = np.memmap(path, np.uint8, "r")
    at, f = 12, None
    while True:
        name, n = bytes(b[at:at + 4]), int.from_bytes(b[at + 4:at + 8], "little")
        at += 8
        if name == b"fmt ":
            f = bytes(b[at:at + n])
        if name == b"data":
            break
        at += n + n % 2
    tag, ch, rate = (int.from_bytes(f[i:j], "little") for i, j in ((0, 2), (2, 4), (4, 8)))
    bits = int.from_bytes(f[14:16], "little")
    if tag == 0xFFFE:
        tag = f[24]
    raw = b[at:] if n >= 0xFFFFFFFE or name == b"" else b[at:at + n]
    raw = raw[:len(raw) // (ch * bits // 8) * (ch * bits // 8)]
    if tag == 3:
        x = raw.view("<f4").astype(np.float64) * 32768
    elif bits == 16:
        x = raw.view("<i2").astype(np.float64)
    elif bits == 32:
        x = raw.view("<i4") / 65536
    else:
        t = raw.reshape(-1, 3).astype(np.int32)
        x = ((t[:, 0] << 8 | t[:, 1] << 16 | t[:, 2] << 24) / 65536)
    return x.reshape(-1, ch), rate


def compare(a, b):
    n = min(len(a), len(b))
    d = a[:n] - b[:n]
    return np.abs(d).max(axis=0), np.sqrt((d * d).mean(axis=0))


if __name__ == "__main__":
    (a, ra), (b, rb) = read(sys.argv[1]), read(sys.argv[2])
    print("lengths", a.shape, b.shape, "rates", ra, rb)
    if a.shape[1] == b.shape[1]:
        n = min(len(a), len(b))
        most, rms = compare(a, b)
        gain = [(a[:n, c] @ b[:n, c]) / max(b[:n, c] @ b[:n, c], 1e-9) for c in range(a.shape[1])]
        print("largest", most.round(5), "\nrms", rms.round(6), "\ngain", np.round(gain, 8), "\nloudest", np.abs(a).max(axis=0).round(1), np.abs(b).max(axis=0).round(1))
