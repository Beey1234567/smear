"""Live streams that go wrong: HLS playlists, RTMP senders and servers, UDP. Says what bbnet does each time.

Usage: check_broken_live.py BBNET FILE.mp4 OUT.json
FILE has H.264 and AAC and a key frame every 2 s. The same limits as in check_broken.py: the right result or a message,
no crash, no hang, at most 256 MB. The server gives out playlists that grow by one part every 0.5 s.

Every case with a playlist runs three times: transport streams into .ts and into .mp4, and MP4 parts into .mp4. Of each
recording every picture is decoded and every sound frame taken out. They must be exactly those of the parts that should be
there, in order, and the time of each must be that of the source plus one number, for picture and sound alike and also
behind a lost part. Only where a playlist breaks, or the sender starts anew, may this number change.
"""
import concurrent.futures
import http.server
import json
import os
import random
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

TOOL, FILE, OUT = sys.argv[1:4]
DIR = tempfile.mkdtemp(dir="/dev/shm")
FF = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-y"]
subprocess.run(FF + ["-i", FILE, "-c", "copy", "-f", "hls", "-hls_time", "2", "-hls_list_size", "0", DIR + "/p.m3u8"], check=True)
subprocess.run(FF + ["-i", FILE, "-c", "copy", DIR + "/all.ts"], check=True)
subprocess.run(FF + ["-i", FILE, "-c", "copy", "-f", "hls", "-hls_time", "2", "-hls_list_size", "0", "-hls_segment_type", "fmp4", "-hls_fmp4_init_filename", "init.mp4",
                     "-hls_segment_filename", DIR + "/p%d.m4s", DIR + "/m.m3u8"], check=True)
INIT = open(DIR + "/init.mp4", "rb").read()
N = len([x for x in os.listdir(DIR) if x.startswith("p") and x.endswith(".ts")])
BOXED = [open(f"{DIR}/p{i}.m4s", "rb").read() for i in range(N)]
PARTS = [open(f"{DIR}/p{i}.ts", "rb").read() for i in range(N)]
STREAM = open(DIR + "/all.ts", "rb").read()
START, HITS, LOCK = {}, {}, threading.Lock()


