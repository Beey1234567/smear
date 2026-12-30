#!/usr/bin/env python3
"""The kernels of bbnvidia against ffmpeg's filters, without decoder and encoder. compute.sh starts this.

Raw pictures go from a file in memory to a new file in memory, on both sides the same ones, so copies to and from the card count on both.
Steps: facts; the kernels against exact arithmetic (a wrong picture ends the run); our time on the card alone; for each job a search for the
fastest correct ffmpeg command and for our number of lanes, on pictures of one clip; then 10 runs each in turns after a warm-up, on
pictures of that clip and of another one. What a start of each side costs is measured, and the ratio is given with and without it.

The files are anonymous memory (memfd), because /dev/shm is often tiny in a container. --dry-run is for a machine without a card: tiny
pictures, and the times mean nothing.
"""
import argparse
import json
import os
import platform
import re
import signal
import statistics
import subprocess
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FF, TOOL = os.path.join(HERE, "bin/ffmpeg"), os.path.join(HERE, "bbnvidia")
RUNS = 10
QUIET = [FF, "-hide_banner", "-v", "error", "-nostdin", "-y"]
CL = ["-init_hw_device", "opencl=cl", "-filter_hw_device", "cl"]


# A command: its name, options in front of the input, filters, and whether it uses the card. Those on the processor alone already use all
# cores and are far slower, so they are timed with a few pictures first and never split over processes.

def denoise(p, r):
    o = "s=4:p=%d:r=%d" % (p, r)
    return [("nlmeans_opencl", CL, "hwupload,nlmeans_opencl=%s,hwdownload,format=yuv420p" % o, True),
            ("nlmeans on all cores", [], "nlmeans=%s" % o, False)]


# ffmpeg's OpenCL filter counts light from 100 cd/m2, ours from 203, so its curves give a brighter or flatter picture. This one comes nearest to
# ours and within the limit; with hable or mobius the filter does the same work for a picture that the limit would refuse.
CURVE = "tonemap=gamma:param=3:"

def tone(w, h):
    size = "%d:%d" % (w, h)
    tags = "setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc:range=tv,"
    cl = "hwupload,tonemap_opencl=%sdesat=0:peak=10:t=bt709:m=bt709:p=bt709:r=tv:format=nv12,hwdownload,format=nv12" % CURVE
    out = []
    for how in ("lanczos", "bilinear"):
        out.append(("scale_cuda %s, tonemap_opencl" % how, CL, tags + "hwupload_cuda,scale_cuda=%s:interp_algo=%s,hwdownload,format=p010le,%s" % (size, how, cl), True))
    for how in ("lanczos", "bilinear", "area"):
        out.append(("scale %s on the processor, tonemap_opencl" % how, CL, tags + "scale=%s:flags=%s,format=p010le,%s" % (size, how, cl), True))
    out.append(("zscale lanczos on all cores, tonemap_opencl", CL, tags + "format=yuv420p10le,zscale=%s:f=lanczos,format=p010le,%s" % (size, cl), True))
    out.append(("tonemap_opencl, scale bilinear on the processor", CL, tags + cl + ",scale=%s:flags=bilinear,format=nv12" % size, True))
    out.append(("tonemap_opencl, scale_cuda lanczos", CL, tags + cl + ",hwupload_cuda,scale_cuda=%s:interp_algo=lanczos,hwdownload,format=nv12" % size, True))
    out.append(("scale with tone mapping on the processor", [], tags + "scale=%s:flags=bilinear:out_color_matrix=bt709:out_primaries=bt709:out_transfer=bt709:out_range=tv,format=nv12" % size, False))
    out.append(("zscale and tonemap on all cores", [], tags + "format=yuv420p10le,zscale=%s:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0:peak=4.93,zscale=t=bt709:m=bt709:r=tv,format=nv12" % size, False))
    return out


