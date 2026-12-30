"""The same result for every number of threads, over HTTP and HTTPS, and the same as from the local file.

Usage: same.py BBNET BBMP4 BBTHUMBS CA.pem OUT.json URL_BASE TLS_BASE DIR FILE...   (FILEs are names in DIR, which the
server gives out)
"""
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

TOOL, MP4, THUMBS, CA, OUT, HTTP, HTTPS, DIR = sys.argv[1:9]


def digest(path):
    h = hashlib.sha256()
    names = sorted(os.listdir(path)) if os.path.isdir(path) else [""]
    for n in names:
        h.update(n.encode() + open(os.path.join(path, n) if n else path, "rb").read())
    return h.hexdigest()


def job(x):
    name, what, how, threads = x
    d = tempfile.mkdtemp(dir="/dev/shm")
    try:
        out = d + "/o"
        source = {"local": f"{DIR}/{name}", "http": f"{HTTP}/{name}", "https": f"{HTTPS}/{name}"}[how]
        more = [] if how == "local" else ["--threads", str(threads), "--ca", CA]
        if what.startswith("cut"):
            a, b = what.split()[1:]
            args = [MP4 if how == "local" else TOOL, "cut", source, "--from", a, "--to", b, "-o", out, *more]
        elif what == "thumbs":
            os.mkdir(out)
            args = ([THUMBS, source] if how == "local" else [TOOL, "thumbs", source, *more]) + ["--count", "8", "-o", out + "/%02d.png"]
        elif what == "probe":
            args = [MP4 if how == "local" else TOOL, "probe", source, "--packets", *more]
        else:
            if how == "local":
                return digest(source)
            args = [TOOL, "get", source, "-o", out, *more]
        r = subprocess.run(args, capture_output=True)
        if what == "probe":
            return hashlib.sha256(r.stdout).hexdigest() + str(r.returncode)
        # A refusal must be a refusal everywhere, with the same words but for the name of the file.
        return digest(out) if r.returncode == 0 else "refused"
    finally:
        shutil.rmtree(d)


jobs = []
for f in sys.argv[9:]:
    for what in ("probe", "cut 1.3 4.9", "cut 0 1000", "thumbs", "get"):
        jobs.append((f, what, "local", 1))
        jobs += [(f, what, how, t) for how in ("http", "https") for t in (1, 2, 4)]
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    results = dict(zip(jobs, pool.map(job, jobs)))
bad, rows = 0, []
for f in sys.argv[9:]:
    for what in ("probe", "cut 1.3 4.9", "cut 0 1000", "thumbs", "get"):
        found = {results[j] for j in jobs if j[0] == f and j[1] == what}
        rows.append({"file": f, "what": what, "same": len(found) == 1, "result": sorted(found)})
        if len(found) != 1:
            bad += 1
            print("DIFFERENT", f, what, {j[2:]: results[j][:12] for j in jobs if j[:2] == (f, what)})
json.dump(rows, open(OUT, "w"), indent=1)
print(f"{len(rows)} jobs with 7 ways each, {bad} different, {sum(r['result'] == ['refused'] for r in rows)} refused by all")
sys.exit(bad > 0)
