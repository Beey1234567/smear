#!/usr/bin/env python3
"""No option may be ignored: options.py PROGRAM FILE puts every option that `ffprobe -h full` names into two commands that would be done here, in front and behind, with and without a value, and lists
the ones with which they still are. Each of them has to stand in words.blood."""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
tool, f = sys.argv[1:3]
text = subprocess.run(["ffprobe", "-hide_banner", "-h", "full"], capture_output=True, text=True).stdout
names = sorted(set(re.findall(r"^ {0,3}-([A-Za-z][\w:-]*)", text, re.M)) | {"re", "y", "n", "stats", "xerror"})
base = [["-v", "error", "-show_format", f], ["-v", "error", "-show_entries", "stream=index", "-of", "json", f]]
jobs = [(n, b[:-1] + w + [f] if front else b + w) for n in names for b in base for w in (["-" + n], ["-" + n, "1"], ["-" + n, "error"], ["-no" + n]) for front in (True, False)]
env = dict(os.environ, SMEAR_SAY="1", SMEAR_USE="ours", SMEAR_FFPROBE="/bin/true")
with ThreadPoolExecutor(4) as e:
    here = [n + (" (with no)" if any(x.startswith("-no" + n) for x in w) else "") for (n, w), r in zip(jobs, e.map(lambda j: subprocess.run([tool, *j[1]], capture_output=True, env=env).stderr, jobs)) if b"done by smear" in r]
print(f"{len(names)} options, {len(jobs)} commands, {len(here)} done here:", " ".join(sorted(set(here))))
