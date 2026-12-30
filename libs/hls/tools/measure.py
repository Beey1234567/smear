"""Runs the commands of bbhls as processes and measures time and memory.

Usage: measure.py BBHLS OUT.json files FILE...
       measure.py BBHLS OUT.json damaged FUZZ SEEDS_DIR FIRST SECONDS
The first form runs the given files. The second one makes damaged files with the fuzz program for the given time.
Exit status 0 and 1 are fine; anything else is a crash. The limits are 5 seconds and 256,000,000 bytes.
"""
import json
import os
import shutil
import subprocess
import sys
import time

LIMIT_S, LIMIT_BYTES = 5, 256_000_000


def run(args):
    """Exit status, seconds, bytes of memory and the last line of the messages."""
    start = time.monotonic()
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    message = p.stderr.read().decode(errors="replace")
    _, status, usage = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    return p.returncode, time.monotonic() - start, usage.ru_maxrss * 1024, message.strip().split("\n")[-1]


def commands(tool, path):
    if path.endswith(".m3u8"):
        return [["mp4", [tool, "mp4", path, "-o", "measured.mp4"]]]
    if path.endswith(".ts"):
        return [["probe", [tool, "probe", path, "--packets"]], ["mp4", [tool, "mp4", path, "-o", "measured.mp4"]]]
    return [["make --ts", [tool, "make", path, "--seconds", "0.1", "--ts", "-o", "measured"]],
            ["make --fmp4", [tool, "make", path, "--seconds", "0.1", "--fmp4", "-o", "measured"]],
            ["make, long", [tool, "make", path, "--seconds", "3600", "-o", "measured"]]]


def main():
    tool, out, mode = sys.argv[1:4]
    rows, bad, runs, accepted, slowest, largest = [], [], 0, 0, 0, 0

    def one(path, label):
        nonlocal runs, accepted, slowest, largest
        for name, args in commands(tool, path):
            shutil.rmtree("measured", ignore_errors=True)
            code, seconds, memory, message = run(args)
            runs += 1
            accepted += code == 0
            slowest, largest = max(slowest, seconds), max(largest, memory)
            row = {"input": label, "command": name, "exit": code, "seconds": round(seconds, 3), "bytes": memory, "message": message[:200]}
            if mode == "files":
                rows.append(row)
                print(label, name, "exit", code, "%.2f s" % seconds, "%d MB" % (memory / 1e6), message[:120], flush=True)
            if code not in (0, 1) or seconds > LIMIT_S or memory > LIMIT_BYTES:
                bad.append(row)
                print("BAD", row, flush=True)

    begin = time.monotonic()
    inputs = 0
    if mode == "files":
        for path in sys.argv[4:]:
            one(path, "/".join(path.split("/")[-2:]))
            inputs += 1
    else:
        fuzz, seeds, first, seconds = sys.argv[4], sys.argv[5], int(sys.argv[6]), float(sys.argv[7])
        while time.monotonic() - begin < seconds:
            for old in ("fuzz-input.mp4", "fuzz-input.ts"):
                if os.path.exists(old):
                    os.remove(old)
            shutil.rmtree("fuzz-input", ignore_errors=True)
            subprocess.run([fuzz, seeds, str(first + inputs), "1", "--save"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for path in ("fuzz-input.mp4", "fuzz-input.ts", "fuzz-input/index.m3u8"):
                if os.path.exists(path):
                    one(path, first + inputs)
            inputs += 1
    summary = {"inputs": inputs, "runs": runs, "accepted": accepted, "bad": bad, "seconds": round(time.monotonic() - begin, 1),
               "slowest_s": round(slowest, 3), "most_bytes": largest, "rows": rows}
    with open(out, "w") as f:
        json.dump(summary, f, indent=1)
    print({k: v for k, v in summary.items() if k != "rows"})


main()