def lines(first, count, names=lambda i: f"p{i}.ts", ended=False, more=lambda i: ""):
    s = f"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:1\n#EXT-X-MEDIA-SEQUENCE:{first}\n"
    for i in range(first, first + count):
        s += more(i) + f"#EXTINF:2.0,\n{names(i)}\n"
    return s + ("#EXT-X-ENDLIST\n" if ended else "")


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def say(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        _, run_name, name = self.path.split("?")[0].split("/", 2)
        kind, boxed = run_name.split("-")[0], run_name.endswith("-fmp4")
        with LOCK:
            t = time.monotonic() - START.setdefault(run_name, time.monotonic())
            HITS[self.path] = n = HITS.get(self.path, 0) + 1
        now = min(3 + int(t / 0.5), N)  # so many parts exist
        ended = now == N and t > (N - 3) * 0.5 + 0.5
        if name.endswith(".m3u8"):
            first = max(now - 5, 0)
            text = lines(first, now - first, ended=ended)
            if kind == "window_too_fast":
                now = min(3 + int(t / 0.5) * 3, N)
                first = now - 1
                text = lines(first, 1, ended=now == N)
            elif kind == "sender_stops":
                text = lines(0, 3)
            elif kind == "sender_restarts":
                if now >= 7:
                    text = lines(0, min(now - 6, 3), names=lambda i: f"p{i + 7}.ts", ended=ended)
            elif kind == "old_copies":
                # A cache that sometimes gives out the list as it was.
                if n % 3 == 2:
                    text = lines(max(now - 7, 0), max(min(5, now - 2), 1))
            elif kind == "list_fails":
                if n in (2, 3, 4):
                    return self.say(500, b"no")
            elif kind == "list_garbage_between":
                if n in (2, 4):
                    return self.say(200, b"<html>busy</html>")
            elif kind == "list_gone":
                if n > 2:
                    return self.say(404, b"no")
            elif kind == "file_address":
                text = lines(0, 12, names=lambda i: "file:///etc/passwd", ended=True)
            elif kind == "file_address_once":
                text = lines(first, now - first, names=lambda i: "file:///etc/passwd" if i == 4 else f"p{i}.ts", ended=ended)
            elif kind == "all_missing":
                text = lines(0, 30, names=lambda i: "none.ts")
            elif kind == "missing_from_4":
                text = lines(0, 30, names=lambda i: f"p{i}.ts" if i < 4 else "none.ts")
            elif kind in LOSSES:
                text = lines(first, now - first, names=lambda i: "none.ts" if i in LOSSES[kind] else f"p{i}.ts", ended=ended)
            elif kind == "part_missing":
                text = lines(first, now - first, names=lambda i: "none.ts" if i == 4 else f"p{i}.ts", ended=ended)
            elif kind == "part_is_text":
                text = lines(first, now - first, names=lambda i: "text.ts" if i == 4 else f"p{i}.ts", ended=ended)
            elif kind == "part_endless":
                text = lines(first, now - first, names=lambda i: "endless.ts" if i == 4 else f"p{i}.ts", ended=ended)
            elif kind == "part_cut_once":
                pass
            elif kind == "gap":
                text = lines(first, now - first, ended=ended, more=lambda i: "#EXT-X-GAP\n" if i == 4 else "")
            elif kind == "encrypted":
                text = lines(0, 3, more=lambda i: '#EXT-X-KEY:METHOD=AES-128,URI="k"\n')
            elif kind == "huge_list":
                text = lines(0, 400_000)
            elif kind == "many_parts":
                text = lines(0, 25_000)
            elif kind == "no_target":
                text = text.replace("#EXT-X-TARGETDURATION:1\n", "")
            elif kind == "huge_number":
                text = text.replace("SEQUENCE:0", "SEQUENCE:18446744073709551615")
            elif kind == "bad_length":
                text = text.replace("#EXTINF:2.0", "#EXTINF:nan")
            elif kind == "master_loop":
                text = "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nlive.m3u8\n"
            elif kind == "empty_list":
                text = "#EXTM3U\n#EXT-X-TARGETDURATION:1\n"
            elif kind == "endless_list":
                self.send_response(200)
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(b"#EXTM3U\n" * 8192)
                except OSError:
                    return
            if boxed:
                text = text.replace(".ts\n", ".m4s\n").replace("#EXTINF", '#EXT-X-MAP:URI="init.mp4"\n#EXTINF', 1)
            return self.say(200, text.encode())
        if name == "init.mp4":
            return self.say(200, INIT)
        name = name.replace(".m4s", ".ts")
        parts = BOXED if boxed else PARTS
        if name == "endless.ts":
            self.send_response(200)
            self.end_headers()
            try:
                while True:
                    self.wfile.write(parts[0])
            except OSError:
                return
        if name == "text.ts":
            return self.say(200, b"this is no part")
        if name == "none.ts" or not name.startswith("p"):
            return self.say(404, b"no")
        body = parts[int(name[1:-3])]
        if kind == "part_cut_once" and n == 1:
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body[:len(body) // 2])
            self.close_connection = True
            return
        self.say(200, body)


# Parts that the server does not have.
LOSSES = {"two_missing": {3, 6}, "first_missing": {0}, "last_missing": {N - 1}, "every_other_missing": {1, 3, 5, 7}, "six_missing": {2, 3, 4, 5, 6, 7}}


def joined(numbers):
    return b"".join(PARTS[i] for i in numbers)


def but(*lost):
    return [i for i in range(N) if i not in lost]


ALL = but()
# Which parts must be there: a list, several lists of which one must fit, or nothing for a refusal.
HLS = [("good_list", ALL), ("window_too_fast", "some"), ("sender_stops", [0, 1, 2]), ("sender_restarts", "restart"),
       ("old_copies", ALL), ("list_fails", ALL), ("list_garbage_between", ALL), ("list_gone", "some"), ("file_address", None), ("file_address_once", but(4)),
       ("all_missing", None), ("missing_from_4", [0, 1, 2, 3]), ("part_missing", but(4)), ("part_is_text", but(4)), ("part_endless", but(4)), ("part_cut_once", ALL), ("gap", but(4)), ("encrypted", None),
       ("huge_list", None), ("many_parts", None), ("no_target", None), ("huge_number", None), ("bad_length", None), ("master_loop", None), ("empty_list", None),
       ("endless_list", None)] + [(k, but(*v)) for k, v in LOSSES.items()]


def frames(path, kind):
    """(time in ms, hash) of every picture, decoded, or of every raw sound frame."""
    args = ["ffprobe", "-v", "error", "-select_streams", kind + ":0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", path]
    times = [float(x.strip(",")) * 1000 for x in subprocess.run(args, capture_output=True, text=True).stdout.split()]
    more = ["-map", "0:v:0", "-fps_mode", "passthrough"] if kind == "v" else ["-map", "0:a:0", "-c", "copy"] + ([] if path.endswith((".mp4", ".m4s")) else ["-bsf:a", "aac_adtstoasc"])
    text = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, *more, "-f", "framemd5", "-"], capture_output=True, text=True).stdout
    hashes = [x.split(",")[5].strip() for x in text.splitlines() if x and x[0] != "#"]
    return times, hashes


