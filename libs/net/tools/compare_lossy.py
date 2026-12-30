"""bbnet and ffmpeg follow the same live stream from a server that spoils some of its answers.

Usage: [BEFORE=OTHER_BBNET] compare_lossy.py BBNET OUT.json RUNS [SHARE] [SECONDS] [PART_SECONDS] [DELAY]
One ffmpeg sends transport streams (parts of 2 s, a list of 6, old ones deleted) for 150 s. SHARE (0.12) of all answers are
spoiled: a 503, half of the content and then the end of the connection, or nothing at all while the connection stays open.
What happens to an answer depends only on the run, the file and how often this program asked for it, so all programs meet
the same. With DELAY every answer with a part comes so many seconds later. Each has a server of its own; all runs go on at the same time. Then every picture of each recording is looked up
in the source: a part counts as lost if any of its pictures is not there.
"""
import collections
import concurrent.futures
import http.server
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time

TOOL, OUT, RUNS = sys.argv[1], sys.argv[2], int(sys.argv[3])
SHARE = float(sys.argv[4]) if len(sys.argv) > 4 else 0.12
SECONDS = int(sys.argv[5]) if len(sys.argv) > 5 else 150
PART = int(sys.argv[6]) if len(sys.argv) > 6 else 2
DELAY = float(sys.argv[7]) if len(sys.argv) > 7 else 0
W = "/dev/shm/lossy"
shutil.rmtree(W, ignore_errors=True)
os.makedirs(W + "/live")
FF = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-y"]
KEEP = ["-live_start_index", "0"]
SAFE = ["-bsf:a", "aac_adtstoasc", "-movflags", "frag_keyframe+empty_moov"]  # Such a file can be read even if ffmpeg had to be killed.
PROGRAMS = {"bbnet": lambda u, o: [TOOL, "follow", u, "--all", "-o", o]}
if os.environ.get("BEFORE"):
    PROGRAMS["bbnet before"] = lambda u, o: [os.environ["BEFORE"], "follow", u, "--all", "-o", o]
PROGRAMS["ffmpeg"] = lambda u, o: FF + KEEP + ["-i", u, "-c", "copy", *SAFE, o]
for _s in (1, 2, 4):
    PROGRAMS[f"ffmpeg, retries, {_s} s patience"] = lambda u, o, s=_s: FF + KEEP + ["-seg_max_retry", "5", "-rw_timeout", f"{s}000000", "-i", u, "-c", "copy", *SAFE, o]
