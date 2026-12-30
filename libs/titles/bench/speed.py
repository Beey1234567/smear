"""The comparison: ten runs of each command after a warm-up, taking turns, old output removed before each run.
python3 speed.py BBTITLES MEDIA OUT.json TABLE CLIP     Nothing else may run at the same time.
TABLE is one of
  files  raw pictures from a file in memory to a file in memory, 4 processors
  one    the same on one processor
  away   from a file in memory to nowhere (standard output is /dev/null): the work without the cost of writing
The fastest of ffmpeg's commands from opponent.py run here; the opponent is the one with the lowest median in this table."""
import json, os, shutil, subprocess, sys
from opponent import FF, FONT, SHM, SIZES, command, place
from run import line, middle, turns

tool, media, out, table, clip = sys.argv[1:6]
runs = int(sys.argv[6]) if len(sys.argv) > 6 else 10
place(media, clip)
w, h = SIZES[clip]
shutil.copy(tool, f"{SHM}/bbtitles")
mine = [f"{SHM}/bbtitles", "--size", f"{w}x{h}", "--fps", "30", "--subs", f"{SHM}/{clip}.srt", "--font", FONT, f"{SHM}/{clip}.yuv", "-o"]
cases = {"bbtitles": ([mine + [f"{SHM}/out"]], f"{SHM}/out", None)}
ways = {"subtitles": {}, "drawtext": {}}
if table == "files":
    subprocess.run(FF + ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", "30", "-i", f"{SHM}/{clip}.yuv", "-f", "yuv4mpegpipe", "-y", f"{SHM}/{clip}.y4m"], check=True)
    ways.update({"drawtext, y4m": {"kind": "drawtext", "y4m": True}, "drawtext, 2 at once": {"kind": "drawtext", "parts": 2}, "subtitles, 3 at once": {"kind": "subtitles", "parts": 3}})
for k, a in ways.items():
    cases["ffmpeg " + k] = command(clip, **(a or {"kind": k}))
if table == "one":
    cases = {k: ([["taskset", "-c", "1"] + x for x in c], o, e) for k, (c, o, e) in cases.items()}
if table == "away":
    cases = {k: ([x[:-1] + ["-" if k == "bbtitles" else "pipe:1"] for x in c], o, e) for k, (c, o, e) in cases.items()}
got = turns(cases, runs)
best = min((k for k in got if k != "bbtitles"), key=lambda k: middle(got[k]))
alone = min((k for k in got if k != "bbtitles" and "at once" not in k), key=lambda k: middle(got[k]))
ratio = {k: middle(got[k]) / middle(got["bbtitles"]) for k in got}
print(f"{table} {clip}: {ratio[best]:.2f} times faster than '{best}', {ratio[alone]:.2f} than '{alone}'")
for k in got:
    print(f"  {k}: {line(got[k])}, ratio {ratio[k]:.2f}")
old = json.load(open(out)) if os.path.exists(out) else {}
old.setdefault(table, {})[clip] = {"best": best, "best alone": alone, "cases": {k: {"command": " & ".join(" ".join(c) for c in cases[k][0]), "runs": got[k]} for k in got}}
json.dump(old, open(out, "w"), indent=0)
shutil.rmtree(SHM)
