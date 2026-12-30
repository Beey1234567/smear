"""Times bbtitles alone with different numbers of threads.  python3 quick.py MEDIA CLIP RUNS TOOL..."""
import os, sys
from opponent import FONT, SHM, SIZES, place
from run import line, middle, turns

media, clip, runs = sys.argv[1], sys.argv[2], int(sys.argv[3])
place(media, clip)
w, h = SIZES[clip]
cases = {}
for tool in sys.argv[4:]:
    for t in [int(x) for x in os.environ.get("THREADS", "1,2,3,4").split(",")]:
        cases[f"{tool.split('/')[-1]} {t} threads"] = ([[tool, "--size", f"{w}x{h}", "--fps", "30", "--subs", f"{SHM}/{clip}.srt", "--font", FONT, "--threads", str(t), f"{SHM}/{clip}.yuv", "-o", f"{SHM}/out"]], f"{SHM}/out", None)
for k, r in turns(cases, runs).items():
    print(clip, k, line(r))