def jobs(dry):
    small, large = ((320, 184), (640, 368)) if dry else ((1920, 1080), (3840, 2160))
    return [
        {"name": "denoise light", "ours": ["denoise", "--strength", "4", "--patch", "5", "--range", "9"], "rivals": denoise(5, 9), "clips": ("ride", "dancers"), "in": small, "out": small, "from": "yuv420p", "to": "yuv420p", "least": 28, "kernels": "p=5 r=9"},
        {"name": "hdr to sdr", "ours": ["sdr", "--size", "%dx%d" % small, "--peak", "1000"], "rivals": tone(*small), "clips": ("coaster", "driving"), "in": large, "out": small, "from": "p010le", "to": "nv12", "least": 18, "kernels": "sdr"},
        {"name": "denoise strong", "ours": ["denoise", "--strength", "4", "--patch", "7", "--range", "15"], "rivals": denoise(7, 15), "clips": ("ride", "dancers"), "in": small, "out": small, "from": "yuv420p", "to": "yuv420p", "least": 28, "kernels": "p=7 r=15"},
    ]


def bytes_of(size, form):
    return size[0] * size[1] * 3 * (2 if form == "p010le" else 1) // 2


class Memory:
    """A file in memory that other programs open by its name. Where a container forbids that, a file in `folder`, gone when it is closed."""
    folder, count = None, 0

    def __init__(self):
        if Memory.folder:
            Memory.count += 1
            self.path = os.path.join(Memory.folder, "bbn-%d-%d" % (os.getpid(), Memory.count))
            self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        else:
            self.fd = os.memfd_create("pictures")
            self.path = "/proc/%d/fd/%d" % (os.getpid(), self.fd)

    def size(self):
        return os.fstat(self.fd).st_size

    def close(self):
        os.close(self.fd)
        if Memory.folder:
            os.remove(self.path)


class Stop(Exception):
    pass