# Where each frame of the source is: part, number in all, time. From the transport stream that all parts were made of.
SOURCE = {}
for _k in "va":
    _t, _h = frames(DIR + "/all.ts", _k)
    SOURCE[_k] = {h: (i, t) for i, (t, h) in enumerate(zip(_t, _h))}
    assert len(_t) == len(_h) == len(SOURCE[_k]), "the source must have no two equal pictures or sound frames"
    _n = 0
    for _i in range(N):
        for h in frames(f"{DIR}/p{_i}.ts", _k)[1]:
            SOURCE[_k][h] = (*SOURCE[_k][h][:2], _i)
            _n += 1
    assert _n == len(_t)


def timeline(path, want):
    """What is wrong with the frames and times of a recording, or an empty text."""
    shifts, seen = {}, {}
    for kind, name in (("v", "pictures"), ("a", "sound frames")):
        times, hashes = frames(path, kind)
        if len(times) != len(hashes):
            return f"{len(times)} {name}, {len(hashes)} can be decoded"
        try:
            found = [SOURCE[kind][h] for h in hashes]
        except KeyError:
            return f"{name} that are not in the source"
        numbers = [x[0] for x in found]
        if numbers != sorted(set(numbers)):
            return f"{name} twice or out of order"
        seen[kind] = sorted({x[2] for x in found})
        complete = [x[0] for x in SOURCE[kind].values() if x[2] in seen[kind]]
        if len(numbers) != len(complete):
            return f"{len(numbers)} {name} instead of {len(complete)}"
        for t, x in zip(times, found):
            shifts.setdefault("before" if want != "restart" or x[2] < 7 else "after", []).append(t - x[1])
    if seen["v"] != seen["a"]:
        return f"pictures of the parts {seen['v']}, sound of {seen['a']}"
    allowed = {"some": bool(seen["v"]), "restart": seen["v"] in [list(range(k)) + [7, 8, 9] for k in (5, 6, 7)]}
    if not (allowed[want] if isinstance(want, str) else seen["v"] == want):
        return f"the parts {seen['v']} instead of {want}"
    spread = max(max(x) - min(x) for x in shifts.values())
    # Sound in MP4 follows the count of its samples, up to 2 ms from the clock.
    return f"times are off by up to {spread:.1f} ms" if spread > 2.5 else ""


def run(args, limit=60):
    start = time.monotonic()
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    killer = threading.Timer(limit, p.kill)
    killer.start()
    text = p.stderr.read().decode(errors="replace").strip()
    _, status, use = os.wait4(p.pid, 0)
    killer.cancel()
    p.returncode = os.waitstatus_to_exitcode(status)
    return p.returncode, time.monotonic() - start, use.ru_maxrss / 1000, text


def verdict(kind, want, r, out, compare=None):
    code, seconds, mb, text = r
    got = open(out, "rb").read() if os.path.exists(out) else None
    if want is None:
        ok = code == 1 and bool(text) and got is None
    elif want == "either":
        # Flipped bits can make a stream look encrypted; then the bytes as they came must still be there.
        ok = code == 0 and bool(got) or code == 1 and "the stream as it came is in" in text and os.path.exists(out + ".live")
    elif callable(want):
        ok = code == 0 and want(out, text)
    else:
        ok = code == 0 and got == want
    ok = ok and mb <= 256 and "secret" not in text
    return {"kind": kind, "ok": ok, "exit": code, "seconds": round(seconds, 2), "mb": round(mb), "bytes": len(got) if got else 0, "message": text}


