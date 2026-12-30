#!/usr/bin/env python3
"""Sound against picture over a long time: several recorders at once on one screen of 1280x720 with the test picture and beeps.

    . ./env.sh; start_sound; python3 together.py BBCAPTURE FFMPEG OUT.json [--minutes 30]

"right clock" is bbcapture as it is. "wrong clock" is bbcapture with BBCAPTURE_TEST_RATE=48005: it gets 48005 samples a second from the server and believes that they
are 48000, as with a sound device whose clock is 104 parts in a million too fast; uncorrected that is 187 ms in 30 minutes. "ffmpeg" is the usual x11grab and pulse, and
"ffmpeg, wrong clock" asks its server for 48005 as well and calls it 48000 with asetrate.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
a = argparse.ArgumentParser()
a.add_argument("tool")
a.add_argument("ffmpeg")
a.add_argument("out")
a.add_argument("--minutes", type=float, default=30)
a.add_argument("--bin", default=os.path.expanduser("~/work/bin"))
a.add_argument("--work", default=os.path.expanduser("~/work/out"))
o = a.parse_args()
seconds = str(int(o.minutes * 60))
x = subprocess.Popen(["Xvfb", ":79", "-screen", "0", "1280x720x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL)
time.sleep(1)
env = dict(os.environ, DISPLAY=":79")
source = subprocess.Popen([o.bin + "/screen", "1280", "720", "60", str(int(seconds) + 5)], env=env, stdout=subprocess.PIPE, text=True)
beep = subprocess.Popen([o.bin + "/beep", "bbtest", str(int(seconds) + 5)], env=env)
time.sleep(2)
own = [o.tool, "screen", "--fps", "60", "--with-sound", "--sound-device", "bbtest.monitor", "--time", seconds, "-o"]
ff = lambda rate, *more: [o.ffmpeg, "-v", "error", "-nostdin", "-thread_queue_size", "512", "-f", "x11grab", "-framerate", "60", "-video_size", "1280x720", "-i", ":79", "-thread_queue_size", "512", "-f", "pulse", "-sample_rate", rate, "-i", "bbtest.monitor",
                          "-c:v", "libx264", "-preset", "ultrafast", "-qp", "26", "-pix_fmt", "nv12", "-sws_flags", "fast_bilinear", *more, "-c:a", "aac", "-b:a", "128k", "-t", seconds, "-y"]
runs = {"right clock": (own, env), "wrong clock": (own, dict(env, BBCAPTURE_TEST_RATE="48005")), "ffmpeg": (ff("48000"), env), "ffmpeg, wrong clock": (ff("48005", "-af", "asetrate=48000"), env)}
ps = {}
for name, (c, e) in runs.items():
    path = f"{o.work}/together-{name.replace(' ', '_').replace(',', '')}.mp4"
    ps[name] = (subprocess.Popen(c + [path], env=e, stderr=subprocess.PIPE, text=True), path)
all_ = {}
for name, (p, path) in ps.items():
    said = p.stderr.read()
    p.wait()
    all_[name] = {"status": p.returncode, "said": said.strip()[-400:], "path": path}
shown = source.communicate()[0]
beep.wait()
x.kill()
for name, r in all_.items():
    c = subprocess.run([sys.executable, HERE + "/count.py", r["path"], "--sound", "--start", shown.split()[1]], capture_output=True, text=True)
    r["count"] = json.loads(c.stdout) if c.stdout.strip() else c.stderr[-300:]
    r["shown"] = shown.strip()
    print(json.dumps({name: r}), flush=True)
    if os.path.exists(r["path"]):
        os.remove(r["path"])
json.dump(all_, open(o.out, "w"), indent=1)
