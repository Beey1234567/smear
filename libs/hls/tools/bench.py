"""Times bbhls against ffmpeg, and both against cp.

Usage: bench.py BBHLS WORK_DIR MEMORY_DIR OUT.json
Makes an MP4 file of 2 GB and the same as a transport stream in WORK_DIR, unless they are there. MEMORY_DIR is a
file system in memory with room for input and output (5 GB). Every command runs once to warm up and then ten times,
in turns with its rivals, and the one that starts changes. Outside the measured time, the output of the run before
is removed and written data is flushed.

"memory": input and output are both in MEMORY_DIR, so that nothing waits for a disk. "flushed": the input is read
into the page cache first, the output goes to WORK_DIR, and the time counts until all of it is on the disk.
"cached" is the smallest part of the input that was in memory before a measured run.

ffmpeg starts faster if it looks at less of the input (-probesize), but can then miss a track without a message. So
the packets in every output are counted, and "best_ffmpeg" is the fastest command that kept them all.
"""
import ctypes
import json
import mmap
import os
import resource
import shutil
import statistics
import subprocess
import sys
import time

FF = ["ffmpeg", "-nostdin", "-v", "error", "-y"]


def make(path, *args):
    if not os.path.exists(path):
        subprocess.run(FF + [*args, path], check=True)


def cached(path):
    """How much of a file is in the page cache, from 0 to 1."""
    libc = ctypes.CDLL(None, use_errno=True)
    size = os.path.getsize(path)
    pages = (size + mmap.PAGESIZE - 1) // mmap.PAGESIZE
    with open(path, "rb") as f, mmap.mmap(f.fileno(), size, flags=mmap.MAP_PRIVATE, prot=mmap.PROT_READ | mmap.PROT_WRITE) as m:
        found = (ctypes.c_ubyte * pages)()
        start = ctypes.c_char.from_buffer(m)
        if libc.mincore(ctypes.byref(start), ctypes.c_size_t(size), found):
            raise OSError(ctypes.get_errno(), "mincore")
        del start
    return sum(x & 1 for x in found) / pages


def warm(path):
    """Reads the file until it is in the page cache, as far as that is possible."""
    for _ in range(4):
        if cached(path) == 1:
            break
        with open(path, "rb") as f:
            while f.read(1 << 24):
                pass
    return cached(path)


def count(path):
    """How many packets each track has, the picture first."""
    out = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,nb_read_packets",
                          "-of", "json", path], capture_output=True, text=True).stdout
    found = {}
    for s in json.loads(out or "{}").get("streams", []):
        found[s["codec_type"]] = int(s.get("nb_read_packets", 0))
    return [found.get("video", 0), found.get("audio", 0)]


def count_all(out):
    """The packets in all segments, or in the one file, of a folder."""
    total = [0, 0]
    names = sorted(os.listdir(out))
    for name in names:
        if name.endswith((".ts", ".m4s", ".mp4")) and name != "init.mp4":
            path = os.path.join(out, name)
            n = count("concat:%s|%s" % (os.path.join(out, "init.mp4"), path) if name.endswith(".m4s") else path)
            total = [total[0] + n[0], total[1] + n[1]]
    return total


def timed(args, out, flush):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    if flush:
        for name in os.listdir(out):
            fd = os.open(os.path.join(out, name), os.O_RDONLY)
            os.fsync(fd)
            os.close(fd)
    wall = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return wall, after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime


def race(name, rivals, source, out, flush):
    runs, share, sizes, packets, wanted = {k: [] for k in rivals}, 1, {}, {}, count(source)
    for turn in range(11):
        order = list(rivals)
        for k in order[turn % len(order):] + order[:turn % len(order)]:
            shutil.rmtree(out, ignore_errors=True)
            os.mkdir(out)
            os.sync()
            here = warm(source)
            if turn:
                share = min(share, here)
            t = timed(rivals[k], out, flush)
            sizes[k] = [len(os.listdir(out)), sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out))]
            if turn:
                runs[k].append(t)
            elif k != "cp":
                packets[k] = count_all(out)
    shutil.rmtree(out, ignore_errors=True)
    row = {"name": name, "cached": round(share, 4), "commands": {k: " ".join(v) for k, v in rivals.items()}, "files_and_bytes": sizes,
           "packets": packets, "right": {k: v == wanted for k, v in packets.items()},
           "wall_s": {k: [round(x[0], 4) for x in v] for k, v in runs.items()},
           "cpu_s": {k: [round(x[1], 4) for x in v] for k, v in runs.items()}}
    row["median_wall_s"] = {k: round(statistics.median(v), 4) for k, v in row["wall_s"].items()}
    row["median_cpu_s"] = {k: round(statistics.median(v), 4) for k, v in row["cpu_s"].items()}
    ours = row["median_wall_s"]["bbhls"]
    row["ratio"] = {k: round(ours / v, 3) for k, v in row["median_wall_s"].items() if k != "bbhls"}
    row["range_wall_s"] = {k: [min(v), max(v)] for k, v in row["wall_s"].items()}
    best = min((v, k) for k, v in row["median_wall_s"].items() if k not in ("bbhls", "cp") and row["right"][k])
    row["best_ffmpeg"] = best[1]
    print(name, "| medians", row["median_wall_s"], "| best rival", best[1], "ratio", row["ratio"][best[1]], "| wrong", [k for k, v in row["right"].items() if not v], "| cached", row["cached"], flush=True)
    return row