def follow(job):
    (kind, want), form = job
    boxed, ending = form == "MP4 parts to .mp4", ".ts" if form == "TS to .ts" else ".mp4"
    name = f"{kind}-{ending[1:]}-{'fmp4' if boxed else 'ts'}"
    out = f"{DIR}/{name}{ending}"
    r = run([TOOL, "follow", f"http://127.0.0.1:9280/{name}/live.m3u8", "--all", "-o", out, "--wait", "1"])
    row = verdict(f"hls {kind}, {form}", want and (lambda o, t: True), r, out)
    if want and row["ok"]:
        # The old playlist's last parts can be gone before anybody sees them when a sender starts anew.
        row["fault"] = timeline(out, want)
        if want == "restart" and "started anew" not in r[3]:
            row["fault"] = "the new start is not told"
        if ending == ".ts" and isinstance(want, list) and open(out, "rb").read() != joined(want):
            row["fault"] = "the bytes are not those of the parts"
        row["ok"] = not row["fault"]
    return row


def count(path, kind):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True)
    return int(r.stdout.strip().split("\n")[0].strip(",") or 0)


# --- RTMP: a caller that does something wrong in front of "bbnet receive"
def amf(*values):
    out = b""
    for v in values:
        if v is None:
            out += b"\5"
        elif isinstance(v, dict):
            out += b"\3" + b"".join(struct.pack(">H", len(k)) + k.encode() + amf(x) for k, x in v.items()) + b"\0\0\t"
        elif isinstance(v, str):
            out += b"\2" + struct.pack(">H", len(v)) + v.encode()
        else:
            out += b"\0" + struct.pack(">d", v)
    return out


def message(kind, body, stream=0, t=0, lane=3, size=128):
    head = bytes([lane]) + struct.pack(">I", t)[1:] + struct.pack(">I", len(body))[1:] + bytes([kind]) + struct.pack("<I", stream)
    out = head
    for i in range(0, max(len(body), 1), size):
        out += (bytes([0xC0 | lane]) if i else b"") + body[i:i + size]
    return out


def flv_messages():
    """The sound and picture messages that ffmpeg makes of the file."""
    d = subprocess.run(FF + ["-i", FILE, "-c", "copy", "-f", "flv", "-flvflags", "no_duration_filesize", "-"], capture_output=True).stdout
    at, out = 13, []
    while at + 11 <= len(d):
        kind, size = d[at], int.from_bytes(d[at + 1:at + 4], "big")
        t = int.from_bytes(d[at + 4:at + 7], "big") | d[at + 7] << 24
        out.append((kind, t, d[at + 11:at + 11 + size]))
        at += 15 + size
    return out


FLV = flv_messages()
KEY = "secret-key"


def caller(port, kind):
    deadline = time.monotonic() + 5
    while True:
        try:
            c = socket.create_connection(("127.0.0.1", port), 5)
            break
        except OSError:
            if time.monotonic() > deadline:
                return
            time.sleep(0.05)
    rng = random.Random(4)
    try:
        c.settimeout(20)
        if kind == "says_nothing":
            return time.sleep(8)
        if kind == "garbage":
            return c.sendall(rng.randbytes(20_000))
        if kind == "http":
            return c.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n" + b" " * 4000)
        c.sendall(b"\3" + bytes(1536))
        if kind == "half_opening":
            return time.sleep(8)
        n = 0
        while n < 3073:
            n += len(c.recv(65536))
        c.sendall(bytes(1536))
        if kind != "resets":
            threading.Thread(target=lambda: drain(c), daemon=True).start()
        if kind == "random_pieces":
            return c.sendall(rng.randbytes(200_000))
        if kind == "zero_piece_size":
            return c.sendall(message(1, struct.pack(">I", 0), lane=2))
        if kind == "endless_messages":
            for lane in range(3, 60):
                c.sendall(bytes([lane]) + b"\0\0\0\xff\xff\xff\x09\0\0\0\0" + bytes(128))
            for _ in range(400_000):
                c.sendall(b"".join(bytes([0xC0 | lane]) + bytes(128) for lane in range(3, 60)))
            return
        if kind == "many_lanes":
            return c.sendall(b"".join(b"\0" + bytes([i]) + b"\0\0\0\0\0\xff\x09\0\0\0\0" + bytes(128) for i in range(200)))
        if kind == "deep_values":
            return c.sendall(message(20, amf("connect", 1) + b"\3\0\1a" * 30_000))
        c.sendall(message(20, amf("connect", 1, {"app": "wrong" if kind == "wrong_app" else "in", "tcUrl": "x"})))
        c.sendall(message(20, amf("createStream", 2, None)))
        c.sendall(message(20, amf("publish", 3, None, "wrong" if kind == "wrong_key" else KEY, "live"), 1))
        time.sleep(0.3)
        for i, (k, t, body) in enumerate(FLV):
            if kind == "breaks_off" and i == 700:
                return
            if kind == "resets" and i == 700:
                time.sleep(0.2)
                c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                return
            if kind == "goes_silent" and i == 700:
                return time.sleep(8)
            if kind == "cut_in_message" and i == 700:
                return c.sendall(message(k, body, 1, t, 4)[:60])
            if kind == "clock_jumps" and i >= 700:
                t += 3_600_000
            if kind == "clock_goes_back" and i >= 700:
                t = max(t - 5000, 0)
            if kind == "clock_wraps":
                t = (t + 0xFFFF_FFFF - 5000) & 0xFFFF_FFFF
            if kind == "damaged_frames" and k == 9 and i % 50 == 17:
                body = body[:5] + rng.randbytes(len(body) - 5)
            if kind == "hevc" and k == 9:
                body = bytes([0x90]) + b"hvc1" + body[5:]
            if t >= 0xFFFFFF:
                b = message(k, body, 1, 0, 4)
                b = bytes([4]) + b"\xff\xff\xff" + b[4:12] + struct.pack(">I", t)
                for j in range(0, len(body), 128):
                    b += (bytes([0xC4]) + struct.pack(">I", t) if j else b"") + body[j:j + 128]
                c.sendall(b)
            else:
                c.sendall(message(k, body, 1, t, 4))
        c.sendall(message(20, amf("deleteStream", 5, None, 1)))
        time.sleep(1)
    except OSError:
        pass
    finally:
        try:
            if kind != "resets":
                c.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        c.close()


