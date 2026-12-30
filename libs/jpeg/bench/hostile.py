"""Small files that ask for much: largest pictures, many scans, many tables. hostile.py BBJPEG WORKDIR
Prints size of the file, time, peak memory and what bbjpeg says. All follow the syntax as far as the first scan."""
import os, struct, subprocess, sys, time
bb, work = sys.argv[1:3]
os.makedirs(work, exist_ok=True)
# A child counts the memory of its parent at first, so the files are written by one process and tried by a fresh one.
if len(sys.argv) > 3:
    for i in range(int(sys.argv[3])):
        path, name = f"{work}/{i}.jpg", open(f"{work}/{i}.txt").read()
        for threads in ("1", "4"):
            t = time.perf_counter()
            p = subprocess.Popen([bb, "decode", "--threads", threads, path, "-o", f"{work}/h.ppm"], stderr=subprocess.PIPE)
            said = p.stderr.read().decode().strip().replace(path + ": ", "")
            _, status, use = os.wait4(p.pid, 0)
            print(f"{name}, {threads} threads: {os.path.getsize(path)} bytes, {time.perf_counter() - t:.2f} s, {use.ru_maxrss // 1024} MB, status {os.waitstatus_to_exitcode(status)}, {said or 'read'}", flush=True)
            if os.path.exists(f"{work}/h.ppm"): os.remove(f"{work}/h.ppm")
    sys.exit()

seg = lambda m, b: bytes([255, m]) + struct.pack(">H", len(b) + 2) + b
DQT = seg(0xDB, b"\0" + bytes([1] * 64))
# One code of one bit each: a difference of zero; the end of a block.
DC, AC = seg(0xC4, b"\x00" + bytes([1] + [0] * 15) + b"\0"), seg(0xC4, b"\x10" + bytes([1] + [0] * 15) + b"\0")
# The end of 2^14 blocks and more: one code of one bit, 14 bits behind it.
AC_MANY = seg(0xC4, b"\x10" + bytes([1] + [0] * 15) + b"\xe0")

def sof(kind, w, h, n, factors=0x11): return seg(kind, struct.pack(">BHHB", 8, h, w, n) + b"".join(bytes([i + 1, factors if i == 0 else 0x11, 0]) for i in range(n)))
def sos(ids, a=0, b=63, bits=0): return seg(0xDA, bytes([len(ids)]) + b"".join(bytes([i, 0]) for i in ids) + bytes([a, b, bits]))

def blocks(w, h): return ((w + 7) // 8) * ((h + 7) // 8)
big = 16384
files = {}
files["largest, sequential, 3 components"] = b"\xff\xd8" + DQT + DC + AC + sof(0xC0, big, big, 3) + sos([1, 2, 3]) + bytes(blocks(big, big) * 3 // 4 + 8) + b"\xff\xd9"
files["largest, one row of units"] = b"\xff\xd8" + DQT + DC + AC + sof(0xC0, 65535, 4096, 3, 0x22) + sos([1, 2, 3]) + bytes(65536 * 4096 // 64 * 6 // 16 + 64) + b"\xff\xd9"
files["largest, a file of nothing"] = b"\xff\xd8" + DQT + DC + AC + sof(0xC0, big, big, 3) + sos([1, 2, 3]) + bytes(1000) + b"\xff\xd9"
dc_scan = lambda n, size: sos(list(range(1, n + 1)), 0, 0, 0) + bytes(blocks(*size) * n // 8 + 8)
for scans in (15, 400):
    for n, size in ((3, (11584, 11584)), (1, (big, big)), (1, (4096, 4096))):
        one = bytes([0x00, 0x00]) * (blocks(*size) // 16384 * 15 // 16 + 2)
        body = b"\xff\xd8" + DQT + DC + AC_MANY + sof(0xC2, *size, n) + dc_scan(n, size)
        body += b"".join(sos([1 + i % n], 1, 63, 0x10 if i >= n else 0x01) + one for i in range(scans))
        files[f"progressive {size[0]}x{size[1]}, {n} components, {scans} scans"] = body + b"\xff\xd9"
files["a million tables"] = b"\xff\xd8" + (DC + AC) * 500000 + DQT + sof(0xC0, 8, 8, 1) + sos([1]) + bytes(8) + b"\xff\xd9"
files["a marker for every unit"] = b"\xff\xd8" + DQT + DC + AC + sof(0xC0, 8192, 8192, 1) + seg(0xDD, b"\0\1") + sos([1]) + b"".join(b"\x3f\xff" + bytes([0xD0 + i % 8]) for i in range(1024 * 1024 - 1)) + b"\x3f\xff\xd9"
files["65535 components of nothing"] = b"\xff\xd8" + seg(0xC0, b"\x08\xff\xff\xff\xff\xff" + bytes(300))
for i, (name, body) in enumerate(files.items()):
    open(f"{work}/{i}.jpg", "wb").write(body)
    open(f"{work}/{i}.txt", "w").write(name)
subprocess.run([sys.executable, "-I", __file__, bb, work, str(len(files))], check=True)
