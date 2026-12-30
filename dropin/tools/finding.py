#!/usr/bin/env python3
"""Which ffmpeg is found, and that smear never calls itself in a circle: finding.py SMEAR"""
import os, shutil, subprocess, sys, tempfile

tool = os.path.abspath(sys.argv[1])
if "smear" not in tool:
    sys.exit("the program has to be called smear: scripts are known by that word")
bad = 0


def check(name, build, status, text, var=None, start=None):
    global bad
    d = tempfile.mkdtemp()
    dirs = [os.path.join(d, x) for x in ("a", "b", "c")]
    for x in dirs:
        os.mkdir(x)
    build(*dirs)
    env = {"PATH": ":".join(dirs + ["/usr/sbin"]), "SMEAR_SAY": "1", "HOME": d}
    if var:
        env["SMEAR_FFMPEG"] = var(d)
    try:
        r = subprocess.run([start(d) if start else tool, "-version"], env=env, capture_output=True, text=True, timeout=10)
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        out, code = "never ends", "timeout"
    fine = code == status and text in out
    bad += not fine
    print("ok  " if fine else "BAD ", name, "->", code, out.strip().replace("\n", " / ").replace(d, "")[:170])
    shutil.rmtree(d)


def script(path, text):
    open(path, "w").write(text)
    os.chmod(path, 0o755)


real = "#!/bin/sh\necho the real one \"$0\" \"$@\"\nexit 7\n"
R = "the real one"
check("one in the path", lambda a, b, c: script(b + "/ffmpeg", real), 7, R)
check("called through a link named ffmpeg", lambda a, b, c: (os.symlink(tool, a + "/ffmpeg"), script(b + "/ffmpeg", real)), 7, R, start=lambda d: d + "/a/ffmpeg")
check("a copy of it named ffmpeg", lambda a, b, c: (shutil.copy(tool, a + "/ffmpeg"), script(c + "/ffmpeg", real)), 7, R)
check("two copies that could call each other", lambda a, b, c: (shutil.copy(tool, a + "/ffmpeg"), shutil.copy(tool, b + "/ffmpeg"), script(c + "/ffmpeg", real)), 7, R, start=lambda d: d + "/a/ffmpeg")
check("two copies and nothing else", lambda a, b, c: (shutil.copy(tool, a + "/ffmpeg"), shutil.copy(tool, b + "/ffmpeg")), 127, "there is none in the path", start=lambda d: d + "/a/ffmpeg")
check("a script that calls smear", lambda a, b, c: (script(a + "/ffmpeg", f"#!/bin/sh\nexec {tool} \"$@\"\n"), script(b + "/ffmpeg", real)), 7, R)
check("a hard link", lambda a, b, c: (shutil.copy(tool, a + "/x"), os.link(a + "/x", b + "/ffmpeg"), script(c + "/ffmpeg", real)), 7, R, start=lambda d: d + "/a/x")
check("a folder and a file that cannot be run", lambda a, b, c: (os.mkdir(a + "/ffmpeg"), open(b + "/ffmpeg", "w").write("x"), script(c + "/ffmpeg", real)), 7, R)
check("a link that leads nowhere", lambda a, b, c: (os.symlink("/nowhere", a + "/ffmpeg"), script(b + "/ffmpeg", real)), 7, R)
check("none", lambda a, b, c: None, 127, "there is none in the path")
check("named by the variable", lambda a, b, c: (script(a + "/ffmpeg", "#!/bin/sh\necho wrong\n"), script(b + "/other", real)), 7, R, var=lambda d: d + "/b/other")
check("the variable names itself", lambda a, b, c: script(a + "/ffmpeg", real), 127, "is this program itself", var=lambda d: tool)
check("the variable names nothing", lambda a, b, c: script(a + "/ffmpeg", real), 127, "cannot be run", var=lambda d: "/nowhere")
print(f"{bad} wrong")
sys.exit(bad > 0)