def drain(c):
    try:
        while c.recv(65536):
            pass
    except OSError:
        pass


PICTURES = sum(1 for k, _, b in FLV if k == 9 and b[1] == 1 and len(b) > 5)
SOUNDS = sum(1 for k, _, b in FLV if k == 8 and b[1] == 1)


def full(out, _):
    return count(out, "v:0") == PICTURES and count(out, "a:0") == SOUNDS


def some(out, text):
    return 100 < count(out, "v:0") < PICTURES and "broke off" in text


def most(out, _):
    return count(out, "v:0") > PICTURES * 0.8


RECEIVE = [("good", full), ("says_nothing", None), ("garbage", None), ("http", None), ("half_opening", None), ("random_pieces", None), ("zero_piece_size", None),
           ("endless_messages", None), ("many_lanes", None), ("deep_values", None), ("wrong_app", None), ("wrong_key", None), ("breaks_off", lambda o, t: 100 < count(o, "v:0") < PICTURES),
           ("resets", some), ("goes_silent", some), ("cut_in_message", some), ("clock_jumps", full), ("clock_goes_back", full), ("clock_wraps", full), ("damaged_frames", most), ("hevc", None)]


def receive(job):
    i, (kind, want) = job
    out, port = f"{DIR}/r_{kind}.mp4", 9300 + i
    threading.Thread(target=caller, args=(port, kind), daemon=True).start()
    return verdict("rtmp caller " + kind, want, run([TOOL, "receive", f"rtmp://127.0.0.1:{port}/in/{KEY}", "-o", out, "--wait", "2", "--first", "9"]), out)


# --- RTMP: a server that does something wrong behind "bbnet send"
def server(port, kind):
    s = socket.create_server(("127.0.0.1", port))
    s.settimeout(10)
    try:
        c, _ = s.accept()
        c.settimeout(20)
        if kind == "closes":
            return c.close()
        if kind == "silent":
            return time.sleep(8)
        if kind == "garbage":
            c.sendall(random.Random(1).randbytes(10_000))
            return time.sleep(1)
        n = 0
        while n < 1537:
            n += len(c.recv(65536))
        c.sendall(b"\3" + bytes(3072))
        if kind == "answers_nothing":
            return time.sleep(8)
        if kind == "refuses":
            time.sleep(0.2)
            c.sendall(message(20, amf("_error", 1, None, {"level": "error", "code": "x"})))
            return time.sleep(1)
        time.sleep(0.2)
        c.sendall(message(20, amf("_result", 1, None, None)) + message(20, amf("_result", 4, None, 1)))
        if kind == "refuses_key":
            c.sendall(message(20, amf("onStatus", 0, None, {"level": "error", "code": "NetStream.Publish.BadName"})))
            return time.sleep(1)
        c.sendall(message(20, amf("onStatus", 0, None, {"level": "status", "code": "NetStream.Publish.Start"})))
        if kind == "closes_later":
            time.sleep(1)
            return c.close()
        if kind == "takes_nothing":
            return time.sleep(12)
        if kind == "talks_garbage":
            time.sleep(1)
            c.sendall(random.Random(2).randbytes(50_000))
            return time.sleep(2)
    except OSError:
        pass
    finally:
        s.close()