def races(tool, movie, stream, out, flush):
    where = "flushed" if flush else "memory"
    list_, piece = out + "/index.m3u8", out + "/s%05d"
    hls = ["-f", "hls", "-hls_time", "6", "-hls_playlist_type", "vod"]
    cut = ["-f", "segment", "-segment_time", "6", "-segment_list", list_]
    pieces = ["-segment_format", "mp4", "-segment_format_options", "movflags=+frag_keyframe+empty_moov+default_base_moof"]
    copy = ["-c", "copy"]
    return [
        lambda: race("MP4 to TS segments, " + where, {
            "bbhls": [tool, "make", movie, "--seconds", "6", "--ts", "-o", out],
            "ffmpeg -f hls": FF + ["-i", movie] + copy + hls + [list_],
            "ffmpeg -f segment": FF + ["-i", movie] + copy + cut + ["-segment_format", "mpegts", piece + ".ts"],
            "ffmpeg -f hls, small probe": FF + ["-probesize", "32", "-i", movie] + copy + hls + [list_],
            "ffmpeg -f segment, small probe": FF + ["-probesize", "32", "-i", movie] + copy + cut + ["-segment_format", "mpegts", piece + ".ts"],
            "cp": ["cp", movie, out + "/x"]}, movie, out, flush),
        lambda: race("MP4 to fMP4 segments, " + where, {
            "bbhls": [tool, "make", movie, "--seconds", "6", "--fmp4", "-o", out],
            "ffmpeg -f hls": FF + ["-i", movie] + copy + hls + ["-hls_segment_type", "fmp4", list_],
            "ffmpeg -f segment": FF + ["-i", movie] + copy + cut + pieces + [piece + ".mp4"],
            "ffmpeg -f hls, small probe": FF + ["-probesize", "32", "-i", movie] + copy + hls + ["-hls_segment_type", "fmp4", list_],
            "ffmpeg -f segment, small probe": FF + ["-probesize", "32", "-i", movie] + copy + cut + pieces + [piece + ".mp4"],
            "cp": ["cp", movie, out + "/x"]}, movie, out, flush),
        lambda: race("TS to MP4, " + where, {
            "bbhls": [tool, "mp4", stream, "-o", out + "/x.mp4"],
            "ffmpeg": FF + ["-i", stream] + copy + [out + "/x.mp4"],
            "ffmpeg, large reads": FF + ["-blocksize", "1048576", "-i", stream] + copy + [out + "/x.mp4"],
            "ffmpeg, probe 32": FF + ["-probesize", "32", "-blocksize", "1048576", "-i", stream] + copy + [out + "/x.mp4"],
            "ffmpeg, probe 4 MB": FF + ["-probesize", "4000000", "-blocksize", "1048576", "-i", stream] + copy + [out + "/x.mp4"],
            "ffmpeg, analyzeduration 0": FF + ["-analyzeduration", "0", "-blocksize", "1048576", "-i", stream] + copy + [out + "/x.mp4"],
            "ffmpeg, headers in front": FF + ["-blocksize", "1048576", "-i", stream] + copy + ["-movflags", "+faststart", out + "/x.mp4"],
            "cp": ["cp", stream, out + "/x"]}, stream, out, flush),
    ]


def main():
    tool, work, memory, out = sys.argv[1:5]
    movie, stream = work + "/big.mp4", work + "/big.ts"
    make(movie, "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=25,noise=alls=40:allf=t", "-f", "lavfi", "-i", "sine=r=48000", "-t", "240",
         "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "72M", "-minrate", "72M", "-maxrate", "72M", "-bufsize", "72M", "-g", "50", "-c:a", "aac", "-b:a", "128k")
    make(stream, "-i", movie, "-c", "copy")
    info = {"mp4_bytes": os.path.getsize(movie), "ts_bytes": os.path.getsize(stream), "nproc": os.cpu_count(),
            "ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0]}
    print(info, flush=True)
    rows = []
    for i in range(3):
        source = stream if i == 2 else movie
        there = os.path.join(memory, os.path.basename(source))
        if not os.path.exists(there):
            shutil.copyfile(source, there)
        rows.append(races(tool, os.path.join(memory, "big.mp4"), os.path.join(memory, "big.ts"), memory + "/out", False)[i]())
        if i > 0:
            os.remove(there)
    for r in races(tool, movie, stream, work + "/out", True):
        rows.append(r())
    json.dump({"info": info, "rows": rows}, open(out, "w"), indent=1)


main()
