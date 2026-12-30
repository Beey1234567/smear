#!/usr/bin/env python3
"""A web server for the checks, on this machine only: server.py FOLDER [PORT] [--delay MS] [--log FILE] [--tls PEM]

/x/NAME        the file FOLDER/x/NAME, with ranges
/whole/NAME    the same from a server that cannot send parts
/moved/NAME    sends on to /NAME
/slow/NAME     a little at a time
/cut/NAME      ends each answer after half of it
/spoil/NAME    wrong bytes in the second half of every answer
/lies/NAME     an answer whose range is not the one that was asked for
/e404/, /e500/ these answers
/live/N/S/LIST a playlist of the pieces of FOLDER/LIST that grows as if it were live: pieces of S seconds, N of them in the list; the time counts from the first question of each program
"""
import argparse, http.server, os, re, socketserver, sys, threading, time

p = argparse.ArgumentParser()
p.add_argument("folder")
p.add_argument("port", type=int, nargs="?", default=8123)
p.add_argument("--delay", type=float, default=0)
p.add_argument("--log")
p.add_argument("--tls", help="a file with a certificate and its key: then the server speaks https")
a = p.parse_args()
LIVE, LOCK = {}, threading.Lock()


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    # Head and body go out together; without this small answers wait for 40 ms.
    wbufsize = 65536

    def setup(self):
        super().setup()
        import socket
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def log_message(self, *x):
        pass

    def do_HEAD(self):
        self.do_GET()

    def send(self, code, body, **heads):
        self.send_response(code)
        for k, v in heads.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    def do_GET(self):
        if a.delay:
            time.sleep(a.delay / 1000)
        path = self.path.split("?")[0]
        if a.log:
            open(a.log, "a").write(f"{self.command} {self.path} {self.headers.get('Range', '')}\n")
        how, _, name = path[1:].partition("/")
        if how in ("e404", "e500"):
            return self.send(int(how[1:]), b"no")
        if how == "moved":
            return self.send(302, b"", Location="/" + name)
        if how == "live":
            return self.live(path, name)
        if how not in ("whole", "slow", "cut", "spoil", "lies"):
            how, name = "", path[1:]
        file = os.path.join(a.folder, name)
        if ".." in name or not os.path.isfile(file):
            return self.send(404, b"no such file")
        size = os.path.getsize(file)
        kind = {"m3u8": "application/vnd.apple.mpegurl", "ts": "video/mp2t", "mp4": "video/mp4", "mp3": "audio/mpeg"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
        m = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))
        if m and how != "whole":
            lo, hi = int(m[1]), min(int(m[2] or size), size - 1)
            if lo >= size:
                return self.send(416, b"", Content_Range=f"bytes */{size}")
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {lo + (how == 'lies')}-{hi}/{size}")
        else:
            lo, hi = 0, size - 1
            self.send_response(200)
        n = hi - lo + 1
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(n))
        if how != "whole":
            self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if self.command != "GET":
            return
        stop = n if how != "cut" or n < 2 else n // 2
        with open(file, "rb") as f:
            f.seek(lo)
            done = 0
            try:
                while done < stop:
                    b = f.read(min(1 << 18 if how != "slow" else 4096, stop - done))
                    if how == "spoil" and done + len(b) > n // 2:
                        b = bytes(x ^ 0x5A for x in b)
                    self.wfile.write(b)
                    done += len(b)
                    if how == "slow":
                        self.wfile.flush()
                        time.sleep(0.01)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True
        if stop < n:
            self.wfile.flush()
            self.close_connection = True

    def live(self, path, name):
        many, long, list_name = name.split("/", 2)
        folder = os.path.dirname(list_name)
        if not list_name.endswith(".m3u8"):
            return self.send(200, open(os.path.join(a.folder, list_name), "rb").read(), Content_Type="video/mp2t")
        with LOCK:
            begun = LIVE.setdefault(self.path + self.headers.get("User-Agent", ""), time.time())
        text = open(os.path.join(a.folder, list_name)).read()
        parts = re.findall(r"#EXTINF:[^\n]*\n([^\n#]+)\n", text)
        lengths = re.findall(r"#EXTINF:([\d.]+)", text)
        # Four pieces are there at the beginning.
        end = min(4 + int((time.time() - begun) / float(long)), len(parts))
        first = max(0, end - int(many))
        out = f"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:{max(1, round(max(map(float, lengths))))}\n#EXT-X-MEDIA-SEQUENCE:{first}\n"
        out += "".join(f"#EXTINF:{lengths[i]},\n{parts[i]}\n" for i in range(first, end))
        if end == len(parts):
            out += "#EXT-X-ENDLIST\n"
        self.send(200, out.encode(), Content_Type="application/vnd.apple.mpegurl", Cache_Control="no-cache")


class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    request_queue_size = 128


server = S(("127.0.0.1", a.port), H)
if a.tls:
    import ssl
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.load_cert_chain(a.tls)
    server.socket = c.wrap_socket(server.socket, server_side=True)
server.serve_forever()
