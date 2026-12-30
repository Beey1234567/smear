"""The official test vectors: vectors.py VECTOR OPUS_COMPARE VECTOR_DIR OUT.json
VECTOR is opus.vector, OPUS_COMPARE the program of RFC 6716, VECTOR_DIR the vectors of RFC 8251. Stereo and mono."""
import concurrent.futures as cf, json, re, subprocess, sys, tempfile

vector, compare, where, book = sys.argv[1:5]


def one(job):
    n, ch = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        r = subprocess.run([vector, f"{where}/testvector{n:02}.bit", t + "/o", str(ch)], stderr=subprocess.PIPE, text=True, check=True).stderr
        packets, wrong = map(int, re.search(r"(\d+) packets, (\d+) with a wrong state", r).groups())
        c = subprocess.run([compare] + (["-s"] if ch == 2 else []) + ["-r", "48000", f"{where}/testvector{n:02}.dec", t + "/o"], stderr=subprocess.PIPE, text=True)
        m = re.search(r"metric: ([\d.]+) %", c.stderr)
    return dict(vector=n, channels=ch, packets=packets, wrong_states=wrong, passes=c.returncode == 0 and "PASSES" in c.stderr, percent=float(m.group(1)) if m else None)


with cf.ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(one, [(n, ch) for n in range(1, 13) for ch in (2, 1)]))
json.dump(rows, open(book, "w"), indent=0)
for r in rows:
    print(r)
print(sum(r["passes"] for r in rows), "of", len(rows), "pass;", sum(r["packets"] for r in rows if r["channels"] == 2), "packets,", sum(r["wrong_states"] for r in rows), "wrong states")
