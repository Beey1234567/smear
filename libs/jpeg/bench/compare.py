"""Component samples of bbjpeg against libjpeg-turbo with its accurate transform (planes.c).
compare.py BBJPEG PLANES WORKDIR OUT.txt DIR|FILE ...     every line: file, largest difference, share of samples that differ, warnings"""
import collections, os, shutil, subprocess, sys
bb, planes, work, out = sys.argv[1:5]
files = [os.path.join(p, n) for p in sys.argv[5:] if os.path.isdir(p) for n in sorted(os.listdir(p)) if n.endswith(".jpg")] + [p for p in sys.argv[5:] if os.path.isfile(p)]
lines, said = [], []
for at in range(0, len(files), 24):
    part = files[at:at + 24]
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    said += subprocess.run([bb, "decode", "--format", "planes", *part, "-o", work], capture_output=True, text=True).stderr.splitlines()
    pairs = [x for f in part for x in (f, f"{work}/{os.path.basename(f)[:-4]}.yuv")]
    lines += subprocess.run([planes, "compare", *pairs], capture_output=True, text=True).stdout.splitlines()
shutil.rmtree(work, ignore_errors=True)
rows = [l.split("\t") for l in lines]
count = collections.Counter(r[1] for r in rows)
with open(out, "w") as f:
    for r in rows: f.write("\t".join([os.path.basename(r[0])] + r[1:]) + "\n")
    f.write("\nmessages of bbjpeg\n" + "\n".join(s.replace(os.path.dirname(s.split(": ")[1]) + "/", "") if ": " in s else s for s in said) + "\n")
print(len(files), "files;", ", ".join(f"{k}: {v}" for k, v in sorted(count.items())))
