"""Compare release builds of bbh264 and FFmpeg on progressive 8-bit 4:2:0 clips.

    python3 bench_local.py ./original ./candidate clip.mp4 --previous ./previous
    python3 bench_local.py ./original ./candidate clip.mp4 --previous ./previous --profiled ./trained

First verify all raw pictures. Then warm up each program once and run whole
decodes to /dev/null. By default each program starts twice, once in each
direction. Use a multiple of twice the program count to preserve this balance.
"""
import argparse
import hashlib
import json
import os
import resource
import statistics
import subprocess
import time


def digest(command):
    result = hashlib.sha256()
    size = 0
    with subprocess.Popen(command + ["-"], stdout=subprocess.PIPE) as proc:
        for block in iter(lambda: proc.stdout.read(1024 * 1024), b""):
            result.update(block)
            size += len(block)
        if proc.wait():
            raise subprocess.CalledProcessError(proc.returncode, command)
    if not size:
        raise ValueError(f"no output from {command}")
    return result.hexdigest(), size


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def compare(args, clip, threads):
    count = str(threads)
    commands = {}
    for name in ("before", "previous", "after", "profiled"):
        exe = getattr(args, name)
        if exe:
            commands[name] = [exe, "decode", clip, "--threads", count, "-o"]
    commands["ffmpeg"] = [
        "ffmpeg", "-loglevel", "error", "-nostdin", "-threads", count,
        "-i", clip, "-map", "0:v:0", "-an", "-sn", "-dn", "-filter_threads", "1",
        "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-y",
    ]
    checks = {name: digest(cmd) for name, cmd in commands.items()}
    if len(set(checks.values())) != 1:
        raise ValueError(f"{clip} output mismatch at {threads} threads: {checks}")
    checksum, size = checks["after"]
    names = list(commands)
    runs = {name: [] for name in names}
    processor = {name: [] for name in names}
    for i in range(-1, args.runs):
        start_at = i % len(names)
        order = names[start_at:] + names[:start_at]
        if i >= 0 and (i // len(names)) % 2:
            order.reverse()
        for name in order:
            used = cpu()
            start = time.perf_counter()
            subprocess.run(commands[name] + [os.devnull], check=True)
            elapsed = time.perf_counter() - start
            if i >= 0:
                runs[name].append(round(elapsed, 6))
                processor[name].append(round(cpu() - used, 6))
    medians = {name: statistics.median(values) for name, values in runs.items()}
    print(json.dumps(dict(clip=clip, threads=threads, sha256=checksum, raw_bytes=size,
                          seconds=runs, cpu_seconds=processor, medians=medians)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("clips", nargs="+")
    parser.add_argument("--previous", help="additional release build to compare")
    parser.add_argument("--profiled", help="also measure a profile-guided build")
    parser.add_argument("--runs", type=int, help="timed decodes per program")
    parser.add_argument("--threads", type=int, nargs="+", default=[4, 1])
    args = parser.parse_args()
    if args.runs is None:
        args.runs = 2 * (3 + bool(args.previous) + bool(args.profiled))
    if args.runs < 1 or any(not 1 <= n <= 64 for n in args.threads):
        parser.error("use at least one run and 1 to 64 threads")
    for clip in args.clips:
        for threads in args.threads:
            compare(args, clip, threads)