class Race:
    def __init__(self, deadline, dry, only):
        self.deadline, self.dry, self.only, self.started = deadline, dry, only, time.time()
        self.lines = []
        self.result = {"kit": "compute 2", "mode": "check" if only else "race", "dry_run": dry, "note": "filters alone, raw pictures in memory; this is not the whole job from file to file", "jobs": {}, "problems": []}

    def left(self):
        return self.deadline - time.time()

    def say(self, text):
        self.lines.append("[%4d s] %s" % (time.time() - self.started, text))
        print(self.lines[-1], flush=True)

    def problem(self, text):
        self.result["problems"].append(text)
        self.say("PROBLEM " + text)

    def save(self):
        self.result["seconds"] = round(time.time() - self.started, 1)
        for name, text in (("results.json", json.dumps(self.result, indent=1)), ("results.txt", "\n".join(self.lines) + "\n")):
            with open(os.path.join(HERE, name + ".part"), "w") as f:
                f.write(text)
            os.replace(os.path.join(HERE, name + ".part"), os.path.join(HERE, name))

    def output(self, command, limit=60):
        try:
            r = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=max(3, min(limit, self.left())), stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "took longer than %d s" % limit
        except OSError as e:
            return -1, "", str(e)

    def together(self, commands, limit):
        """Runs commands at the same time: wall time, processor time and memory of all together, and what went wrong."""
        limit = max(3, min(limit, self.left()))
        late, running = [], []
        logs = [os.memfd_create("log") for _ in commands]
        start = time.perf_counter()
        for c, log in zip(commands, logs):
            running.append(subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True))

        def expire(*_):
            late.append(1)
            for p in running:
                if p.returncode is None:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        signal.signal(signal.SIGALRM, expire)
        signal.setitimer(signal.ITIMER_REAL, limit)
        cpu, memory, wrong = 0.0, 0, None
        for p, log in zip(running, logs):
            _, status, use = os.wait4(p.pid, 0)
            p.returncode = os.waitstatus_to_exitcode(status)
            cpu += use.ru_utime + use.ru_stime
            memory += use.ru_maxrss // 1024
            if p.returncode and not wrong:
                text = os.pread(log, 1500, 0).decode(errors="replace").strip()
                wrong = "broken off after %.0f s" % limit if late else (text or "exit status %d" % p.returncode)
        wall = time.perf_counter() - start
        signal.setitimer(signal.ITIMER_REAL, 0)
        for log in logs:
            os.close(log)
        return {"wall": wall, "cpu": cpu, "memory_mb": memory, "wrong": wrong}

    # ---- One run of each side. The result of the run before is gone when these start.

    def finish(self, r, job, outs, pictures):
        """Checks the size of the results and keeps them for a look."""
        made = sum(o.size() for o in outs)
        if not r["wrong"] and made != pictures * bytes_of(job["out"], job["to"]):
            r["wrong"] = "%d bytes instead of %d" % (made, pictures * bytes_of(job["out"], job["to"]))
        r["out"] = outs
        return r

    def ours(self, job, source, count, turns, lanes, limit=120):
        out = Memory()
        r = self.together([[TOOL] + job["ours"] + ["--raw", "%dx%d" % job["in"], "--repeat", str(turns), "--lanes", str(lanes), source.path, out.path]], limit)
        return self.finish(r, job, [out], count * turns)

    def rival(self, job, command, source, count, turns, parts, limit=120):
        """One ffmpeg, or several that share the turns. The pieces are not joined, which is in ffmpeg's favour."""
        _, before, filters, _ = command
        outs = [Memory() for _ in range(parts)]
        commands = []
        for o in outs:
            commands.append(QUIET + before + ["-stream_loop", str(turns // parts - 1), "-f", "rawvideo", "-pixel_format", job["from"], "-video_size", "%dx%d" % job["in"], "-framerate", "60", "-i", source.path,
                                              "-vf", filters, "-fps_mode", "passthrough", "-pix_fmt", job["to"], "-f", "rawvideo", o.path])
        return self.finish(self.together(commands, limit), job, outs, count * turns)

    def drop(self, r):
        for o in r.pop("out"):
            o.close()

    def alike(self, job, a, b, count):
        raw = lambda m: ["-f", "rawvideo", "-pixel_format", job["to"], "-video_size", "%dx%d" % job["out"], "-framerate", "60", "-i", m.path]
        _, _, err = self.output([FF, "-hide_banner", "-nostdin"] + raw(a) + raw(b) + ["-lavfi", "[0:v]format=yuv420p[a];[1:v]format=yuv420p[b];[a][b]psnr=shortest=1", "-frames:v", str(count), "-f", "null", "-"])
        m = re.search(r"PSNR y:(\S+) u:(\S+) v:(\S+) average:(\S+)", err)
        return dict(zip(("y", "u", "v", "average"), map(float, m.groups()))) if m else None

    # ---- Steps

    def facts(self):
        f = {"system": platform.platform(), "python": platform.python_version(), "processors": len(os.sched_getaffinity(0)), "date": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}
        with open("/proc/cpuinfo") as c:
            f["processor"] = next((l.split(":")[1].strip() for l in c if l.startswith("model name")), "?")
        with open("/proc/meminfo") as c:
            memory = {l.split(":")[0]: int(l.split()[1]) // 1024 for l in c}
        self.room = memory["MemAvailable"]
        for path, used in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"), ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
            try:
                with open(path) as a, open(used) as b:
                    self.room = min(self.room, (int(a.read()) - int(b.read())) // 1048576)
            except (OSError, ValueError):
                pass
        try:
            with open("/sys/fs/cgroup/cpu.max") as c:
                f["processor share"] = c.read().strip()
        except OSError:
            pass
        f["memory_mb"], f["memory_free_mb"] = memory["MemTotal"], self.room
        f["ffmpeg"] = self.output([FF, "-version"])[1].split("\n")[0]
        f["nvidia_smi"] = self.output(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,power.limit,clocks.max.sm,pcie.link.gen.max,pcie.link.width.current", "--format=csv,noheader"])[1].strip()
        code, out, err = self.output([TOOL, "card"])
        f["card"] = (out + err).strip()
        _, _, err = self.output([FF, "-hide_banner", "-v", "verbose", "-init_hw_device", "opencl=cl", "-f", "lavfi", "-i", "nullsrc", "-frames:v", "1", "-f", "null", "-"])
        m = re.search(r"OpenCL @ \S+\] \d+\.\d+: (.*)", err)
        f["opencl"] = m[1] if m else "none"
        for k, v in f.items():
            self.say("%s: %s" % (k, str(v).replace("\n", "; ")))
        self.result["facts"] = f
        if code:
            raise Stop(3, f["card"])
        if not self.dry and m and "nvidia" not in m[1].lower():
            raise Stop(3, "ffmpeg's OpenCL would run on '%s' and not on the card" % m[1])
        if not m:
            self.problem("OpenCL does not work here, so ffmpeg has the processor only")

    def kernels_right(self):
        """All cases of the tool's check. After some faults only a new process can use the card again (status 5), so it goes on in one."""
        first, texts, good = 1, [], True
        for _ in range(100):
            start = time.perf_counter()
            code, out, err = self.output([TOOL, "check", "--from", str(first)], 180)
            text = (out + err).strip()
            texts.append({"from": first, "status": code, "text": text, "seconds": round(time.perf_counter() - start, 1)})
            for l in text.split("\n"):
                self.say(l)
            good = good and code == 0
            more = re.search(r"go on with: check --from (\d+)", out)
            if code != 5 or not more or int(more[1]) <= first or self.left() < 20:
                break
            first = int(more[1])
        self.result["check"] = texts
        cases = re.findall(r"^(\d+)/(\d+) (.*?): (.*)$", "\n".join(t["text"] for t in texts), re.M)
        bad = [c for c in cases if "WRONG" in c[3] or "STOPPED" in c[3]]
        whole = int(cases[0][1]) if cases else 0
        self.result["check summary"] = {"cases": whole, "seen": len(cases), "bad": ["%s %s: %s" % (c[0], c[2], c[3]) for c in bad]}
        self.say("CHECK: %d of %d cases seen, %d bad" % (len(cases), whole, len(bad)))
        return good and len(cases) == whole > 0

    def rehearse(self):
        """Every command of the race once with a few pictures: does it run here, and is its picture right? No times."""
        found = self.result["rehearsal"] = {}
        for job in jobs(self.dry):
            source, own = None, None
            try:
                source, n = self.pictures(job, job["clips"], 2)
                own = self.ours(job, source, n, 1, 2, 60)
                found["%s: bbnvidia --raw" % job["name"]] = own["wrong"] or "runs"
                self.say("rehearsal: %s: bbnvidia --raw: %s" % (job["name"], own["wrong"] or "runs"))
                for c in job["rivals"]:
                    r = self.rival(job, c, source, n, 1, 1, 40)
                    q = None if r["wrong"] or own["wrong"] else self.alike(job, own["out"][0], r["out"][0], n)
                    self.drop(r)
                    said = "no (%s)" % r["wrong"].split("\n")[0][:300] if r["wrong"] else "runs"
                    if q:
                        low = min(q["y"], q["u"], q["v"])
                        said += ", PSNR against ours %.1f, %.1f, %.1f dB%s" % (q["y"], q["u"], q["v"], "" if low >= job["least"] else ": BELOW THE LIMIT of %d" % job["least"])
                    found["%s: %s" % (job["name"], c[0])] = said if not r["wrong"] else "no: " + r["wrong"]
                    self.say("rehearsal: %s: %s: %s" % (job["name"], c[0], said))
            except (RuntimeError, OSError, ValueError) as x:
                self.problem("rehearsal, %s: %s" % (job["name"], x))
            finally:
                if own:
                    self.drop(own)
                if source:
                    source.close()

    def only_checks(self):
        """The mode `check`: as much as one short run can say. A bad result does not keep the other parts from running."""
        good = self.kernels_right()
        self.save()
        try:
            self.places()
            self.rehearse()
        except Stop as x:
            self.problem(x.args[1])
        self.save()
        # Last, because it spoils the card for its process: does a failed check of Blood's look like the stop of the first run on a card?
        code, out, err = self.output([TOOL, "check", "--fault", "1"], 40)
        text = (out + err).strip()
        self.result["fault on purpose"] = {"status": code, "text": text}
        self.say("%s" % text if text else "a fault on purpose: the process ended with status %s" % code)
        if not good:
            raise Stop(4, "the kernels do not give the right pictures in all cases")
        self.say("CHECKS DONE: all kernels right")

    def check(self):
        if not self.kernels_right():
            raise Stop(4, "the kernels do not give the right pictures on this card; no times are taken")
        self.kernels = {}
        if self.dry:
            return  # the pictures of `time` are too large without a card
        code, out, err = self.output([TOOL, "time", "--rounds", "100"], 60)
        self.result["on the card alone"] = (out + err).strip()
        for l in (out + err).strip().split("\n"):
            self.say("our kernels on the card alone, no copies, best of 5 series: " + l)
            m = re.match(r"(.*): (\S+) ms", l)
            if m:
                self.kernels[m[1]] = float(m[2])

    def places(self):
        """Finds where pictures can lie so that both programs can open them, with a tiny picture through each."""
        tried = []
        for folder in (None, "/dev/shm", HERE):
            if folder:
                s = os.statvfs(folder) if os.path.isdir(folder) else None
                if not s or s.f_bavail * s.f_frsize < 8 << 30:
                    tried.append("%s: less than 8 GB free" % folder)
                    continue
            Memory.folder = folder
            a, b, c = Memory(), Memory(), Memory()
            os.write(a.fd, bytes(range(256)) * 18)
            first = self.output([TOOL, "denoise", "--raw", "64x48", "--patch", "3", "--range", "3", a.path, b.path])
            second = self.output(QUIET + ["-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", "64x48", "-i", a.path, "-f", "rawvideo", c.path])
            good = b.size() == c.size() == 4608
            for m in (a, b, c):
                m.close()
            if good:
                where = "anonymous memory" if not folder else folder
                self.result["pictures lie in"] = where
                self.say("pictures lie in %s%s" % (where, "" if folder != HERE else ", which may be a disk: reading comes from the system's cache, writing may be slowed down"))
                return
            tried.append("%s: %s" % (folder or "anonymous memory", (first[2] + second[2]).strip()[:300]))
        raise Stop(3, "there is no place for the pictures: " + "; ".join(tried))

    def pictures(self, job, clips, each):
        """Raw pictures: the first `each` of every clip, one behind the other."""
        memory = Memory()
        inputs, chain = [], ""
        for i, c in enumerate(clips):
            inputs += ["-i", os.path.join(HERE, "clips", c + ".mp4")]
            chain += "[%d:v]trim=end_frame=%d,setpts=N/60/TB,format=%s[v%d];" % (i, each, job["from"], i)
        code, _, err = self.output(QUIET + inputs + ["-filter_complex", chain + "".join("[v%d]" % i for i in range(len(clips))) + "concat=n=%d" % len(clips), "-fps_mode", "passthrough", "-pix_fmt", job["from"], "-f", "rawvideo", memory.path], 90)
        n = memory.size() // bytes_of(job["in"], job["from"])
        if code or n != each * len(clips) or memory.size() % bytes_of(job["in"], job["from"]):
            memory.close()
            raise RuntimeError("the pictures cannot be prepared: %s" % (err.strip() or "%d instead of %d" % (n, each * len(clips))))
        return memory, n

    def tune(self, job, e):
        """The fastest correct ffmpeg command and our best number of lanes, by time per picture. Few pictures, so a start weighs more here."""
        source, n = self.pictures(job, job["clips"][:1], 8 if self.dry else 60 if job["from"] == "yuv420p" else 30)
        few, k = self.pictures(job, job["clips"][:1], 4 if self.dry else 8)
        own = None
        try:
            own = self.ours(job, source, n, 1, 4)
            if own["wrong"]:
                raise RuntimeError("bbnvidia: " + own["wrong"])
            found = []

            def attempt(c, parts, enough=True):
                best = min((x[0] for x in found), default=None)
                pics = n if enough else k
                turns = 2 if enough and parts == 1 and not self.dry else parts
                r = self.rival(job, c, source if enough else few, pics, turns, parts, 45 if best is None else 4 + 3 * best * pics * turns)
                name = c[0] + (", %d processes" % parts if parts > 1 else "")
                if not r["wrong"] and parts == 1:
                    q = self.alike(job, own["out"][0], r["out"][0], min(pics, 30))
                    if not q or min(q["y"], q["u"], q["v"]) < job["least"]:
                        r["wrong"] = "wrong picture: PSNR against ours %s" % q
                self.drop(r)
                each = r["wall"] / (pics * turns)
                e["search"][name] = {"pictures": pics * turns, "seconds": r["wall"], "wrong": r["wrong"]}
                self.say("%s: %s: %s" % (job["name"], name, "no (%s)" % r["wrong"].split("\n")[0][:200] if r["wrong"] else "%.1f pictures/s over %d pictures" % (1 / each, pics * turns)))
                if not r["wrong"]:
                    found.append((each, c, parts))

            for c in job["rivals"]:
                # The processor alone is slow: a few pictures say how slow. If it comes close it gets a full turn.
                attempt(c, 1, c[3])
                if not c[3] and found and found[-1][1] is c and found[-1][0] < 1.5 * min(x[0] for x in found):
                    found.pop()
                    attempt(c, 1)
            if not found:
                raise RuntimeError("no ffmpeg command works")
            found.sort(key=lambda x: x[0])
            for _, c, _ in found[:2]:
                for parts in (2,) if self.dry else (2, 4):
                    if c[3]:
                        attempt(c, parts)
            found.sort(key=lambda x: x[0])
            _, c, parts = found[0]
            if CURVE in c[2]:
                turns = parts * (1 if self.dry else 2)
                r = self.rival(job, (c[0], c[1], c[2].replace(CURVE, "tonemap=hable:"), c[3]), source, n, turns, parts, 60)
                self.drop(r)
                e["the same with hable, for its time only"] = {"pictures": n * turns, "seconds": r["wall"], "wrong": r["wrong"]}
                self.say("%s: the same with the curve hable, for its time only: %s" % (job["name"], "no" if r["wrong"] else "%.1f pictures/s" % (n * turns / r["wall"])))
            mine = []
            for lanes in (1, 4) if self.dry else (1, 2, 3, 4, 6, 8):
                turns = 1 if self.dry else 5
                r = self.ours(job, source, n, turns, lanes)
                self.drop(r)
                e["search"]["bbnvidia, %d lanes" % lanes] = {"pictures": n * turns, "seconds": r["wall"], "wrong": r["wrong"]}
                self.say("%s: bbnvidia, %d lanes: %s" % (job["name"], lanes, "FAILED: " + r["wrong"] if r["wrong"] else "%.1f pictures/s over %d pictures" % (n * turns / r["wall"], n * turns)))
                if not r["wrong"]:
                    mine.append((r["wall"] / (n * turns), lanes))
            if not mine:
                raise RuntimeError("bbnvidia does not work")
            return found[0], min(mine)
        finally:
            source.close()
            few.close()
            if own:
                self.drop(own)

    def race(self, job, rest):
        """`rest` is how many jobs still have to share the time, this one included."""
        e = self.result["jobs"][job["name"]] = {"search": {}}
        (theirs, command, parts), (mine, lanes) = self.tune(job, e)
        line = QUIET[1:] + command[1] + ["-f", "rawvideo", "-pixel_format", job["from"], "-video_size", "%dx%d" % job["in"], "-i", "IN", "-vf", "'%s'" % command[2], "-pix_fmt", job["to"], "-f", "rawvideo", "OUT"]
        e.update({"ffmpeg": command[0], "ffmpeg command": " ".join(["ffmpeg"] + line), "ffmpeg processes": parts, "lanes": lanes})
        source, n = self.pictures(job, job["clips"], 4 if self.dry else 30 if job["from"] == "yuv420p" else 24)
        few, k = self.pictures(job, job["clips"][:1], 4)
        kept = {}
        try:
            # Turns: as many as time and memory allow, at most about 15 s for the slower side.
            rounds = 3 if self.dry else RUNS + 1
            share = max(30, (self.left() - 40 * (rest - 1) - 25) / rest - 12)
            seconds = min(15, share / rounds * max(theirs, mine) / (theirs + mine))
            room = max(1, (self.room - source.size() // 1048576 - 3000)) * 1048576 // 2
            turns = min(seconds / (n * max(theirs, mine)), room / (n * bytes_of(job["out"], job["to"])), 1000)
            turns = max(parts, int(turns) // parts * parts) if not self.dry else parts
            total = n * turns
            runs = {"ours": [], "ffmpeg": []}
            go = {"ours": lambda: self.ours(job, source, n, turns, lanes), "ffmpeg": lambda: self.rival(job, command, source, n, turns, parts)}
            for i in range(rounds):
                for side in (("ours", "ffmpeg") if i % 2 else ("ffmpeg", "ours")):
                    r = go[side]()
                    if r["wrong"]:
                        self.drop(r)
                        raise RuntimeError("%s: %s" % (side, r["wrong"]))
                    if side in kept:
                        self.drop(kept.pop(side))
                    if i:
                        runs[side].append({x: r[x] for x in ("wall", "cpu", "memory_mb")})
                    # The last results stay for the look at the pictures; all others go before the next run.
                    if i == rounds - 1:
                        kept[side] = r
                    else:
                        self.drop(r)
                last = sum(r[-1]["wall"] for r in runs.values()) if i else 0
                if i + 1 < rounds and self.left() < 20 + last:
                    raise RuntimeError("the time is up after %d of %d rounds" % (i, rounds - 1))
            q = self.alike(job, kept["ours"]["out"][0], kept["ffmpeg"]["out"][0], n)
            for side in list(kept):
                self.drop(kept.pop(side))
            starts = {"ours": [], "ffmpeg": []}
            for _ in range(3):
                for side in starts:
                    r = self.ours(job, few, k, 1, 1) if side == "ours" else self.rival(job, command, few, k, 1, 1)
                    self.drop(r)
                    if not r["wrong"]:
                        starts[side].append(r["wall"])
        finally:
            source.close()
            few.close()
            for r in kept.values():
                self.drop(r)
        e.update({"pictures": total, "different pictures": n, "rounds": len(runs["ours"]), "runs": runs, "alike": q})
        for side in runs:
            walls = [r["wall"] for r in runs[side]]
            m = statistics.median(walls)
            # A straight line through a run of k and one of all pictures; where it meets zero pictures is what a start costs.
            t = statistics.median(starts[side]) if starts[side] else None
            start = max(0.0, (t * total - m * k) / (total - k)) if t and total > k else None
            e[side] = {"median": m, "least": min(walls), "most": max(walls), "cpu": statistics.median(r["cpu"] for r in runs[side]), "memory_mb": max(r["memory_mb"] for r in runs[side]), "start": start, "ms per picture": 1000 * m / total}
        a, b = e["ours"], e["ffmpeg"]
        e["ratio"] = b["median"] / a["median"]
        if a["start"] is not None and b["start"] is not None and a["start"] < a["median"] / 2 and b["start"] < b["median"] / 2:
            e["ratio without starts"] = (b["median"] - b["start"]) / (a["median"] - a["start"])
        right = bool(q) and min(q["y"], q["u"], q["v"]) >= job["least"]
        e["pictures alike"] = right
        self.say("RESULT %s, %d pictures (%d different): bbnvidia %.3f s (%.3f to %.3f), ffmpeg %.3f s (%.3f to %.3f): %.2f times%s" % (
            job["name"], total, n, a["median"], a["least"], a["most"], b["median"], b["least"], b["most"], e["ratio"], "" if right else "  NOT VALID: the pictures differ"))
        self.say("      per picture %.2f ms and %.2f ms; processor time %.2f s and %.2f s; memory %d MB and %d MB (ours counts the file with the pictures, which it maps)" % (a["ms per picture"], b["ms per picture"], a["cpu"], b["cpu"], a["memory_mb"], b["memory_mb"]))
        self.say("      a start costs %s; ratio without starts %s" % (" and ".join("%.2f s" % x["start"] if x["start"] is not None else "?" for x in (a, b)), "%.2f" % e["ratio without starts"] if "ratio without starts" in e else "?"))
        self.say("      ffmpeg: %s, %d process(es); bbnvidia: %d lane(s); PSNR of the two %s" % (command[0], parts, lanes, "%.1f dB luma, %.1f and %.1f dB chroma" % (q["y"], q["u"], q["v"]) if q else "not measured"))
        alone = [v for name, v in self.kernels.items() if job["kernels"] in name]
        if alone:
            e["kernels alone, ms"] = alone[0]
            self.say("      our kernels on the card alone: %.2f ms per picture" % alone[0])

    def run(self):
        status = 0
        try:
            if not os.access(FF, os.X_OK):
                # Python unpacks it: xz is not everywhere.
                os.makedirs(os.path.dirname(FF), exist_ok=True)
                with tarfile.open(os.path.join(HERE, "ffmpeg.tar.xz")) as t:
                    member = next(m for m in t if m.name.endswith("/bin/ffmpeg"))
                    with t.extractfile(member) as a, open(FF, "wb") as b:
                        while piece := a.read(1 << 20):
                            b.write(piece)
                os.chmod(FF, 0o755)
            self.facts()
            self.save()
            if self.only:
                self.only_checks()
            else:
                self.check()
                self.save()
                self.places()
            todo = [] if self.only else jobs(self.dry)
            for i, job in enumerate(todo):
                try:
                    if self.left() < 45:
                        raise RuntimeError("left out, the time is up")
                    self.race(job, len(todo) - i)
                except (RuntimeError, OSError, ValueError, KeyError) as x:
                    self.problem("%s: %s" % (job["name"], x))
                self.save()
            self.result["finished"] = True
            self.say("done%s" % (" (a dry run: the times mean nothing)" if self.dry and not self.only else ""))
        except Stop as x:
            status, why = x.args
            self.result["stopped"] = why
            self.say("STOPPED: " + why)
        except (OSError, tarfile.TarError, StopIteration, EOFError) as x:
            status = 3
            self.result["stopped"] = str(x)
            self.say("STOPPED: %s" % x)
        self.save()
        print("BEGIN RESULTS")
        print("\n".join(self.lines))
        print(json.dumps(self.result, separators=(",", ":")))
        print("END RESULTS", flush=True)
        sys.exit(status)


a = argparse.ArgumentParser()
a.add_argument("--deadline", type=float, default=time.time() + 14 * 60)
a.add_argument("--dry-run", action="store_true")
a.add_argument("--check-only", action="store_true")
o = a.parse_args()
Race(o.deadline, o.dry_run, o.check_only).run()
