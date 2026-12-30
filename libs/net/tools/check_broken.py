"""Runs bbnet against servers that do things wrong (broken_server.py) and says what happens each time.

Usage: check_broken.py BBNET FILE.mp4 CERTS_DIR OUT.json
For each kind: either the right result, compared with that of a good server, or a message and exit status 1. Never a
crash, never longer than the limit of time, never more than 256 MB. The silence that is waited for is set to 2 s.
"""
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

TOOL, FILE, CERTS, OUT = sys.argv[1:5]
PORT, TLS = 9180, 9443
HERE = os.path.dirname(os.path.abspath(__file__))
CA = ["--ca", os.path.join(CERTS, "ca.pem")]
# 5 tries of at most 2 s each with the pauses between them, some for each of several questions.
LIMIT = 45

# name, what should come, address
H = f"http://127.0.0.1:{PORT}"
S = f"https://localhost:{TLS}"
KINDS = [("a good server", "result", H + "/good/f")]
for kind, want in [
        ("silent", "message"), ("closes", "message"), ("drips_head", "message"), ("endless_head", "message"), ("endless_line", "message"),
        ("cut_once", "result"), ("cut_always", "result"), ("cut_same_place", "message"), ("resets", "result"), ("too_short", "message"),
        ("too_long", "result"), ("bad_length", "message"), ("huge_length", "message"), ("two_lengths", "message"), ("length_and_range", "message"),
        ("no_ranges", "result"), ("no_ranges_no_length", "result"), ("no_ranges_large", "message"), ("endless_body", "message"),
        ("wrong_part", "message"), ("larger_part", "message"), ("smaller_part", "either"), ("changes", "message"), ("shrinks", "message"), ("drops_ranges", "message"),
        ("loop", "message"), ("to_file", "message"), ("to_nowhere", "message"), ("to_other_host", "result"), ("slow", "message"), ("stops", "either"),
        ("chunked", "result"), ("chunked_bad", "message"), ("chunked_huge", "message"), ("chunked_cut", "either"), ("busy_twice", "result"), ("busy", "message"),
        ("401", "message"), ("403", "message"), ("404", "message"), ("418", "message"), ("gzip", "message"), ("no_http", "message"), ("folded", "message"), ("nul", "message")]:
    KINDS.append((kind, want, f"{H}/{kind}/f"))
KINDS += [
    ("nobody listens", "message", "http://127.0.0.1:1/good/f"),
    ("no such name", "message", "http://no-such-name.invalid/good/f"),
    ("password in the address", "result", f"http://user:secret@127.0.0.1:{PORT}/needs_login/f?key=hidden"),
    ("password refused", "message", f"http://user:wrongsecret@127.0.0.1:{PORT}/needs_login/f?key=hidden"),
    ("password kept from another server", "result", f"http://user:secret@127.0.0.1:{PORT}/to_other_host/f"),
    ("https", "result", S + "/good/f"),
    ("https to http", "message", S + "/to_http/f"),
    ("https, cut again and again", "result", S + "/cut_always/f"),
    ("https, wrong name", "message", f"https://127.0.0.2:{TLS}/good/f"),
    ("https, TLS is garbage", "message", f"https://localhost:{TLS + 1}/good/f"),
    ("https, TLS never answers", "message", f"https://localhost:{TLS + 2}/good/f"),
    ("https, cut off without an end", "message", f"https://localhost:{TLS + 3}/good/f"),
    ("http spoken on a port with TLS", "message", f"http://localhost:{TLS}/good/f"),
    ("https spoken on a port without", "message", f"https://localhost:{PORT}/good/f"),
    ("https, certificate of a stranger", "message", f"https://localhost:{TLS + 10}/good/f"),
    ("https, certificate has ended", "message", f"https://localhost:{TLS + 20}/good/f"),
]


def one(job):
    name, want, url = job
    out = tempfile.mktemp(suffix=".mp4", dir="/dev/shm")
    args = [TOOL, "cut", url, "--from", "5", "--to", "12", "-o", out, "--wait", "2", *CA]
    start = time.monotonic()
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    killer = __import__("threading").Timer(LIMIT, p.kill)
    killer.start()
    message = p.stderr.read().decode(errors="replace").strip()
    _, status, use = os.wait4(p.pid, 0)
    killer.cancel()
    p.returncode = os.waitstatus_to_exitcode(status)
    seconds = time.monotonic() - start
    digest = hashlib.sha256(open(out, "rb").read()).hexdigest() if os.path.exists(out) else None
    left = [x for x in (out, out + ".part") if os.path.exists(x)]
    for x in left:
        os.remove(x)
    return {"kind": name, "want": want, "exit": p.returncode, "seconds": round(seconds, 2), "mb": round(use.ru_maxrss / 1000), "message": message, "sha": digest,
            "litter": p.returncode != 0 and bool(left)}


def main():
    servers = []
    for i, (cert, extra) in enumerate([("good", 0), ("untrusted", 10), ("expired", 20)]):
        servers.append(subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "broken_server.py"), FILE, str(PORT + extra), str(TLS + extra),
                                         os.path.join(CERTS, cert + ".pem"), os.path.join(CERTS, cert + ".key")], stderr=subprocess.DEVNULL))
    time.sleep(1)
    try:
        good = one(KINDS[0])
        right = good["sha"]
        with concurrent.futures.ThreadPoolExecutor(12) as pool:
            rows = [good] + list(pool.map(one, KINDS[1:]))
    finally:
        for s in servers:
            s.kill()
    bad = 0
    for r in rows:
        got = "result" if r["exit"] == 0 and r["sha"] == right else "message" if r["exit"] == 1 and r["message"] else "FAULT"
        ok = (got == r["want"] or (r["want"] == "either" and got != "FAULT")) and not r["litter"] and r["mb"] <= 256 and "secret" not in r["message"] and "hidden" not in r["message"]
        r["got"], r["ok"] = got, ok
        del r["sha"]
        bad += not ok
        print("ok " if ok else "BAD", f"{r['kind']:36} {got:8} {r['seconds']:6.2f} s {r['mb']:4} MB  {r['message'][:170]}", flush=True)
    json.dump(rows, open(OUT, "w"), indent=1)
    print(f"{len(rows)} kinds, {bad} bad")
    sys.exit(bad > 0)


main()
