"""Damaged files for the real program: hostile.py BBMP3 SEEDS_DIR SECONDS SEED OUT.json [encode]

Bytes of small MP3 files (or of WAV files, for the encoder) are changed, cut, repeated or put in between. bbmp3 must end with exit status 0 or 1 within 5 s, use
at most 256 MB, print JSON or a message, and leave no output after an error. Failing inputs are kept beside OUT.json."""
import json, os, random, shutil, subprocess, sys, tempfile, time

BB, SEEDS, SECONDS, SEED, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
ENCODE = sys.argv[6:] == ["encode"]
R = random.Random(SEED)
T = tempfile.mkdtemp(dir="/dev/shm")
files = [open(f"{SEEDS}/{f}", "rb").read() for f in sorted(os.listdir(SEEDS))]

def spoil(b):
    b = bytearray(b)
    for _ in range(R.choice([1, 1, 2, 4, 8, 30])):
        at = R.randrange(len(b)) if R.random() < .5 else R.randrange(min(len(b), 60 if ENCODE else 400)); k = R.random()
        if k < .35: b[at] = R.randrange(256)
        elif k < .55: b[at] ^= 1 << R.randrange(8)
        elif k < .65 and ENCODE: w = R.choice([1, 2, 4, 8]); b[at:at + w] = (R.choice([0, 1, 2, 3, 7, 8, 0x7f, 0xff, 0xfffe, 0xffff, 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff, 1 << 63, (1 << 64) - 1]) & ((1 << 8 * w) - 1)).to_bytes(w, "little")
        elif k < .65: b[at:at + 4] = R.choice([b"\xff\xfb\x90\x64", b"\xff\xf3\x14\xc4", b"\xff\xe3\x18\xc4", b"\xff\xff\xff\xff", bytes(4), b"\x7f\xff\xff\xff"])
        elif k < .75: del b[at:at + R.randrange(1, 800)]
        elif k < .85: b[at:at] = R.randbytes(R.randrange(1, 800))
        elif k < .93:
            tag = bytearray(R.choice([b"ID3\x04\0\0", b"ID3\x03\0\x10", b"APETAGEX\xd0\x07\0\0", b"TAG", b"Xing\0\0\0\x0f"])); tag += bytes(R.choice([0, 1, 127, 255]) for _ in range(20))
            at = R.choice([0, at]); b[at:at] = tag
        elif k < .97: del b[at:]
        elif len(b) < 200000: b *= 3
        if not b: b = bytearray(b"\xff")
    return bytes(b)

runs, codes, bad, slow, most, longest = 0, {}, [], 0, 0, 0
stop = time.time() + SECONDS
i, o = f"{T}/i.mp3", f"{T}/o.wav"
while time.time() < stop:
    d = spoil(R.choice(files)); open(i, "wb").write(d)
    if os.path.exists(o): os.remove(o)
    kind = R.choice(["s16", "s24", "f32"])
    with open(f"{T}/out", "wb+") as so, open(f"{T}/err", "wb+") as se:
        t = time.monotonic(); p = subprocess.Popen(["timeout", "-s", "KILL", "5", "/usr/bin/time", "-q", "-f", "%M", "-o", f"{T}/memory", BB, *(["encode", i, "--bitrate", R.choice(["128", "192", "320"])] if ENCODE else ["decode", i, "--format", kind]), "-o", o], stdout=so, stderr=se)
        _, status, use = os.wait4(p.pid, 0); p.returncode = 0; t = time.monotonic() - t
        so.seek(0); se.seek(0); a, e = so.read(), se.read().decode(errors="replace")
    # The memory is taken by a small program in between: a new process starts with the memory of the one that made it.
    try: megabytes = int(open(f"{T}/memory").read().split()[-1]) / 1024
    except (OSError, ValueError, IndexError): megabytes = 0
    code = os.waitstatus_to_exitcode(status); runs += 1; codes[code] = codes.get(code, 0) + 1; slow = max(slow, t); most = max(most, round(megabytes, 1)); longest = max(longest, len(d))
    why = None
    if code not in (0, 1): why = f"exit {code}"
    elif megabytes > 256: why = "memory"
    elif code == 1 and not e.startswith("bbmp3: "): why = "no message"
    elif code == 1 and os.path.exists(o): why = "output left behind"
    elif code == 0:
        try: json.loads(a)
        except ValueError: why = "answer is not JSON"
    if why:
        n = f"bad{SEED}_{len(bad)}.mp3"; bad.append(dict(why=why, file=n, stderr=e[:300]))
        if len(bad) <= 20: open(os.path.join(os.path.dirname(os.path.abspath(OUT)), n), "wb").write(d)
json.dump(dict(runs=runs, seconds=SECONDS, exit_codes=codes, slowest_seconds=round(slow, 3), highest_memory_mb=most, longest_input=longest, bad=bad), open(OUT, "w"), indent=0)
print(runs, "runs", codes, "slowest %.3f s, %.1f MB," % (slow, most), len(bad), "bad", bad[:3]); shutil.rmtree(T)
