"""A server that does one thing wrong, chosen by the path: /KIND/file. For check_broken.py.

Usage: broken_server.py FILE PORT TLS_PORT CERT KEY
"""
import re
import socket
import ssl
import struct
import sys
import threading
import time

DATA = open(sys.argv[1], "rb").read()
PORT, TLS_PORT = int(sys.argv[2]), int(sys.argv[3])
COUNT = {}
LOCK = threading.Lock()
SEEN = []


def count(key):
    with LOCK:
        COUNT[key] = COUNT.get(key, 0) + 1
        return COUNT[key]


def head(status, *lines):
    return (f"HTTP/1.1 {status}\r\n" + "".join(x + "\r\n" for x in lines) + "\r\n").encode()


def part(first, last, *more, total=None, tag='"a"'):
    return head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{total or len(DATA)}", f"Content-Length: {last - first + 1}", f"ETag: {tag}", *more)


def drip(c, data, step, pause):
    for i in range(0, len(data), step):
        c.sendall(data[i:i + step])
        time.sleep(pause)


def reset(c):
    c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    c.close()


def answer(c, kind, first, last, ranged, request):
    """Returns whether the connection goes on."""
    body = DATA[first:last + 1]
    n = count(kind)
    if kind == "good":
        c.sendall(part(first, last) + body)
        return True
    if kind == "silent":
        time.sleep(60)
    elif kind == "closes":
        pass
    elif kind == "drips_head":
        drip(c, part(first, last), 1, 0.5)
    elif kind == "endless_head":
        c.sendall(b"HTTP/1.1 206 Partial Content\r\n")
        while True:
            c.sendall(b"X-Filler: " + b"y" * 1000 + b"\r\n")
    elif kind == "endless_line":
        c.sendall(b"HTTP/1.1 206 Partial Content\r\nX: ")
        while True:
            c.sendall(b"y" * 65536)
    elif kind == "cut_once":
        if n in (2, 3):
            c.sendall(part(first, last) + body[:len(body) // 2])
        else:
            c.sendall(part(first, last) + body)
            return True
    elif kind == "cut_always":
        c.sendall(part(first, last) + body[:200_000])
    elif kind == "cut_same_place":
        c.sendall(part(first, last) + (body if first < 300_000 and last < 300_000 else b""))
        return first < 300_000 and last < 300_000
    elif kind == "resets":
        c.sendall(part(first, last) + body[:200_000])
        time.sleep(0.1)
        reset(c)
    elif kind == "too_short":
        c.sendall(part(first, last) + body[:-1])
    elif kind == "too_long":
        c.sendall(part(first, last) + body + b"more than was said" * 10)
        return True
    elif kind == "bad_length":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", "Content-Length: -5") + body)
    elif kind == "huge_length":
        c.sendall(head("200 OK", "Content-Length: 99999999999999999999999") + body)
    elif kind == "two_lengths":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", f"Content-Length: {len(body)}", "Content-Length: 7") + body)
    elif kind == "length_and_range":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", f"Content-Length: {len(body) + 5}") + body)
    elif kind == "no_ranges":
        c.sendall(head("200 OK", f"Content-Length: {len(DATA)}") + DATA)
        return True
    elif kind == "no_ranges_no_length":
        c.sendall(head("200 OK") + DATA)
    elif kind == "no_ranges_large":
        c.sendall(head("200 OK", "Content-Length: 2000000000"))
        while True:
            c.sendall(DATA)
    elif kind == "endless_body":
        c.sendall(head("200 OK"))
        while True:
            c.sendall(b"\0" * 65536)
    elif kind == "wrong_part":
        c.sendall(part(first + 10, last, total=len(DATA)) + body[10:])
    elif kind == "larger_part":
        c.sendall(part(first, min(last + 5000, len(DATA) - 1)) + DATA[first:last + 5001])
    elif kind == "smaller_part":
        # Allowed: a server may send less than was asked for.
        last = min(last, first + 99_999)
        c.sendall(part(first, last) + DATA[first:last + 1])
        return True
    elif kind == "changes":
        c.sendall(part(first, last, tag=f'"{n}"') + body)
        return True
    elif kind == "shrinks":
        c.sendall(part(first, last, total=len(DATA) - (n > 1)) + body)
        return True
    elif kind == "drops_ranges":
        c.sendall(part(first, last) + body if n == 1 else head("200 OK", f"Content-Length: {len(DATA)}") + DATA)
    elif kind == "loop":
        c.sendall(head("302 Found", f"Location: /loop/{n}", "Content-Length: 0"))
        return True
    elif kind == "to_file":
        c.sendall(head("302 Found", "Location: file:///etc/passwd", "Content-Length: 0"))
    elif kind == "to_nowhere":
        c.sendall(head("302 Found", "Content-Length: 0"))
    elif kind == "to_http":
        c.sendall(head("302 Found", f"Location: http://localhost:{PORT}/good/f", "Content-Length: 0"))
    elif kind == "to_other_host":
        c.sendall(head("302 Found", f"Location: http://127.0.0.2:{PORT}/tells_login/f", "Content-Length: 0"))
    elif kind == "tells_login":
        # Good only without a password.
        c.sendall(head("403 Forbidden", "Content-Length: 0") if "authorization" in request.lower() else part(first, last) + body)
        return True
    elif kind == "needs_login":
        c.sendall(part(first, last) + body if "Authorization: Basic dXNlcjpzZWNyZXQ=" in request else head("401 Unauthorized", "Content-Length: 0"))
        return True
    elif kind == "slow":
        c.sendall(part(first, last))
        drip(c, body, 50, 0.5)
    elif kind == "stops":
        c.sendall(part(first, last) + body[:1000])
        time.sleep(60)
    elif kind == "chunked":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", "Transfer-Encoding: chunked", 'ETag: "a"'))
        for i in range(0, len(body), 10_007):
            p = body[i:i + 10_007]
            c.sendall(b"%x;note=1\r\n" % len(p) + p + b"\r\n")
        c.sendall(b"0\r\nX-End: yes\r\n\r\n")
        return True
    elif kind == "chunked_bad":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", "Transfer-Encoding: chunked") + b"zz\r\n" + body)
    elif kind == "chunked_huge":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", "Transfer-Encoding: chunked") + b"ffffffffffffffffffff\r\n" + body)
    elif kind == "chunked_cut":
        c.sendall(head("206 Partial Content", f"Content-Range: bytes {first}-{last}/{len(DATA)}", "Transfer-Encoding: chunked") + b"ffffff\r\n" + body[:5000])
    elif kind == "busy_twice":
        if n <= 2:
            c.sendall(head("503 Service Unavailable", "Content-Length: 4") + b"busy")
        else:
            c.sendall(part(first, last) + body)
        return True
    elif kind == "busy":
        c.sendall(head("503 Service Unavailable", "Content-Length: 4") + b"busy")
        return True
    elif kind in ("401", "403", "404", "418"):
        c.sendall(head(kind + " No", "Content-Length: 2") + b"no")
        return True
    elif kind == "gzip":
        c.sendall(part(first, last, "Content-Encoding: gzip") + body)
    elif kind == "no_http":
        c.sendall(b"220 ftp ready\r\n" * 10)
    elif kind == "folded":
        c.sendall(b"HTTP/1.1 206 Partial Content\r\n Content-Length: 5\r\n\r\n")
    elif kind == "nul":
        c.sendall(b"\0" * 5000)
    return False


def serve(c):
    try:
        c.settimeout(60)
        buf = b""
        while True:
            while b"\r\n\r\n" not in buf:
                d = c.recv(65536)
                if not d:
                    return
                buf += d
            request, buf = buf.split(b"\r\n\r\n", 1)
            request = request.decode()
            kind = request.split(" ")[1].split("/")[1]
            r = re.search(r"Range: bytes=(\d+)-(\d+)", request)
            first, last = (int(r[1]), min(int(r[2]), len(DATA) - 1)) if r else (0, len(DATA) - 1)
            if not answer(c, kind, first, last, bool(r), request):
                return
    except (OSError, IndexError, ValueError):
        pass
    finally:
        try:
            if isinstance(c, ssl.SSLSocket):
                c.unwrap()
        except (OSError, ValueError):
            pass
        c.close()


def loop(port, wrap):
    s = socket.create_server(("0.0.0.0", port), backlog=128)
    while True:
        c, _ = s.accept()
        c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        def work(c=c):
            try:
                c2 = wrap(c) if wrap else c
            except (OSError, ssl.SSLError):
                return c.close()
            serve(c2)
        threading.Thread(target=work, daemon=True).start()


ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(sys.argv[4], sys.argv[5])


def odd_tls(port, act):
    s = socket.create_server(("0.0.0.0", port), backlog=128)
    while True:
        c, _ = s.accept()
        threading.Thread(target=act, args=(c,), daemon=True).start()


def tls_garbage(c):
    c.recv(4096)
    c.sendall(b"\x16\x03\x03\x40\x00" + b"\xff" * 20000)
    c.close()


def tls_silent(c):
    time.sleep(60)
    c.close()


def tls_cut(c):
    """Sends a good answer without a length, and closes the connection without the end that TLS has."""
    try:
        t = ctx.wrap_socket(c, server_side=True)
        t.recv(65536)
        t.sendall(head("200 OK") + DATA[:len(DATA) // 2])
        socket.socket(fileno=t.detach()).close()
    except OSError:
        pass


threading.Thread(target=odd_tls, args=(TLS_PORT + 1, tls_garbage), daemon=True).start()
threading.Thread(target=odd_tls, args=(TLS_PORT + 2, tls_silent), daemon=True).start()
threading.Thread(target=odd_tls, args=(TLS_PORT + 3, tls_cut), daemon=True).start()
threading.Thread(target=loop, args=(TLS_PORT, lambda c: ctx.wrap_socket(c, server_side=True)), daemon=True).start()
loop(PORT, None)
