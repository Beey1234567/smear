"""Compares two builds of bbframes on raw pictures in memory, taking turns: do they make the same files in the same time?
python3 same_speed.py OLD NEW MEDIA [RUNS]"""
import filecmp, os, shutil, statistics, subprocess, sys, time
from opponent import CLIPS, FF

tools, media, runs = sys.argv[1:3], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 20
D = "/dev/shm/frames_same"
for clip, size in CLIPS.items():
    shutil.rmtree(D, ignore_errors=True)
    os.makedirs(D)
    subprocess.run(FF + ["-i", f"{media}/{clip}.mp4", "-fps_mode", "passthrough", "-frames:v", "120", "-f", "rawvideo", "-pix_fmt", "rgb24", D + "/in.rgb"], check=True)
    took = [[], []]
    for i in range(runs + 1):
        for k in (0, 1) if i % 2 else (1, 0):
            shutil.rmtree(f"{D}/{k}", ignore_errors=True)
            os.makedirs(f"{D}/{k}")
            t = time.perf_counter()
            subprocess.run([tools[k], "png", "--size", size, D + "/in.rgb", "-o", f"{D}/{k}/%05d.png"], check=True)
            if i:
                took[k].append(time.perf_counter() - t)
    names = sorted(os.listdir(D + "/0"))
    same = names == sorted(os.listdir(D + "/1")) and all(filecmp.cmp(f"{D}/0/{n}", f"{D}/1/{n}", False) for n in names)
    a, b = map(statistics.median, took)
    print(f"{clip}: old {a:.3f} s ({min(took[0]):.3f} to {max(took[0]):.3f}), new {b:.3f} s ({min(took[1]):.3f} to {max(took[1]):.3f}), new/old {b / a:.2f}, {'same files' if same else 'FILES DIFFER'}", flush=True)
shutil.rmtree(D, ignore_errors=True)
print("SAME SPEED DONE")