SEND = ["closes", "silent", "garbage", "answers_nothing", "refuses", "refuses_key", "closes_later", "takes_nothing", "talks_garbage"]


def send(job):
    i, kind = job
    port = 9400 + i
    threading.Thread(target=server, args=(port, kind), daemon=True).start()
    time.sleep(0.2)
    source = BIG if kind == "takes_nothing" else FILE
    return verdict("rtmp server " + kind, None, run([TOOL, "send", source, f"rtmp://127.0.0.1:{port}/in/{KEY}", "--wait", "2"]), "/nonexistent")


# --- UDP
def datagrams(port, kind):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    other = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rng = random.Random(3)
    time.sleep(0.5)
    groups = [STREAM[i:i + 1316] for i in range(0, len(STREAM), 1316)]
    if kind == "nothing":
        return
    if kind == "garbage":
        for _ in range(300):
            s.sendto(rng.randbytes(rng.randrange(1400)), ("127.0.0.1", port))
        return
    if kind == "out_of_order":
        groups[100], groups[101] = groups[101], groups[100]
    for i, g in enumerate(groups):
        if kind == "loses" and i % 100 == 50:
            continue
        if kind == "rtp" or kind == "rtp_loses":
            if kind == "rtp_loses" and i % 100 == 50:
                continue
            g = struct.pack(">BBHII", 0x80, 33, (i + 65_000) & 0xFFFF, i, 7) + g
        if kind == "damaged" and i % 60 == 7:
            g = bytearray(g)
            for _ in range(20):
                g[rng.randrange(len(g))] ^= 1 << rng.randrange(8)
        if kind == "second_sender" and i % 5 == 0 and i:
            other.sendto(PARTS[0][:1316], ("127.0.0.1", port))
        if kind == "empty_between":
            s.sendto(b"", ("127.0.0.1", port))
        s.sendto(g, ("127.0.0.1", port))
        time.sleep(0.0006)


def lossy(out, text):
    return "missing" in text and count(out, "v:0") > PICTURES * 0.7


UDP = [("good", full), ("nothing", None), ("garbage", None), ("loses", lossy), ("out_of_order", most), ("rtp", full), ("rtp_loses", lossy), ("damaged", "either"),
       ("second_sender", full), ("empty_between", full)]


def udp(job):
    i, (kind, want) = job
    out, port = f"{DIR}/u_{kind}.mp4", 9500 + i
    threading.Thread(target=datagrams, args=(port, kind), daemon=True).start()
    return verdict("udp " + kind, want, run([TOOL, "receive", f"udp://127.0.0.1:{port}", "-o", out, "--wait", "2", "--first", "3"]), out)


BIG = DIR + "/big.mp4"
subprocess.run(FF + ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=25,noise=alls=60:allf=t", "-t", "3", "-c:v", "libx264", "-preset", "ultrafast", "-qp", "10", "-pix_fmt", "yuv420p", BIG], check=True)
class Web(http.server.ThreadingHTTPServer):
    def handle_error(self, *a):
        pass


web = Web(("127.0.0.1", 9280), Handler)
threading.Thread(target=web.serve_forever, daemon=True).start()
rows = []
with concurrent.futures.ThreadPoolExecutor(10) as pool:
    forms = [(x, f) for x in HLS for f in ("TS to .ts", "TS to .mp4", "MP4 parts to .mp4")]
    for r in list(pool.map(follow, forms)) + list(pool.map(receive, enumerate(RECEIVE))) + list(pool.map(send, enumerate(SEND))) + list(pool.map(udp, enumerate(UDP))):
        rows.append(r)
        print("ok " if r["ok"] else "BAD", f"{r['kind']:46} exit {r['exit']} {r['seconds']:6.2f} s {r['mb']:4} MB {r['bytes']:9}  {r.get('fault', '')} {r['message'][:230]!r}", flush=True)
json.dump(rows, open(OUT, "w"), indent=1)
bad = sum(not r["ok"] for r in rows)
print(f"{len(rows)} kinds, {bad} bad")
subprocess.run(["rm", "-rf", DIR])
sys.exit(bad > 0)
