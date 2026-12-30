"""Starts the real bbnet against servers and senders that damage what they say, for a given time, and measures it.

Usage: hostile_processes.py BBNET SEEDS_DIR FIRST SECONDS OUT.json
SEEDS_DIR is the one of make_seeds.py. Every case depends on its number. Exit status 0 and 1 are fine; anything else is a
crash. Limits: 5 s of processor time, 256 MB of memory, and 25 s in all, since with --wait 1 the program gives up a
silent server after five tries of a second for each question.
"""
import concurrent.futures
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

TOOL, SEEDS, FIRST, SECONDS, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
FILES = {n: open(os.path.join(SEEDS, n), "rb").read() for n in os.listdir(SEEDS)}
KINDS = ["cut", "probe", "thumbs", "get", "follow", "receive", "send"]
STATE = {}


def damage(r, d):
    d = bytearray(d)
    for _ in range(r.randrange(1, 6)):
        if not d:
            break
        i = r.randrange(min(len(d), 400)) if r.random() < 0.3 else r.randrange(len(d))
        what = r.randrange(6)
        if what < 2:
            d[i] ^= 1 << r.randrange(8)
        elif what == 2:
            x = r.choice([0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF]).to_bytes(8, "big")
            d[i:i + 4] = x[-4:]
        elif what == 3:
            del d[i:]
        elif what == 4:
            del d[i:i + r.randrange(400)]
        else:
            d[i:i] = r.randbytes(r.randrange(200))
    return bytes(d)


def web(c):
    """One connection. The path is /CASE/NAME."""
    try:
        c.settimeout(5)
        buf = b""
        while True:
            while b"\r\n\r\n" not in buf:
                x = c.recv(65536)
                if not x:
                    return
                buf += x
            q, buf = buf.split(b"\r\n\r\n", 1)
            _, case, name = q.split(b" ")[1].decode().split("/", 2)
            r, start = STATE[int(case)]
            if name == "live.m3u8":
                n = min(3 + int((time.monotonic() - start) * 4), 6)
                body = "#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXT-X-MEDIA-SEQUENCE:0\n" + "".join(f"#EXTINF:1,\na{i}.ts\n" for i in range(n)) + ("#EXT-X-ENDLIST\n" if n == 6 else "")
                body = body.encode()
            else:
                body = FILES.get(name, b"")
            first, last, ranged = 0, len(body) - 1, b"Range: bytes=" in q
            if ranged:
                a, b = q.split(b"Range: bytes=")[1].split(b"\r\n")[0].split(b"-")
                first, last = int(a), min(int(b), len(body) - 1)
            data = body[first:last + 1]
            if r.random() < 0.3:
                data = damage(r, data)
            head = f"HTTP/1.1 {'206 P' if ranged else '200 OK'}\r\nContent-Length: {len(data) if r.random() < 0.95 else r.randrange(10 ** r.randrange(1, 19))}\r\n"
            if ranged:
                head += f"Content-Range: bytes {first}-{last}/{len(body)}\r\n"
            head = (head + "\r\n").encode()
            if r.random() < 0.1:
                head = damage(r, head)
            c.sendall(head + data)
            if r.random() < 0.1:
                return
    except (OSError, ValueError, KeyError, IndexError):
        pass
    finally:
        c.close()


def serve(s, act):
    while True:
        try:
            c, _ = s.accept()
        except OSError:
            return
        threading.Thread(target=act, args=(c,), daemon=True).start()


def talk(c, d, stays=False):
    try:
        c.settimeout(5)
        c.sendall(d)
        if not stays:
            c.shutdown(socket.SHUT_WR)
        while c.recv(65536):
            pass
    except OSError:
        pass
    finally:
        c.close()


def call(port, d):
    for _ in range(100):
        try:
            return talk(socket.create_connection(("127.0.0.1", port), 5), d)
        except OSError:
            time.sleep(0.02)


def one(n):
    r = random.Random(n)
    kind = KINDS[r.randrange(len(KINDS))]
    d = tempfile.mkdtemp(dir="/dev/shm")
    url = f"http://127.0.0.1:{WEB}/{n}"
    STATE[n] = (random.Random(n + 1), time.monotonic())
    s = None
    if kind == "cut":
        args = ["cut", url + "/film.mp4", "--from", "1", "--to", "4", "-o", d + "/o.mp4"]
    elif kind == "probe":
        args = ["probe", url + "/film.mp4", "--packets"]
    elif kind == "thumbs":
        args = ["thumbs", url + "/film.mp4", "--count", "3", "-o", d + "/%d.png"]
    elif kind == "get":
        args = ["get", url + "/film.mp4", "-o", d + "/o"]
    elif kind == "follow":
        args = ["follow", url + "/live.m3u8", "--all", "-o", d + r.choice(["/o.ts", "/o.mp4"])]
    elif kind == "receive":
        port = 20000 + n % 20000
        args = ["receive", f"rtmp://127.0.0.1:{port}/in/k", "-o", d + r.choice(["/o.ts", "/o.mp4", "/o.m3u8"]), "--first", "3"]
        threading.Thread(target=call, args=(port, damage(r, FILES["caller.bin"])), daemon=True).start()
    else:
        s = socket.create_server(("127.0.0.1", 0))
        x = damage(r, FILES["server.bin"])
        threading.Thread(target=serve, args=(s, lambda c, stays=r.random() < 0.7: talk(c, x, stays)), daemon=True).start()
        args = ["send", SEEDS + "/film.mp4", f"rtmp://127.0.0.1:{s.getsockname()[1]}/in/k"]
    start = time.monotonic()
    p = subprocess.Popen([TOOL, *args, "--wait", "1"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    timer = threading.Timer(40, p.kill)
    timer.start()
    text = p.stderr.read().decode(errors="replace").strip()
    _, status, use = os.wait4(p.pid, 0)
    timer.cancel()
    p.returncode = os.waitstatus_to_exitcode(status)
    if s:
        s.close()
    del STATE[n]
    shutil.rmtree(d, ignore_errors=True)
    return {"case": n, "kind": kind, "exit": p.returncode, "wall": round(time.monotonic() - start, 2), "cpu": round(use.ru_utime + use.ru_stime, 3), "mb": round(use.ru_maxrss / 1000), "message": text[-200:]}


main_socket = socket.create_server(("127.0.0.1", 0), backlog=256)
WEB = main_socket.getsockname()[1]
threading.Thread(target=serve, args=(main_socket, web), daemon=True).start()
end, n, done, good, worst, bad = time.monotonic() + SECONDS, FIRST, 0, {}, {"wall": 0, "cpu": 0, "mb": 0}, []
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    waiting = set()
    while time.monotonic() < end or waiting:
        while len(waiting) < 16 and time.monotonic() < end:
            waiting.add(pool.submit(one, n))
            n += 1
        ready, waiting = concurrent.futures.wait(waiting, return_when=concurrent.futures.FIRST_COMPLETED)
        for f in ready:
            x = f.result()
            done += 1
            good[x["kind"]] = good.get(x["kind"], 0) + (x["exit"] == 0)
            for k in worst:
                worst[k] = max(worst[k], x[k])
            if x["exit"] not in (0, 1) or x["cpu"] > 5 or x["wall"] > 25 or x["mb"] > 256 or (x["exit"] == 1 and not x["message"]):
                bad.append(x)
                print("BAD", x, flush=True)
json.dump({"cases": done, "worst": worst, "well": good, "bad": bad}, open(OUT, "w"), indent=1)
print(f"{done} processes, worst {worst}, ended well {good}, {len(bad)} bad")