LOCK, HITS, SPOILED, ON = threading.Lock(), collections.Counter(), collections.Counter(), [False]


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        run, program, name = self.path.lstrip("/").split("/")
        with LOCK:
            HITS[self.path] += 1
            hit = HITS[self.path]
        r = random.Random(f"{run}:{name}:{hit}")
        mode = r.choice(["e503", "cut", "drop"]) if ON[0] and r.random() < SHARE else ""
        try:
            d = open(f"{W}/live/{name}", "rb").read()
        except OSError:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if mode:
            with LOCK:
                SPOILED[run, program, mode] += 1
        if mode == "drop":
            return  # The connection stays open.
        if mode == "e503":
            self.send_response(503)
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if DELAY and ON[0] and name.endswith(".ts"):
            time.sleep(DELAY)
        m = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))
        self.send_response(206 if m else 200)
        if m:
            a, b = int(m[1]), min(int(m[2] or len(d) - 1), len(d) - 1)
            self.send_header("Content-Range", f"bytes {a}-{b}/{len(d)}")
            d = d[a:b + 1]
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        try:
            if mode == "cut":
                self.wfile.write(d[:len(d) // 2])
                self.wfile.flush()
                self.connection.shutdown(2)
                self.close_connection = True
            else:
                self.wfile.write(d)
        except OSError:
            pass


class Web(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256

    def handle_error(self, *a):
        pass


def frames(path, kind):
    more = ["-map", "0:v:0", "-fps_mode", "passthrough"] if kind == "v" else ["-map", "0:a:0", "-c", "copy"]
    text = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, *more, "-f", "framemd5", "-"], capture_output=True, text=True).stdout
    times = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind + ":0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return [x.split(",")[5].strip() for x in text.splitlines() if x and x[0] != "#"], sorted(float(x.strip(",")) for x in times.split())


def look(job):
    run, program, path, code, message = job
    row = {"run": run, "program": program, "exit": code, "message": message[-1500:], "spoiled": sum(v for (r, p, _), v in SPOILED.items() if r == str(run) and p == str(list(PROGRAMS).index(program)))}
    if not os.path.exists(path):
        return row | {"lost": sorted(range(COUNT)), "times_off_ms": None}
    pictures, times = frames(path, "v")
    sounds, sound_times = frames(path, "a")
    here = collections.Counter(PICTURE[h][0] // FRAMES for h in pictures if h in PICTURE)
    row["lost"] = [i for i in range(COUNT) if here[i] < FRAMES]
    shift = [t - PICTURE[h][1] for t, h in zip(times, pictures) if h in PICTURE] + [t - SOUND[h][1] for t, h in zip(sound_times, sounds) if h in SOUND]
    row["times_off_ms"] = round((max(shift) - min(shift)) * 1000, 1) if shift else None
    return row


source = W + "/source.mp4"
subprocess.run(FF + ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=25", "-f", "lavfi", "-i", "anoisesrc=r=48000:a=0.2:seed=3", "-t", str(SECONDS), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "36",
                     "-pix_fmt", "yuv420p", "-g", str(25 * PART), "-keyint_min", str(25 * PART), "-sc_threshold", "0", "-bf", "0", "-c:a", "aac", source], check=True)
FRAMES, COUNT = 25 * PART, SECONDS // PART
PICTURE, SOUND = ({h: (i, t) for i, (h, t) in enumerate(zip(*frames(source, k)))} for k in "va")
web = Web(("127.0.0.1", 0), Handler)
threading.Thread(target=web.serve_forever, daemon=True).start()
sender = subprocess.Popen(FF + ["-re", "-i", source, "-c", "copy", "-f", "hls", "-hls_time", str(PART), "-hls_list_size", "6", "-hls_flags", "delete_segments", W + "/live/l.m3u8"])
time.sleep(PART * 4 + 1)
ON[0] = True
started = []
for run in range(RUNS):
    for k, (name, make) in enumerate(PROGRAMS.items()):
        out = f"{W}/{run}_{k}.mp4"
        started.append((run, name, out, subprocess.Popen(make(f"http://127.0.0.1:{web.server_port}/{run}/{k}/l.m3u8", out), stdout=subprocess.DEVNULL, stderr=open(out + ".log", "w"))))
# Everything should end some seconds after the sender. What does not, gets what Ctrl-C sends, so that it can still finish
# its file, and 10 s for that.
end, late = time.monotonic() + SECONDS + 20, set()
for signal, more in ((None, 0), (2, 10), (9, 5)):
    for *_, p in started:
        if signal and p.poll() is None:
            late.add(p.pid)
            p.send_signal(signal)
    while time.monotonic() < end + more and any(p.poll() is None for *_, p in started):
        time.sleep(0.2)
        if shutil.disk_usage(W).free < 100_000_000:
            for *_, p in started:
                p.kill()
            sender.kill()
            raise SystemExit("/dev/shm is nearly full; these numbers would say nothing")
    end = min(end + more, time.monotonic())
jobs = [(run, name, out, "did not end" if p.pid in late else p.returncode, open(out + ".log", errors="replace").read()) for run, name, out, p in started]
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    rows = list(pool.map(look, jobs))
json.dump({"share": SHARE, "delay": DELAY, "seconds": SECONDS, "part": PART, "parts": COUNT, "rows": rows}, open(OUT, "w"), indent=1)
by = {(r["run"], r["program"]): r for r in rows}
print(f"{RUNS} runs of {COUNT} parts of {PART} s, {SHARE:.0%} of the answers spoiled, {DELAY} s of delay for each part\n| Program | Lost in each run | Lost in all | Runs that hung | Spoiled answers | Times off by at most |\n|---|---|---|---|---|---|")
for name in PROGRAMS:
    r = [by[i, name] for i in range(RUNS)]
    off = [x["times_off_ms"] for x in r if x["times_off_ms"] is not None]
    print(f"| {name} | {', '.join(str(len(x['lost'])) for x in r)} | {sum(len(x['lost']) for x in r)} | {sum(x['exit'] == 'did not end' for x in r)} | {sum(x['spoiled'] for x in r)} | {max(off, default=0):.0f} ms |")
for name in [x for x in PROGRAMS if x.startswith("ffmpeg")]:
    print(f"parts that \"{name}\" has and bbnet has not:", [(i, sorted(set(by[i, 'bbnet']['lost']) - set(by[i, name]['lost']))) for i in range(RUNS) if set(by[i, "bbnet"]["lost"]) - set(by[i, name]["lost"])])
shutil.rmtree(W)
