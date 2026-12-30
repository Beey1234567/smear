#!/usr/bin/env python3
"""Stopping smear in the middle: signals.py SMEAR FILM

A long job is stopped by signals at different moments, or its working process is killed. Checked: the status, that nothing of ours is left in the folder, that no process goes on, and that
ffmpeg does the job when the worker died by itself. FILM has to be long enough that the job takes a second or two.
"""
import os, signal, subprocess, sys, tempfile, time

tool, film = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
bad = 0


def children(pid):
    try:
        return [int(x) for x in open(f"/proc/{pid}/task/{pid}/children").read().split()]
    except OSError:
        return []


def one(number, wait, whom, group=False, words=("-vf", "fps=5", "o%d.png")):
    global bad
    d = tempfile.mkdtemp()
    p = subprocess.Popen([tool, "-y", "-i", film, *words], cwd=d, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True, env={**os.environ, "SMEAR_SAY": "1", "SMEAR_FFMPEG": "/bin/true", "TMPDIR": d})
    time.sleep(wait)
    # The first child only waits for the end of the others, to sweep up; the last one does the job.
    kids = children(p.pid)
    if group:
        os.killpg(p.pid, number)
    else:
        os.kill({"parent": p.pid, "child": kids[-1], "helper": kids[0]}[whom], number)
    t = time.time()
    err = p.stderr.read().decode()
    p.wait()
    t = time.time() - t
    time.sleep(0.05)
    alive = [k for k in kids if os.path.exists(f"/proc/{k}")]
    left = os.listdir(d)
    want = {("parent", signal.SIGKILL): -9, ("helper", signal.SIGKILL): 0, ("child", signal.SIGKILL): 0, ("child", signal.SIGSEGV): 0}.get((whom, number), 255)
    if whom == "helper":
        left = [f for f in left if f != words[-1]]
    fine = p.returncode == want and not alive and not left
    bad += not fine
    print("ok  " if fine else "BAD ", signal.Signals(number).name, "to the", "group" if group else whom, f"after {wait} s: status {p.returncode}, ended in {t * 1000:.0f} ms, left {left[:3]}, alive {alive} |", err.strip().split("\n")[-1][:110])
    subprocess.run(["rm", "-r", d])


for w in (0.02, 0.2, 0.6):
    for n in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        one(n, w, "parent")
    one(signal.SIGINT, w, "parent", group=True)
    one(signal.SIGKILL, w, "child")
    one(signal.SIGSEGV, w, "child")
    one(signal.SIGKILL, w, "parent")
# Killed without a word together, as by a system that is out of memory; and the helper alone, which must not matter.
for w in (0.05, 0.5):
    one(signal.SIGKILL, w, "parent", group=True)
one(signal.SIGKILL, 0.1, "helper", words=("-t", "1", "-vf", "fps=5,scale=160:-1", "o.gif"))
one(signal.SIGINT, 0.3, "parent", words=("-vf", "fps=10,scale=640:-1", "o.gif"))
print(f"{bad} wrong")
