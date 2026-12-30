"""The same bytes for any number of threads: threads.py BBVORBIS OUT.json FILES ...
Decodes with 1, 2, 3 and 4 threads and with other block lengths, in turn as 16, 24 and 32 bit, and compares the sums."""
import hashlib, json, os, subprocess, sys, tempfile

tool, book = sys.argv[1:3]
rows = []
with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
    for i, f in enumerate(sys.argv[3:]):
        kind = ["s16", "f32", "s24"][i % 3]
        sums = {}
        for name, more in {"1": ["--threads", "1"], "2": ["--threads", "2"], "3": ["--threads", "3"], "4": ["--threads", "4"], "4, blocks of 5000": ["--threads", "4", "--block", "5000"], "1, one block": ["--threads", "1", "--block", "1000000000"]}.items():
            subprocess.run([tool, "decode", f, "--format", kind, "-o", t + "/o"] + more, check=True, stdout=subprocess.DEVNULL)
            sums[name] = hashlib.file_digest(open(t + "/o", "rb"), "sha256").hexdigest()
        rows.append(dict(file=os.path.basename(f), format=kind, equal=len(set(sums.values())) == 1, sum=sums["1"][:16]))
json.dump(rows, open(book, "w"), indent=0)
print(len(rows), "files, equal:", sum(r["equal"] for r in rows), [r for r in rows if not r["equal"]])
