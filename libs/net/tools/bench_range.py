"""One stretch out of a film on a server: time, bytes over the wire, processor time and memory.

Usage: bench_range.py OUT.json RUNS SCALE FILM_URL FROM TO PROGRAM...
PROGRAM is a name from the list below. The programs take turns and the one that starts changes; the first round
is a warm-up. Bytes are those that came in at the network interface "bbc" of lab.sh, headers and all, so that data
which a program asked for and threw away counts too. Outputs go to /dev/shm and are checked with ffprobe.
BBNET names our program, CA the authority file for https.
"""
import json
import os
import statistics
import subprocess
import sys
import time

FF = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]
OUT = "/dev/shm/bench_range"


def programs(url, start, end):
    span = str(end - start)
    tls = ["-ca_file", os.environ["CA"], "-tls_verify", "1"] if url.startswith("https") else []
    seek = ["-ss", str(start), "-t", span]
    ff = lambda *more, tail=(): FF + seek + tls + list(more) + ["-i", url, "-c", "copy", *tail, OUT + ".mp4"]
    ours = [os.environ.get("BBNET", "bbnet")]
    ca = ["--ca", os.environ["CA"]] if url.startswith("https") else []
    return {
        "ffmpeg": ff(),
        "ffmpeg, -ss behind -i": FF + tls + ["-i", url, *seek, "-c", "copy", OUT + ".mp4"],
        "ffmpeg, one connection": ff("-multiple_requests", "1"),
        "ffmpeg, one connection, small probe": ff("-multiple_requests", "1", "-probesize", "32", "-analyzeduration", "0"),
        "ffmpeg, small probe": ff("-probesize", "32", "-analyzeduration", "0"),
        "ffmpeg, short seeks read": ff("-short_seek_size", "1048576"),
        "ffmpeg, short seeks read, one connection": ff("-short_seek_size", "1048576", "-multiple_requests", "1"),
        "ffmpeg, large socket buffer": ff("-recv_buffer_size", "4194304"),
        "ffmpeg, all of these": ff("-probesize", "32", "-analyzeduration", "0", "-short_seek_size", "1048576", "-multiple_requests", "1"),
        "bbnet": ours + ["cut", url, "--from", str(start), "--to", str(end), "-o", OUT + ".mp4"] + ca,
        "bbnet, 1 thread": ours + ["cut", url, "--from", str(start), "--to", str(end), "-o", OUT + ".mp4", "--threads", "1"] + ca,
    }


def wire():
    return int(open("/sys/class/net/bbc/statistics/rx_bytes").read())


def one(args):
    if os.path.exists(OUT + ".mp4"):
        os.remove(OUT + ".mp4")
    before, start = wire(), time.monotonic()
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    message = p.stderr.read().decode(errors="replace")
    _, status, use = os.wait4(p.pid, 0)
    seconds = time.monotonic() - start
    p.returncode = os.waitstatus_to_exitcode(status)
    time.sleep(0.15)  # What is still on its way after the program has ended counts too.
    if p.returncode:
        raise SystemExit(f"{args}: {p.returncode} {message}")
    return {"s": seconds, "bytes": wire() - before, "cpu": use.ru_utime + use.ru_stime, "mem": use.ru_maxrss * 1024}


def packets():
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets,duration",
                        "-of", "json", OUT + ".mp4"], capture_output=True, text=True, check=True)
    return [[s["codec_type"], int(s["nb_read_packets"]), round(float(s["duration"]), 2)] for s in json.loads(r.stdout)["streams"]]


def main():
    out, runs, scale, url, start, end = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5]), float(sys.argv[6])
    table = programs(url, start, end)
    names = sys.argv[7:] or [n for n in table if not n.startswith("bbnet") and "behind" not in n]
    rows = {n: [] for n in names}
    found = {}
    for r in range(runs + 1):
        for k in range(len(names)):
            n = names[(k + r) % len(names)]
            x = one(table[n])
            if r == 0:
                found[n] = {"packets": packets(), "size": os.path.getsize(OUT + ".mp4")}
            else:
                rows[n].append(x)
    result = {"label": scale, "url": url, "from": start, "to": end, "runs": runs, "programs": []}
    print(f"{scale}: {url} {start} to {end} s, {runs} runs\n| Program | Median s | Range s | MB over the wire | Processor s | Memory MB | Packets |\n|---|---|---|---|---|---|---|")
    for n in names:
        m = {k: statistics.median(x[k] for x in rows[n]) for k in ("s", "bytes", "cpu", "mem")}
        lo, hi = min(x["s"] for x in rows[n]), max(x["s"] for x in rows[n])
        result["programs"].append({"name": n, "args": table[n], "median": m, "low": lo, "high": hi, "found": found[n], "all": rows[n]})
        print(f"| {n} | {m['s']:.3f} | {lo:.3f} to {hi:.3f} | {m['bytes'] / 1e6:.2f} | {m['cpu']:.2f} | {m['mem'] / 1e6:.0f} | {found[n]['packets']} |")
    json.dump(result, open(out, "w"), indent=1)


main()
