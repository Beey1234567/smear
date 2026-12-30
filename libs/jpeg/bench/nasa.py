"""Photographs from NASA's image library (images.nasa.gov) as the archive holds them, by the size that its lists name.
nasa.py OUTDIR LIST.tsv WANT_12MP WANT_1080P       at most 25 files of one camera model, 150 without a name
The library also has pictures that belong to others: look at the embedded copyright and at the credit in the description before using one."""
import concurrent.futures as cf, hashlib, json, struct, sys, threading, time, urllib.parse, urllib.request
sys.path.insert(0, "")
out, listing, want12, want2 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
UA = {"User-Agent": "jpeg-decoder-test/0.1 (python-urllib)"}
lock, count, models, seen = threading.Lock(), {"12": 0, "1080": 0}, {}, set()
want = {"12": want12, "1080": want2}
f = open(listing, "a")
def get(url, n=None):
    h = dict(UA)
    if n: h["Range"] = f"bytes=0-{n-1}"
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40)
    return r.read(n) if n else r.read()
def facts(b):
    if b[:2] != b"\xff\xd8": return None
    i, cam = 2, ""
    while i + 9 < len(b):
        if b[i] != 255: return None
        m, n = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if m == 0xE1 and b[i + 4:i + 10] == b"Exif\0\0" and not cam:
            t = b[i + 10:i + 2 + n]
            e = "<" if t[:2] == b"II" else ">"
            try:
                d = struct.unpack(e + "I", t[4:8])[0]
                for k in range(struct.unpack(e + "H", t[d:d + 2])[0]):
                    tag, kind, c, v = struct.unpack(e + "HHII", t[d + 2 + 12 * k:d + 14 + 12 * k])
                    if tag in (0x10F, 0x110) and kind == 2: cam += t[v:v + c].split(b"\0")[0].decode("latin1").strip() + " "
            except struct.error: pass
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h, cam.strip() or "unknown"
        i += 2 + n
    return None
def full(): return all(count[k] >= want[k] for k in want)
def one(item):
    if full(): return
    try:
        d = item["data"][0]
        c = [l for l in item["links"] if l.get("rel") == "canonical"]
        if not c or not c[0].get("width") or not c[0]["href"].lower().endswith(".jpg"): return
        w, h, size, url = c[0]["width"], c[0]["height"], c[0].get("size") or 0, c[0]["href"].replace("http:", "https:")
        kind = "12" if 10.8e6 <= w * h <= 13.2e6 else "1080" if sorted((w, h)) == [1080, 1920] else None
        if not kind or size > 12e6 or count[kind] >= want[kind]: return
        with lock:
            if url in seen: return
            seen.add(url)
        b = get(urllib.parse.quote(url, safe=":/~%"))
        x = facts(b)
        if not x: return
        cam = x[2]
        with lock:
            if count[kind] >= want[kind] or models.get((kind, cam), 0) >= (150 if cam == "unknown" else 25): return
            models[(kind, cam)] = models.get((kind, cam), 0) + 1; count[kind] += 1
        name = hashlib.sha256(b).hexdigest()[:16]
        open(f"{out}/{name}.jpg", "wb").write(b)
        with lock:
            f.write("\t".join([name, kind, f"{x[0]}x{x[1]}", str(len(b)), cam, "NASA " + d.get("center", ""), url]) + "\n"); f.flush()
            if sum(count.values()) % 25 == 0: print(count, flush=True)
    except Exception as e:
        if getattr(e, "code", 0) == 429: print("429", flush=True); time.sleep(20)
Q = "launch|astronaut|crew|aircraft|engineer|rocket|earth|moon|mars|satellite|landing|portrait|test|laboratory|telescope|expedition|visitors|building|ocean|glacier|galaxy|flight".split("|")
def search(y, q, p):
    try: return json.loads(get("https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": q, "media_type": "image", "year_start": y, "year_end": y, "page_size": 100, "page": p})))["collection"]["items"]
    except Exception as e: return []
with cf.ThreadPoolExecutor(8) as ex, cf.ThreadPoolExecutor(3) as sx:
    jobs = [(y, q, p) for p in (1, 2, 3) for q in Q for y in range(2003, 2026)]
    for at in range(0, len(jobs), 12):
        if full(): break
        for items in sx.map(lambda j: search(*j), jobs[at:at + 12]): list(ex.map(one, items))
print("DONE", count, flush=True)
