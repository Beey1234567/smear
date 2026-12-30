"""Files made to upset the reader: hostile.py BBDTS WORK_DIR [OUT.json]. Each must end with status 0 or 1 within 5 s and 256 MB, and a
refused one must leave no file behind."""
import json, os, random, subprocess, sys, time

tool, work = sys.argv[1], sys.argv[2]
os.makedirs(work, exist_ok=True)
r = random.Random(1)
MB = 1 << 20


def head(size, steps=16, mode=9, rate=13, low=2):
    v = n = 0
    for x, k in ((0x7FFE8001, 32), (1, 1), (31, 5), (0, 1), (steps - 1, 7), (size - 1, 14), (mode, 6), (rate, 4), (24, 5), (0, 1), (0, 4), (0, 3), (0, 1), (0, 1), (low, 2),
                 (1, 1), (0, 1), (7, 4), (0, 2), (6, 3), (0, 2), (0, 4)):
        v, n = v << k | x, n + k
    return (v << -n % 8).to_bytes((n + 7) // 8, "big")


cases = {
    "false beginnings everywhere, each naming another next frame": b"".join(head(r.randint(96, 16384)) + bytes(6) for _ in range(50000)) * 100,
    "false beginnings, all naming the same distance": (head(16384) + bytes(6)) * (100 * MB // 20),
    "valid headers, nothing behind them": (head(96) + bytes(82)) * (100 * MB // 96),
    "the smallest frames with the most sound": (head(96, 128) + bytes(82)) * (4 * MB // 96),
    "sync words without a header": bytes.fromhex("7ffe8001") * (25 * MB),
    "sync words of substreams": bytes.fromhex("64582025") * (25 * MB),
    "ones": b"\xff" * (100 * MB),
    "zeros": bytes(100 * MB),
    "random bytes": random.Random(2).randbytes(100 * MB),
    "empty": b"",
    "three bytes": b"\x7f\xfe\x80",
    "a header alone": head(2012),
    "rate changes in every frame": b"".join(head(96, rate=k % 2 + 12) + bytes(82) for k in range(200)) * 1000,
    "arrangement changes in every frame": b"".join(head(96, mode=k % 10) + bytes(82) for k in range(200)) * 1000,
}
rows = []
only = os.environ.get("ONLY", "")
for name, data in cases.items():
    if only not in name:
        continue
    src, out = f"{work}/hostile.dts", f"{work}/hostile.wav"
    open(src, "wb").write(data)
    for more in ([], ["--extensions"]):
        if os.path.exists(out):
            os.remove(out)
        a = time.perf_counter()
        try:
            p = subprocess.run(["/usr/bin/time", "-q", "-f", "%M", tool, "decode", src, "-o", out, *more], capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            print("BAD more than 20 s ", name, flush=True)
            rows.append(dict(case=name, bytes=len(data), options=more, seconds=20, good=False))
            continue
        s = time.perf_counter() - a
        said, wrong = p.stdout, p.stderr
        peak = wrong.strip().splitlines()[-1]
        ok = p.returncode in (0, 1) and s < 5 and int(peak) < 262144 and (p.returncode == 0) == os.path.exists(out)
        rows.append(dict(case=name, bytes=len(data), options=more, status=p.returncode, seconds=round(s, 2), mb=round(int(peak) / 1024, 1), said=(said or wrong)[:300], good=ok))
        print("ok " if ok else "BAD", f"{s:5.2f} s {int(peak) / 1024:6.1f} MB status {p.returncode}  {name} {' '.join(more)}", flush=True)
    os.remove(src)
    if os.path.exists(out):
        os.remove(out)
if len(sys.argv) > 3:
    json.dump(rows, open(sys.argv[3], "w"), indent=1)
