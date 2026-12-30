"""Full-size JPEG pictures that cameras put into their raw files, from raw.pixls.us (CC0 1.0): one raw file of each camera
model, at most 28 MB; the largest embedded JPEG is kept, the raw file is not. pixls.py OUTDIR LIST.tsv WANT"""
import concurrent.futures as cf, hashlib, html, os, re, subprocess, sys, tempfile, threading, time, urllib.parse, urllib.request
out, listing, want = sys.argv[1], sys.argv[2], int(sys.argv[3])
UA = {"User-Agent": "jpeg-decoder-test/0.1 (python-urllib)"}
ROOT = "https://raw.pixls.us/data/"
f, lock, n = open(listing, "a"), threading.Lock(), 0
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
def rows(u): return re.findall(r'<a href="([^"?/][^"]*)">.*?align="right">[^<]*</td><td align="right">\s*([\d.]+[KMG]?|-)', get(u).decode("utf8", "replace"))
def one(job):
    global n
    maker, model = job
    if n >= want: return
    try:
        for name, size in rows(ROOT + maker + model):
            if name.endswith("/") or not size.endswith("M") or not 3 < float(size[:-1]) < 28: continue
            url = ROOT + maker + model + name
            raw = get(url)
            best = b""
            with tempfile.NamedTemporaryFile(suffix=os.path.splitext(name)[1]) as t:
                t.write(raw); t.flush()
                for tag in ("-JpgFromRaw", "-PreviewImage", "-OtherImage"):
                    b = subprocess.run(["exiftool", "-b", tag, t.name], capture_output=True).stdout
                    if b[:2] == b"\xff\xd8" and len(b) > len(best): best = b
            if len(best) < 100000: return
            h = hashlib.sha256(best).hexdigest()[:16]
            open(f"{out}/{h}.jpg", "wb").write(best)
            with lock:
                n += 1
                f.write("\t".join([h, "raw", "", str(len(best)), urllib.parse.unquote(maker + model), "raw.pixls.us CC0", url]) + "\n"); f.flush()
                if n % 20 == 0: print(n, flush=True)
            return
    except Exception as e: print(job, e, flush=True); time.sleep(2)
jobs = []
for maker, _ in rows(ROOT):
    if maker.endswith("/"):
        try: jobs += [(maker, m) for m, _ in rows(ROOT + maker) if m.endswith("/")]
        except Exception as e: print(maker, e, flush=True)
by = {}
for j in jobs: by.setdefault(j[0], []).append(j)
order = [v[k] for k in range(max(map(len, by.values()))) for v in by.values() if k < len(v)]
print(len(order), "models", len(by), "makers", flush=True)
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(one, order))
print("DONE", n, flush=True)
