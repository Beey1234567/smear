"""Photographs to PPM files: bbjpeg against djpeg, a threaded libjpeg-turbo program and ffmpeg; input and output in memory (tmpfs).
decode_speed.py BBJPEG TURBO DJPEG OUT.json WORKDIR RUNS THREADS DIR_12MP DIR_1080P
All files of both folders are decoded in groups of 40, because the results of all would not fit into the memory; the time of a run is the sum over the
groups. The sides take turns group by group, results are removed before each run, and one round warms up. Processor time and peak
memory are those of all processes of a side. Nothing else may run."""
import json, os, resource, shutil, statistics, subprocess, sys, time

bb, turbo, djpeg, out, work = sys.argv[1:6]
runs, threads = int(sys.argv[6]), sys.argv[7]
big, small = ([os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith(".jpg")] for d in sys.argv[8:10])
src, res = work + "/in", work + "/res"
shutil.rmtree(work, ignore_errors=True)
os.makedirs(src)
pin = {0} if threads == "1" else None


def groups(files):
    names = []
    for f in files:
        shutil.copy(f, src)
        names.append(f"{src}/{os.path.basename(f)}")
    return [names[i:i + 40] for i in range(0, len(names), 40)]


def feed(cmd, pairs):
    """As many processes at a time as there are threads, one for each file."""
    return ["xargs", "-P", threads, "-n", "2"] + cmd, ("\n".join(pairs)).encode()


def name(f): return f"{res}/{os.path.basename(f)[:-4]}.ppm"


SIDES = {
    "bbjpeg": lambda fs: ([bb, "decode", "--threads", threads, *fs, "-o", res], None),
    "djpeg": lambda fs: feed([djpeg, "-outfile"], [x for f in fs for x in (name(f), f)]),
    "libjpeg-turbo, threads": lambda fs: ([turbo, "decode", threads, "lines", "0", res, *fs], None),
}
# Seven words for each file, because options of the output stand between input and output.
SIDES["ffmpeg"] = lambda fs: (["xargs", "-P", threads, "-n", "7", "ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "1"], ("\n".join(x for f in fs for x in ("-i", f, "-pix_fmt", "rgb24", "-f", "image2", name(f)))).encode())
if threads == "1": del SIDES["ffmpeg"]


def once(side, files):
    shutil.rmtree(res, ignore_errors=True)
    os.makedirs(res)
    cmd, text = SIDES[side](files)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    t = time.perf_counter()
    subprocess.run(cmd, input=text, check=True, preexec_fn=(lambda: os.sched_setaffinity(0, pin)) if pin else None)
    t = time.perf_counter() - t
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    made = len(os.listdir(res))
    if made != len(files): sys.exit(f"{side}: {made} files instead of {len(files)}")
    return t, after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime


result = json.load(open(out)) if os.path.exists(out) else {}
table = {}
for kind, files in (("12 megapixels", big), ("1080p", small)):
    parts = groups(files)
    table[kind] = {s: {"wall": [0.0] * runs, "cpu": [0.0] * runs} for s in SIDES}
    for part in parts:
        for r in range(runs + 1):
            for s in SIDES:
                t, c = once(s, part)
                if r:
                    table[kind][s]["wall"][r - 1] += t
                    table[kind][s]["cpu"][r - 1] += c
        print(kind, "group done", flush=True)
    table[kind]["files"], table[kind]["bytes"] = len(files), sum(os.path.getsize(f) for f in files)
    for f in files: os.remove(f"{src}/{os.path.basename(f)}")
table["all"] = {s: {k: [a + b for a, b in zip(table["12 megapixels"][s][k], table["1080p"][s][k])] for k in ("wall", "cpu")} for s in SIDES}
result[f"threads {threads}"] = table
json.dump(result, open(out, "w"), indent=1)
shutil.rmtree(work, ignore_errors=True)
for kind in ("12 megapixels", "1080p", "all"):
    own = statistics.median(table[kind]["bbjpeg"]["wall"])
    for s in SIDES:
        w = table[kind][s]["wall"]
        print(f"{kind} t{threads} {s:24} {statistics.median(w):.3f} s ({min(w):.3f} to {max(w):.3f}), processor {statistics.median(table[kind][s]['cpu']):.2f} s, against bbjpeg {statistics.median(w) / own:.2f}", flush=True)
