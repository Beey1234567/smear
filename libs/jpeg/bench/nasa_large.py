"""Photographs 1920 pixels wide from NASA's image library (its "large" renditions). nasa_large.py OUTDIR LIST.tsv WANT"""
import concurrent.futures as cf, hashlib, json, sys, urllib.parse, urllib.request
out, listing, want = sys.argv[1], sys.argv[2], int(sys.argv[3])
UA = {"User-Agent": "jpeg-decoder-test/0.1 (python-urllib)"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
Q = "launch|astronaut|crew|aircraft|engineer|earth|moon|satellite|portrait|laboratory|telescope|visitors|building|ocean|glacier|galaxy".split("|")
picked = {}
def search(j):
    y, q = j
    try: items = json.loads(get("https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": q, "media_type": "image", "year_start": y, "year_end": y, "page_size": 30, "page": 4})))["collection"]["items"]
    except Exception: return
    n = 0
    for it in items:
        for l in it["links"]:
            if l["href"].endswith("~large.jpg") and l.get("width") == 1920 and (l.get("height") or 0) >= 1080 and n < 3:
                picked.setdefault(l["href"], it["data"][0].get("center", "")); n += 1
with cf.ThreadPoolExecutor(6) as ex:
    list(ex.map(search, [(y, q) for q in Q for y in range(2005, 2025, 3)]))
    def one(u):
        try: b = get(urllib.parse.quote(u.replace("http:", "https:"), safe=":/~%"))
        except Exception: return None
        name = hashlib.sha256(b).hexdigest()[:16]
        open(f"{out}/{name}.jpg", "wb").write(b)
        return f"{name}\tlarge\t\t{len(b)}\t\tNASA {picked[u]}\t{u}\n"
    urls = sorted(picked, key=lambda u: hashlib.md5(u.encode()).digest())[:want]
    open(listing, "w").writelines(sorted(filter(None, ex.map(one, urls))))
print("DONE", len(picked), flush=True)
