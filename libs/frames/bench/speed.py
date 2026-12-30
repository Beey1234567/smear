"""The comparison: ten runs of each command after a warm-up, taking turns, old output removed before each run.
python3 speed.py BBFRAMES MEDIA OPPONENT.json OUT.json DISKDIR [raw|job|TABLE [CLIP,CLIP...]]
The last words leave out the other tables, such as all but "job, 4 processors, memory", and the other clips; what
OUT.json holds of those stays. Nothing else may run at the same time.
Tables: raw pictures from memory and whole jobs, on 4 processors and on one, with the files going to memory and to the
disk. The opponent for each clip is the quickest allowed command in OPPONENT.json for the same kind of work."""
import json, os, shutil, subprocess, sys, time
from opponent import CLIPS, FF, SHM, commands, middle

tool, media, opponent, out, disk = sys.argv[1:6]
part = sys.argv[6] if len(sys.argv) > 6 else ""
wanted = sys.argv[7].split(",") if len(sys.argv) > 7 else list(CLIPS)
found = json.load(open(opponent))
PICTURES = 120
result = json.load(open(out)) if os.path.exists(out) else {}


def pick(rows, one):
    rows = [r for r in rows if r["allowed"] and (not one or r["parts"] == 1)]
    return min(rows, key=middle)


def once(cmds, folder, pin):
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    if folder.startswith(disk):
        os.sync()
    t = time.perf_counter()
    ps = [subprocess.Popen((["taskset", "-c", "1"] if pin else []) + c, stderr=subprocess.PIPE) for c in cmds]
    said = [p.communicate()[1] for p in ps]
    t = time.perf_counter() - t
    if any(p.returncode for p in ps):
        sys.exit(f"failed: {cmds} {said}")
    e = [x.stat().st_size for x in os.scandir(folder)]
    return round(t, 4), sum(e), len(e)


def compare(table, clip, job, where, one, runs, default):
    if not table.startswith(part):
        return
    raw, video = f"{SHM}/{clip}.rgb", f"{SHM}/{clip}.mp4"
    folder = (SHM if where == "memory" else disk) + "/out"
    r = found[clip]
    count = r["count"] if job else PICTURES
    best = pick(r["jobs" if job else "ways"], one)
    v, rate = (video, r["rate"]) if job else (None, None)
    name = folder + "/%05d.png"
    todo = {
        "bbframes": [[tool, "png"] + ([video] if job else ["--size", CLIPS[clip], raw]) + ["-o", name]],
        "bbframes small": [[tool, "png", "--level", "small"] + ([video] if job else ["--size", CLIPS[clip], raw]) + ["-o", name]],
        "ffmpeg best": commands(clip, count, best["level"], best["pred"], 1 if one and not job else best["threads"], best["parts"], v, rate, folder),
    }
    if default:
        todo["ffmpeg default"] = commands(clip, count, "default", None, None, 1, v, rate, folder)
    if job and not one and where == "memory":
        todo["decoding alone"] = [FF + ["-i", video, "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "/dev/null"]]
    if one and not default:
        del todo["bbframes small"]
    row = {k: {"command": " & ".join(" ".join(c) for c in x), "seconds": [], "bytes": 0} for k, x in todo.items()}
    for i in range(runs + 1):
        for k, cmds in todo.items():
            t, b, n = once(cmds, folder, one)
            if n != count and k != "decoding alone":
                sys.exit(f"{k}: {n} files instead of {count}")
            row[k]["bytes"] = b
            if i:
                row[k]["seconds"].append(t)
    row["pictures"] = count
    result.setdefault(table, {})[clip] = row
    shutil.rmtree(folder, ignore_errors=True)
    json.dump(result, open(out, "w"), indent=0)
    print(f"{table} {clip}: " + ", ".join(f"{k} {middle(row[k]):.3f} s {row[k]['bytes'] / 1e6:.1f} MB" for k in todo) + f"; ratio {middle(row['ffmpeg best']) / middle(row['bbframes']):.2f}", flush=True)


os.makedirs(SHM, exist_ok=True)
for clip, size in ((c, CLIPS[c]) for c in wanted):
    raw, video = f"{SHM}/{clip}.rgb", f"{SHM}/{clip}.mp4"
    shutil.copy(f"{media}/{clip}.mp4", video)
    if not part.startswith("job"):
        subprocess.run(FF + ["-i", video, "-fps_mode", "passthrough", "-frames:v", str(PICTURES), "-f", "rawvideo", "-pix_fmt", "rgb24", raw], check=True)
        compare("raw, 4 processors, memory", clip, False, "memory", False, 10, True)
        compare("raw, 1 processor, memory", clip, False, "memory", True, 10, True)
        compare("raw, 4 processors, disk", clip, False, "disk", False, 10, False)
        os.remove(raw)
    if not part.startswith("raw"):
        compare("job, 4 processors, memory", clip, True, "memory", False, 10, True)
        compare("job, 4 processors, disk", clip, True, "disk", False, 10, False)
        compare("job, 1 processor, memory", clip, True, "memory", True, 10, False)
    os.remove(video)
shutil.rmtree(SHM, ignore_errors=True)
print("SPEED DONE")
