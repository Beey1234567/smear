#!/usr/bin/env python3
"""Checks and times bbnvidia against the best ffmpeg commands on one card. run.sh prepares the machine and starts this.

    python3 -I kit.py [--deadline UNIX_TIME] [--check-only] [--dry-run]

Steps: facts about the machine; the kernels against exact arithmetic; the limits of decoder and encoder alone; for each job a search for the
fastest correct ffmpeg command and for the best number of parts on both sides, on one clip, and at once the final numbers for that clip,
10 runs each in turns after a warm-up; then the other clips; damaged files; and what ffmpeg's frame rate filter can do. After every job
the files are written again, and what is new is printed between BEGIN PART and END PART; everything between BEGIN RESULTS and END RESULTS
comes at the end.

--check-only runs the kernels' check, a fault on purpose, and every command of both sides once on a short clip, and takes no times.

Clips and results are in memory (/dev/shm). Every run writes a new file; the old one is removed first. --dry-run is for a machine without
a card: ffmpeg gets commands for the processor, the clips are tiny, and the numbers mean nothing.
"""
import argparse
import json
import os
import platform
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
def work_place():
    """A folder in memory; next to the kit if /dev/shm has less than 3 GB."""
    if os.path.isdir("/dev/shm"):
        # What a run left behind that was killed.
        for f in os.listdir("/dev/shm"):
            m = re.fullmatch(r"bbnvidia-kit-(\d+)", f)
            if m and not os.path.exists("/proc/" + m[1]):
                shutil.rmtree(os.path.join("/dev/shm", f), ignore_errors=True)
        s = os.statvfs("/dev/shm")
        if s.f_bavail * s.f_frsize > 3 << 30:
            return "/dev/shm/bbnvidia-kit-%d" % os.getpid()
    return os.path.join(HERE, "work")


WORK = work_place()
FF, PROBE, TOOL = (os.path.join(HERE, p) for p in ("bin/ffmpeg", "bin/ffprobe", "bbnvidia"))
PASS, STOP = 1.3, 1.05
RUNS = 10

QUIET = [FF, "-hide_banner", "-v", "error", "-nostdin", "-y"]
# The same encoder settings on both sides: H.264 High, preset p4 for quality, 8 Mbit/s, a key frame every 60, two B-frames.
NVENC = ["-c:v", "h264_nvenc", "-preset", "p4", "-tune", "hq", "-profile:v", "high", "-rc", "vbr", "-b:v", "8M", "-maxrate", "16M", "-bufsize", "16M", "-g", "60", "-bf", "2"]
VKENC = ["-c:v", "h264_vulkan", "-b:v", "8M", "-maxrate", "16M", "-g", "60", "-bf", "2"]
# The decoder of the card can also resize while it hands a picture out.
SMALL = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-c:v", "hevc_cuvid", "-resize", "1920x1080"]
CUDA = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
VULKAN = ["-init_hw_device", "vulkan=vk", "-filter_hw_device", "vk", "-hwaccel", "vulkan", "-hwaccel_device", "vk", "-hwaccel_output_format", "vulkan"]
BOTH = ["-init_hw_device", "cuda=cu", "-init_hw_device", "vulkan=vk@cu", "-filter_hw_device", "vk", "-hwaccel", "cuda", "-hwaccel_device", "cu", "-hwaccel_output_format", "cuda"]
# The same with the devices opened the other way round, as ffmpeg's documentation of libplacebo shows it.
# CUDA can only take over Vulkan pictures whose planes are images of their own, which has to be asked for here.
TURNED = ["-init_hw_device", "vulkan=vk,disable_multiplane=1", "-init_hw_device", "cuda=cu@vk", "-filter_hw_device", "cu", "-hwaccel", "cuda", "-hwaccel_device", "cu", "-hwaccel_output_format", "cuda"]
SOFT = ["-init_hw_device", "vulkan=vk", "-filter_hw_device", "vk"]
OPENCL = ["-init_hw_device", "opencl=cl", "-filter_hw_device", "cl"]
SDR = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]


def denoisers(p, r):
    """Commands for non-local means with the same s, p and r: name, options in front of the input, filters, encoder, and variants that are
    only tried if the command is the fastest of all."""
    o = "s=4:p=%d:r=%d" % (p, r)
    def routes(t):
        f = "nlmeans_vulkan=%s:t=%d" % (o, t)
        return [("vulkan decode, nlmeans_vulkan t=%d, vulkan encode" % t, VULKAN, f, VKENC),
                ("vulkan decode, nlmeans_vulkan t=%d, download, nvenc" % t, VULKAN, f + ",hwdownload,format=nv12", NVENC),
                ("cuda decode, to vulkan, nlmeans_vulkan t=%d, to cuda, nvenc" % t, BOTH, "hwupload=derive_device=vulkan," + f + ",hwupload=derive_device=cuda", NVENC),
                ("cuda decode, to vulkan (turned), nlmeans_vulkan t=%d, to cuda, nvenc" % t, TURNED, "hwupload=derive_device=vulkan," + f + ",hwupload=derive_device=cuda", NVENC),
                ("processor decode, nlmeans_vulkan t=%d, download, nvenc" % t, SOFT, "format=yuv420p,hwupload," + f + ",hwdownload,format=yuv420p", NVENC)]
    others = [routes(t) for t in (4, 16, 32)]
    out = [c + ([x[i] + ([],) for x in others],) for i, c in enumerate(routes(8))]
    out.append(("cuda decode, download, nlmeans_opencl, download, nvenc", CUDA + OPENCL, "hwdownload,format=nv12,format=yuv420p,hwupload,nlmeans_opencl=%s,hwdownload,format=yuv420p" % o, NVENC, []))
    out.append(("processor decode, nlmeans_opencl, download, nvenc", OPENCL, "format=yuv420p,hwupload,nlmeans_opencl=%s,hwdownload,format=yuv420p" % o, NVENC, []))
    out.append(("processor decode, nlmeans on all cores, nvenc", [], "nlmeans=%s" % o, NVENC, []))
    return out


def toners():
    place = "libplacebo=w=1920:h=1080:colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv:%s"
    out = []
    for name, o in (("", "tonemapping=bt.2390:peak_detect=0"), (", quick", "tonemapping=bt.2390:peak_detect=0:gamut_mode=clip:downscaler=bilinear:upscaler=bilinear")):
        f = place % o
        out.append(("vulkan decode, libplacebo%s, vulkan encode" % name, VULKAN, f + ":format=nv12", VKENC + SDR))
        out.append(("vulkan decode, libplacebo%s, download, nvenc" % name, VULKAN, f + ":format=nv12,hwdownload,format=nv12", NVENC + SDR))
        out.append(("cuda decode, to vulkan, libplacebo%s, to cuda, nvenc" % name, BOTH, "hwupload=derive_device=vulkan," + f + ":format=nv12,hwupload=derive_device=cuda", NVENC + SDR))
        out.append(("cuda decode, to vulkan (turned), libplacebo%s, to cuda, nvenc" % name, TURNED, "hwupload=derive_device=vulkan," + f + ":inherit_device=1:format=nv12,hwupload=derive_device=cuda", NVENC + SDR))
        out.append(("cuda decode, scale_cuda, to vulkan, libplacebo%s, to cuda, nvenc" % name, BOTH, "scale_cuda=1920:1080:interp_algo=lanczos,hwupload=derive_device=vulkan," + f + ":format=nv12,hwupload=derive_device=cuda", NVENC + SDR))
        out.append(("cuda decode, scale_cuda, download, libplacebo%s, download, nvenc" % name, CUDA + SOFT, "scale_cuda=1920:1080:interp_algo=lanczos,hwdownload,format=p010le,hwupload," + f + ":format=nv12,hwdownload,format=nv12", NVENC + SDR))
    f = place % "tonemapping=bt.2390:peak_detect=0"
    out.append(("cuda decode with resize, download, libplacebo, download, nvenc", SMALL + SOFT, "hwdownload,format=p010le,hwupload," + f + ":format=nv12,hwdownload,format=nv12", NVENC + SDR))
    # The curve that comes nearest to ours: the filter counts light from 100 cd/m2, and with hable or mobius its picture misses the limit below.
    # The last filter states the colours, else the encoder's wish for BT.709 travels back through the chain to scale_cuda, which refuses it.
    cl = "hwdownload,format=p010le,hwupload,tonemap_opencl=tonemap=gamma:param=3:desat=0:peak=10:t=bt709:m=bt709:p=bt709:r=tv:format=nv12,hwdownload,format=nv12,setparams=colorspace=bt709:range=tv"
    out.append(("cuda decode, scale_cuda lanczos, download, tonemap_opencl, download, nvenc", CUDA + OPENCL, "scale_cuda=1920:1080:interp_algo=lanczos," + cl, NVENC + SDR))
    out.append(("cuda decode, scale_cuda bilinear, download, tonemap_opencl, download, nvenc", CUDA + OPENCL, "scale_cuda=1920:1080:interp_algo=bilinear," + cl, NVENC + SDR))
    out.append(("cuda decode with resize, download, tonemap_opencl, download, nvenc", SMALL + OPENCL, cl, NVENC + SDR))
    out.append(("cuda decode with resize, download, zscale and tonemap on all cores, nvenc", SMALL,
                "hwdownload,format=p010le,format=yuv420p10le,zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0:peak=4.93,zscale=t=bt709:m=bt709:r=tv,format=yuv420p", NVENC + SDR))
    return [c + ([],) for c in out]


JOBS = [
    {"name": "denoise light", "ours": ["denoise", "--strength", "4", "--patch", "5", "--range", "9"], "rivals": denoisers(5, 9), "tune": "noisy-ride", "others": ["noisy-tears", "noisy-dancers"], "least": 28, "short": 240},
    {"name": "hdr to sdr", "ours": ["sdr", "--size", "1920x1080"], "rivals": toners(), "tune": "hdr-coaster", "others": ["hdr-driving"], "least": 18, "short": 480},
    {"name": "denoise strong", "ours": ["denoise", "--strength", "4", "--patch", "7", "--range", "15"], "rivals": denoisers(7, 15), "tune": "noisy-ride", "others": ["noisy-dancers"], "least": 28, "short": 120},
]


def dry_jobs():
    """Commands of the same shape for a machine without a card."""
    x264 = ["-c:v", "libx264", "-preset", "ultrafast", "-b:v", "8M"]
    nl = "nlmeans=s=4:p=5:r=9"
    vk = "format=yuv420p,hwupload,nlmeans_vulkan=s=4:p=5:r=9,hwdownload,format=yuv420p"
    tone = "zscale=w=320:h=180:t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0:peak=4.93,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
    return [
        {"name": "denoise light", "ours": ["denoise", "--strength", "4", "--patch", "5", "--range", "9"], "tune": "noisy-a", "others": ["noisy-b"], "least": 28, "short": 60,
         "rivals": [("processor", [], nl, x264, [("processor, a variant", [], nl, x264, [])]), ("vulkan on the processor", SOFT, vk, x264, []), ("a command that fails", CUDA, "scale_cuda=1:1", NVENC, [])]},
        {"name": "hdr to sdr", "ours": ["sdr", "--size", "320x180"], "tune": "hdr-a", "others": [], "least": 18, "short": 100, "rivals": [("processor", [], tone, x264 + SDR, [])]},
    ]


def well_formed(jobs):
    """Every command of every job, variants too, has its five fields. Asked at the start, so that no mistake waits for a paid minute."""
    def look(c):
        return (len(c) == 5 and isinstance(c[0], str) and isinstance(c[2], str) and all(isinstance(x, str) for x in c[1] + c[3]) and all(look(v) for v in c[4]))
    return all(look(c) for j in jobs for c in j["rivals"])


assert well_formed(JOBS) and well_formed(dry_jobs())


class OutOfTime(Exception):
    pass


class Kit:
    def __init__(self, deadline, dry, only):
        self.deadline, self.dry, self.only = deadline, dry, only
        self.printed = 0
        self.started = time.time()
        self.result = {"kit": 2, "mode": "check" if only else "race", "dry_run": dry, "steps": {}, "problems": []}
        self.lines = []

    def left(self):
        return self.deadline - time.time()

    def say(self, text):
        line = "[%4d s] %s" % (time.time() - self.started, text)
        print(line, flush=True)
        self.lines.append(line)

    def problem(self, text):
        self.result["problems"].append(text)
        self.say("PROBLEM " + text)

    def save(self):
        self.result["seconds"] = round(time.time() - self.started, 1)
        with open(os.path.join(HERE, "results.json.part"), "w") as f:
            json.dump(self.result, f, indent=1)
        os.replace(os.path.join(HERE, "results.json.part"), os.path.join(HERE, "results.json"))
        with open(os.path.join(HERE, "results.txt"), "w") as f:
            f.write("\n".join(self.lines) + "\n")

    def part(self, name, what):
        """Prints a result at once in full, so that a machine that gets lost later has given it already."""
        print("BEGIN PART %s\n%s\nEND PART" % (name, json.dumps(what, separators=(",", ":"))), flush=True)

    def finish(self, status):
        """The last words of every run."""
        self.save()
        print("BEGIN RESULTS")
        print("\n".join(self.lines))
        print(json.dumps(self.result, separators=(",", ":")))
        print("END RESULTS", flush=True)
        shutil.rmtree(WORK, ignore_errors=True)
        sys.exit(status)

    def together(self, commands, limit=180):
        """Runs commands at the same time. Returns the wall time, processor time and memory of all, and what went wrong."""
        limit = max(5, min(limit, self.left()))
        start = time.perf_counter()
        running = []
        for i, c in enumerate(commands):
            log = open(os.path.join(WORK, "log-%d" % i), "w+b")
            running.append((subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True), log))
        cpu, memory, wrong, late = 0.0, 0, None, []
        def expire(*_):
            late.append(1)
            for p, _ in running:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        signal.signal(signal.SIGALRM, expire)
        signal.alarm(int(limit) + 1)
        for p, log in running:
            _, status, use = os.wait4(p.pid, 0)
            p.returncode = os.waitstatus_to_exitcode(status)
            cpu += use.ru_utime + use.ru_stime
            memory += use.ru_maxrss // 1024
            if p.returncode and not wrong:
                log.seek(0)
                text = log.read().decode(errors="replace").strip()
                wrong = "took longer than %d s" % limit if late else (text[:1500] or "exit status %d" % p.returncode)
            log.close()
        signal.alarm(0)
        return {"wall": time.perf_counter() - start, "cpu": cpu, "memory_mb": memory, "wrong": wrong}

    def output(self, command, limit=120):
        try:
            r = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=max(5, min(limit, self.left())), stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "took longer than %d s" % limit
        except OSError as e:
            return -1, "", str(e)

    # ---- Clips

    def frames(self, path):
        code, out, _ = self.output([PROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames,width,height,r_frame_rate", "-of", "json", path])
        if code:
            return {"n": -1}
        s = (json.loads(out).get("streams") or [{}])[0]
        up, down = (int(x) for x in s.get("r_frame_rate", "0/1").split("/"))
        return {"n": int(s.get("nb_frames", -1)), "width": s.get("width"), "height": s.get("height"), "rate": up / max(down, 1)}

    def clip(self, name, frames=0):
        """A clip in memory with about so many pictures, without encoding it again: cut in front of a key frame, or repeated. 0: as it is."""
        path = os.path.join(WORK, "%s-%d.mp4" % (name, frames))
        if os.path.exists(path):
            return path
        source = os.path.join(HERE, "media", name + ".mp4")
        whole = self.frames(source)["n"]
        how, cut = [], []
        if frames >= whole:
            how = ["-stream_loop", str(frames // whole - 1)]
        elif frames:
            _, out, _ = self.output([PROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags", "-of", "csv=p=0", source])
            keys = [i for i, l in enumerate(out.split()) if "K" in l and i]
            fit = [k for k in keys if k <= frames + 5] or keys[:1]
            if fit:
                cut = ["-frames:v", str(fit[-1])]
        code, _, err = self.output(QUIET + how + ["-i", source, "-map", "0:v:0", "-c", "copy", "-tag:v", "hvc1" if name.startswith("hdr") else "avc1"] + cut + [path])
        if code:
            raise RuntimeError("clip %s: %s" % (name, err))
        return path

    def key_times(self, path):
        code, out, _ = self.output([PROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", path])
        return [float(l.split(",")[0]) for l in out.split() if ",K" in l] if not code else []

    # ---- One run of each side

    def ours(self, job, clip, parts):
        out = os.path.join(WORK, "ours.mp4")
        if os.path.exists(out):
            os.remove(out)
        r = self.together([[TOOL] + job["ours"] + (["--parts", str(parts)] if parts else []) + [clip, out]])
        r["out"] = out
        return r

    def rival(self, command, clip, parts, limit=180):
        """One ffmpeg, or several that each do a stretch between key frames, and one more that joins the pieces."""
        name, before, filters, encoder, _ = command
        parts = max(1, min(parts, len(self.keys[clip])))  # no more pieces than key frames
        out = os.path.join(WORK, "rival.mp4")
        pieces = [os.path.join(WORK, "piece-%d.mp4" % i) for i in range(parts)]
        for f in [out] + pieces:
            if os.path.exists(f):
                os.remove(f)
        def line(more, target):
            return QUIET + before + more + ["-i", clip, "-map", "0:v:0", "-vf", filters] + encoder + [target]
        if parts == 1:
            r = self.together([line([], out)], limit)
        else:
            keys = self.keys[clip]
            cuts = [keys[len(keys) * i // parts] for i in range(parts)] + [None]
            commands = []
            for i in range(parts):
                # Half a frame early and short, so that rounding cannot lose or repeat a picture.
                more = ["-ss", "%.6f" % max(0, cuts[i] - 0.004)] if i else []
                if cuts[i + 1] is not None:
                    more += ["-t", "%.6f" % (cuts[i + 1] - cuts[i] - (0 if i else 0.004))]
                commands.append(line(more, pieces[i]))
            start = time.perf_counter()
            r = self.together(commands, limit)
            if not r["wrong"]:
                with open(os.path.join(WORK, "list"), "w") as f:
                    f.write("".join("file '%s'\n" % p for p in pieces))
                j = self.together([QUIET + ["-f", "concat", "-safe", "0", "-i", os.path.join(WORK, "list"), "-c", "copy", out]])
                r["cpu"] += j["cpu"]
                r["wrong"] = j["wrong"]
            r["wall"] = time.perf_counter() - start
        r["out"] = out
        return r

    def psnr(self, a, b, first=None):
        """Compares pictures by their number: all, or only the first few."""
        code, _, err = self.output([FF, "-hide_banner", "-nostdin", "-i", a, "-i", b, "-lavfi", "[0:v]setpts=N,format=yuv420p[a];[1:v]setpts=N,format=yuv420p[b];[a][b]psnr=shortest=1"] + (["-frames:v", str(first)] if first else []) + ["-f", "null", "-"])
        m = re.search(r"PSNR y:(\S+) u:(\S+) v:(\S+) average:(\S+)", err)
        return {"y": float(m[1]), "u": float(m[2]), "v": float(m[3]), "average": float(m[4])} if m and not code else None

    # ---- Steps

    def trouble(self, text):
        """The line of a long message that says what is wrong."""
        lines = [l.strip() for l in text.strip().split("\n") if l.strip()] or ["no message"]
        return next((l for l in lines if re.search(r"error|fail|unable|cannot|not found|no .*device", l, re.I)), lines[-1])[:200]

    def facts(self):
        f = {"system": platform.platform(), "processors": os.cpu_count(), "date": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}
        with open("/proc/cpuinfo") as c:
            f["processor"] = next((l.split(":")[1].strip() for l in c if l.startswith("model name")), "?")
        with open("/proc/meminfo") as c:
            f["memory_mb"] = int(c.readline().split()[1]) // 1024
        f["ffmpeg"] = self.output([FF, "-version"])[1].split("\n")[0]
        f["nvidia_smi"] = self.output(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,power.limit,clocks.max.sm", "--format=csv,noheader"])[1].strip()
        self.result["nvidia_smi_full"] = self.output(["nvidia-smi", "-q"])[1]
        code, out, err = self.output([TOOL, "card"])
        f["card"] = out.strip() if not code else "ERROR " + err.strip()
        shm = os.statvfs(os.path.dirname(WORK))
        f["work folder"] = "%s, %d MB free" % (WORK, shm.f_bavail * shm.f_frsize >> 20)
        self.result["steps"]["facts"] = f
        for k, v in f.items():
            self.say("%s: %s" % (k, str(v).replace("\n", "; ")))
        if code or "is missing" in out:
            why = err.strip() or next(l for l in out.split("\n") if "is missing" in l)
            self.result["stopped"] = why
            self.say("STOPPED: " + why)
            self.finish(3)
        # Whoever reads the numbers has to know this.
        few = len(os.sched_getaffinity(0))
        if few < 8:
            self.result["note"] = ("This machine has %d processors only. ffmpeg's filters on the processor are weak here, and every step on the processor (decoding, copies, starting programs) costs "
                                   "ffmpeg's commands more than bbnvidia, which does little there. A result here is better for bbnvidia than one on a machine with many processors." % few)
            self.say("NOTE: " + self.result["note"])
        _, _, err = self.output(QUIET[:2] + ["-v", "verbose"] + VULKAN[:2] + ["-f", "lavfi", "-i", "nullsrc", "-frames:v", "1", "-f", "null", "-"], 30)
        m = re.search(r"Device \d+ selected: (.*)", err)
        f["vulkan"] = m[1] if m else "none: " + self.trouble(err)
        _, _, err = self.output(QUIET[:2] + ["-v", "verbose"] + OPENCL[:2] + ["-f", "lavfi", "-i", "nullsrc", "-frames:v", "1", "-f", "null", "-"], 30)
        m = re.search(r"OpenCL @ \S+\] \d+\.\d+: (.*)", err)
        f["opencl"] = m[1] if m else "none: " + self.trouble(err)
        for k in ("vulkan", "opencl"):
            self.say("%s: %s" % (k, f[k]))
            if not self.dry and "nvidia" not in f[k].lower() and "tesla" not in f[k].lower():
                self.problem("%s does not run on the card (%s): ffmpeg's commands with it are missing or slow, and the comparison is unfair in our favour" % (k, f[k]))

    def check(self):
        # After some faults only a new process can use the card again (status 5); it goes on where the last one ended.
        code, out, err, first, bad = 5, "", "", 1, 0
        while code == 5 and first < 1000:
            code, more, err = self.output([TOOL, "check", "--from", str(first)], 180)
            bad = bad or code
            out += more
            m = re.search(r"go on with: check --from (\d+)", more)
            first = int(m[1]) if m and int(m[1]) > first else 1000
        code = bad
        self.result["steps"]["check"] = {"status": code, "text": out + err}
        for l in (out + err).strip().split("\n"):
            self.say(l)
        return not code

    def kernels(self):
        code, out, err = self.output([TOOL, "time", "--rounds", "60"], 90)
        self.result["steps"]["kernels"] = out + err
        for l in (out + err).strip().split("\n"):
            self.say("kernels alone, " + l)

    def hostile(self):
        """Damaged files: every run must end by itself with a message, never by a signal, and damage must not pass in silence."""
        found = {}
        for job in self.jobs[:2]:
            source = os.path.join(HERE, "media", job["tune"] + ".mp4")
            with open(source, "rb") as f:
                data = bytearray(f.read(8_000_000 if not self.dry else 300_000))
            whole = os.path.getsize(source)
            cases = {"cut off": bytes(data)}
            with open(source, "rb") as f:
                full = bytearray(f.read())
            for name, step in (("few errors", 100_003), ("many errors", 1_009)):
                b = bytearray(full)
                for i in range(200_000 if whole > 1_000_000 else 40_000, min(whole, 12_000_000), step):
                    b[i] ^= 0x55
                cases[name] = bytes(b)
            for name, b in cases.items():
                path, out = os.path.join(WORK, "bad.mp4"), os.path.join(WORK, "bad-out.mp4")
                with open(path, "wb") as f:
                    f.write(b)
                if os.path.exists(out):
                    os.remove(out)
                code, _, err = self.output([TOOL] + job["ours"] + [path, out], 60)
                good = code in (0, 1) and (code == 0) == os.path.exists(out)
                if code == 0 and self.output(QUIET + ["-i", path, "-f", "null", "-"], 60)[2].strip():
                    # ffmpeg's decoder on the processor finds errors, and bbnvidia has said nothing.
                    good, err = False, err.strip() + ": the damage was not noticed"
                found["%s, %s" % (job["name"], name)] = {"status": code, "says": err.strip()[-200:], "good": good}
                self.say("damaged file (%s, %s): status %s, %s%s" % (job["name"], name, code, err.strip()[-120:], "" if good else "  WRONG"))
                if os.path.exists(out):
                    os.remove(out)
            os.remove(path)
        self.result["steps"]["damaged files"] = found

    def limits(self):
        """How fast decoder and encoder are without any work between them: no program on this card can be faster."""
        found = {}
        for name in ("noisy-ride", "hdr-coaster"):
            clip = self.clip(name, 960)
            self.keys[clip] = self.key_times(clip)
            n = self.frames(clip)["n"]
            size = [] if name.startswith("noisy") else ["scale_cuda=1920:1080:format=nv12"]
            plain = ",".join(size) or "null"
            cases = {"decoder alone": ["-f", "null", "-"], "decoder and encoder": None}
            for parts in (1, 2, 4):
                for what in cases:
                    if what == "decoder alone":
                        r = self.together([QUIET + CUDA + ["-i", clip, "-map", "0:v:0", "-f", "null", "-"] for _ in range(parts)], 60)
                        count = n * parts
                    else:
                        r = self.together([QUIET + CUDA + ["-i", clip, "-map", "0:v:0", "-vf", plain] + NVENC + ["-f", "null", "-"] for _ in range(parts)], 60)
                        count = n * parts
                    speed = None if r["wrong"] else round(count / r["wall"], 1)
                    found["%s, %s, %d at once" % (name, what, parts)] = speed or r["wrong"]
                    self.say("limit: %s, %s, %d at once: %s" % (name, what, parts, "%s frames/s" % speed if speed else r["wrong"].split("\n")[0]))
        self.result["steps"]["limits"] = found

    def good_run(self, r, n):
        """Marks a run as wrong if its file does not have all pictures."""
        if not r["wrong"]:
            made = self.frames(r["out"])["n"]
            if made != n:
                r["wrong"] = "%d pictures instead of %d" % (made, n)
        return not r["wrong"]

    def first_line(self, r):
        return r["wrong"].split("\n")[0][:200]

    def rehearse(self):
        """Every command of both sides once with a short clip: does it work on this machine, and is the picture right? No times."""
        found = self.result["steps"]["rehearsal"] = {}
        seen = set()
        for job in self.jobs:
            clip = self.clip(job["tune"], 60 if self.dry else 120)
            self.keys[clip] = self.key_times(clip)
            n = self.frames(clip)["n"]
            own = None
            for parts in (1, 2):
                r = self.ours(job, clip, parts)
                good = self.good_run(r, n)
                said = found["%s: bbnvidia, %d part(s)" % (job["name"], parts)] = "runs, %d pictures" % n if good else r["wrong"]
                self.say("rehearsal: %s: bbnvidia, %d part(s): %s" % (job["name"], parts, said.split("\n")[0][:300]))
                if good and not own:
                    own = os.path.join(WORK, "own.mp4")
                    os.replace(r["out"], own)
            for c in job["rivals"]:
                # The two noise reductions have the same commands but for two numbers.
                if c[0] in seen or self.left() < 30:
                    continue
                seen.add(c[0])
                r = self.rival(c, clip, 1, 40)
                if not self.good_run(r, n):
                    found["%s: %s" % (job["name"], c[0])] = "no: " + r["wrong"]
                    self.say("rehearsal: %s: %s: no (%s)" % (job["name"], c[0], self.first_line(r)))
                    continue
                q = self.psnr(r["out"], own, 60) if own else None
                least = job["least"]
                said = "runs"
                if q:
                    said += ", PSNR against ours %.1f, %.1f, %.1f dB%s" % (q["y"], q["u"], q["v"], "" if min(q["y"], q["u"], q["v"]) >= least else ": BELOW THE LIMIT of %d" % least)
                found["%s: %s" % (job["name"], c[0])] = said
                self.say("rehearsal: %s: %s: %s" % (job["name"], c[0], said))

    def fault(self):
        code, out, err = self.output([TOOL, "check", "--fault", "1"], 40)
        text = (out + err).strip() or "a fault on purpose: the process ended with status %s" % code
        self.result["steps"]["fault on purpose"] = {"status": code, "text": text}
        self.say(text)

    def tune(self, job):
        """Finds the fastest correct ffmpeg command on a short clip, then the best number of parts for both sides on one of the length of the
        final runs."""
        clip = self.clip(job["tune"], job["short"])
        self.keys[clip] = self.key_times(clip)
        n = self.frames(clip)["n"]
        t = {"clip": job["tune"], "frames": n, "rivals": {}, "ours": {}}
        self.result["steps"]["tuning, " + job["name"]] = t
        good = []
        # Our own picture, which the check of the kernels has confirmed, shows whether a command makes a right one at all.
        r = self.ours(job, clip, 0)
        if not self.good_run(r, n):
            self.problem("%s: bbnvidia: %s" % (job["name"], r["wrong"]))
            return None
        own = os.path.join(WORK, "own.mp4")
        os.replace(r["out"], own)
        ours_each = r["wall"] / n

        def attempt(c, clip, n, parts=1):
            """One run of an ffmpeg command. One that takes much longer than the best so far is broken off."""
            if self.left() < 120:
                raise OutOfTime()
            best = min((x[0] for x in good if x[3] == clip), default=None)
            r = self.rival(c, clip, parts, 60 if best is None else 6 + 2 * best)
            if self.good_run(r, n) and parts == 1 and n == t["frames"]:
                q = self.psnr(r["out"], own, 60)
                if not q or min(q["y"], q["u"], q["v"]) < job["least"]:
                    r["wrong"] = "wrong picture: PSNR against ours %s" % q
            name = c[0] + (", %d processes" % parts if parts > 1 else "") + (", %d pictures" % n if n != t["frames"] else "")
            t["rivals"][name] = {"wall": r["wall"], "cpu": r["cpu"], "wrong": r["wrong"]}
            self.say("%s: %s: %s" % (job["name"], name, "%.2f s, %.0f pictures/s" % (r["wall"], n / r["wall"]) if not r["wrong"] else "no (%s)" % self.first_line(r)))
            if not r["wrong"]:
                good.append((r["wall"], c, parts, clip))

        for c in job["rivals"]:
            attempt(c, clip, n)
        if not good:
            self.problem("%s: no ffmpeg command works" % job["name"])
            return None
        for c in min(good, key=lambda x: x[0])[1][4]:
            attempt(c, clip, n)
        ranked = sorted(good, key=lambda x: x[0])
        # Long enough that opening card and files does not matter, short enough for eleven rounds of both sides.
        slower = max(ranked[0][0] / n, ours_each)
        frames = n if self.dry else max(job["short"], min(3840, int(12 / slower) // 60 * 60))
        long = self.clip(job["tune"], frames)
        self.keys[long] = self.key_times(long)
        m = self.frames(long)["n"]
        # The two fastest in several processes; which one gains more depends on what holds it up.
        tried = [x[1] for x in ranked[:2]]
        for c in tried[:1] if long == clip else tried:
            if long != clip:
                attempt(c, long, m)
        for c in tried:
            for parts in (2, 3, 4) if not self.dry else (2,):
                if parts <= len(self.keys[long]):
                    attempt(c, long, m, parts)
        fits = [x for x in good if x[3] == long]
        if not fits:
            self.problem("%s: no ffmpeg command works with %d pictures" % (job["name"], m))
            return None
        best = min(fits, key=lambda x: x[0])
        mine = None
        for parts in (0, 1, 2, 3, 4, 6, 8) if not self.dry else (0, 1):
            if self.left() < 120:
                raise OutOfTime()
            r = self.ours(job, long, parts)
            right = self.good_run(r, m)
            t["ours"][str(parts)] = {"wall": r["wall"], "cpu": r["cpu"], "wrong": r["wrong"]}
            self.say("%s: bbnvidia, parts %s: %s" % (job["name"], parts or "by itself", "%.2f s, %.0f pictures/s" % (r["wall"], m / r["wall"]) if right else "FAILED: " + self.first_line(r)))
            if right and (mine is None or r["wall"] < mine[0]):
                mine = (r["wall"], parts)
        if mine is None:
            self.problem("%s: bbnvidia does not work" % job["name"])
            return None
        c = best[1]
        t.update({"best parts": mine[1], "pictures of the race": m, "best rival": {
            "name": c[0], "processes": best[2], "command": " ".join(["ffmpeg"] + QUIET[1:] + c[1] + ["-i", "IN", "-map", "0:v:0", "-vf", "'%s'" % c[2]] + c[3] + ["OUT"])}})
        self.say("%s: best ffmpeg command: %s, %d process(es); bbnvidia with parts %s" % (job["name"], c[0], best[2], mine[1] or "by itself"))
        return {"rival": c, "rival_parts": best[2], "parts": mine[1], "frames": frames}

    def final(self, job, setup, name):
        clip = self.clip(name, setup["frames"])
        self.keys[clip] = self.key_times(clip)
        n = self.frames(clip)["n"]
        runs = {"ours": [], "rival": []}
        rounds = RUNS + 1 if not self.dry else 3
        pictures = {}
        for i in range(rounds):
            for side in (("ours", "rival") if i % 2 else ("rival", "ours")):
                r = self.ours(job, clip, setup["parts"]) if side == "ours" else self.rival(setup["rival"], clip, setup["rival_parts"])
                info = self.frames(r["out"]) if not r["wrong"] else {"n": 0}
                if r["wrong"] or info["n"] != n:
                    raise RuntimeError("%s on %s, %s: %s" % (job["name"], name, side, r["wrong"] or "%d pictures instead of %d" % (info["n"], n)))
                if i:
                    runs[side].append({k: r[k] for k in ("wall", "cpu", "memory_mb")})
                if i == rounds - 1:
                    kept = os.path.join(WORK, "kept-%s.mp4" % side)
                    os.replace(r["out"], kept)
                    pictures[side] = kept
            pair = max(r[-1]["wall"] for r in runs.values()) * 2 if runs["ours"] and runs["rival"] else 0
            if i + 1 < rounds and self.left() < 60 + pair:
                if len(runs["ours"]) < 5:
                    raise OutOfTime()
                self.problem("%s on %s: only %d rounds, the time was up" % (job["name"], name, len(runs["ours"])))
                break
        e = {"frames": n, "rounds": len(runs["ours"]), "runs": runs}
        for side in runs:
            walls = [r["wall"] for r in runs[side]]
            e[side] = {"median": statistics.median(walls), "least": min(walls), "most": max(walls), "cpu": statistics.median(r["cpu"] for r in runs[side]), "memory_mb": max(r["memory_mb"] for r in runs[side])}
            if side in pictures:
                e[side]["bytes"] = os.path.getsize(pictures[side])
        e["ratio"] = e["rival"]["median"] / e["ours"]["median"]
        e["verdict"] = "pass" if e["ratio"] >= PASS else "stop" if e["ratio"] < STOP else "between"
        self.result["steps"].setdefault("final", {})["%s, %s" % (job["name"], name)] = e
        self.say("FINAL %s, %s, %d frames: bbnvidia %.3f s (%.3f to %.3f), ffmpeg %.3f s (%.3f to %.3f), %.2f times: %s" % (
            job["name"], name, n, e["ours"]["median"], e["ours"]["least"], e["ours"]["most"], e["rival"]["median"], e["rival"]["least"], e["rival"]["most"], e["ratio"], e["verdict"]))
        self.say("      processor time %.2f and %.2f s, memory %d and %d MB" % (e["ours"]["cpu"], e["rival"]["cpu"], e["ours"]["memory_mb"], e["rival"]["memory_mb"]))
        self.save()
        if len(pictures) == 2 and self.left() > 90:
            q = {"ours against ffmpeg": self.psnr(pictures["ours"], pictures["rival"])}
            clean = os.path.join(HERE, "media", name.replace("noisy", "clean") + ".mp4")
            if name.startswith("noisy") and os.path.exists(clean):
                # The clean clip is as long as one turn; the comparison ends with the shorter one.
                q["noisy against clean"] = self.psnr(os.path.join(HERE, "media", name + ".mp4"), clean)
                q["ours against clean"] = self.psnr(pictures["ours"], clean)
                q["ffmpeg against clean"] = self.psnr(pictures["rival"], clean)
            right = q["ours against ffmpeg"]
            if not right or min(right["y"], right["u"], right["v"]) < job["least"]:
                e["verdict"] = "NOT VALID: the pictures differ"
                self.problem("%s on %s: the pictures of both sides differ too much: %s" % (job["name"], name, right))
            for side, path in pictures.items():
                shot = os.path.join(HERE, "picture-%s-%s-%s.png" % (job["name"].replace(" ", "-"), name, side))
                self.output(QUIET + ["-ss", "1", "-i", path, "-frames:v", "1", shot], 20)
            e["pictures"] = q
            for k, v in q.items():
                self.say("      %s: %s" % (k, "PSNR %.2f dB luma, %.2f dB in all" % (v["y"], v["average"]) if v else "not measured"))

    def frame_rate(self):
        """Not one of our jobs: whether a frame rate tool of our own could be worth it. Speed and picture of ffmpeg's filter."""
        clip = self.clip("clean-dancers")
        found = {}
        half = os.path.join(WORK, "half.mp4")
        code, _, err = self.output(QUIET + CUDA + ["-i", clip, "-vf", "select='not(mod(n,2))',setpts=N/(30000/1001)/TB", "-r", "30000/1001", "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "12", "-bf", "0", half], 60)
        if code:
            found["preparing"] = err.strip()[-300:]
        else:
            n = self.frames(half)["n"]
            for perf, grid in ((1, 0), (2, 0), (3, 4)):
                out = os.path.join(WORK, "double.mp4")
                if os.path.exists(out):
                    os.remove(out)
                r = self.together([QUIET + VULKAN + ["-i", half, "-vf", "fruc_vulkan=fps=60000/1001:perf=%d:grid=%d,hwdownload,format=nv12" % (perf, grid)] + ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "12", out]], 60)
                name = "fruc_vulkan perf=%d grid=%d" % (perf, grid)
                if r["wrong"]:
                    found[name] = r["wrong"][-300:]
                    self.say("frame rate, not our job: %s: no (%s)" % (name, r["wrong"].split("\n")[0][:160]))
                    continue
                q = self.psnr(out, clip)
                found[name] = {"wall": r["wall"], "made_per_second": 2 * n / r["wall"], "psnr": q}
                self.say("frame rate, not our job: %s: %.0f pictures/s made, PSNR %s" % (name, 2 * n / r["wall"], "%.2f dB luma" % q["y"] if q else "not measured"))
        self.result["steps"]["frame rate"] = found

    def verdicts(self):
        final = self.result["steps"].get("final", {})
        for job in self.jobs:
            ratios = [e["ratio"] for k, e in final.items() if k.startswith(job["name"] + ",") and not e["verdict"].startswith("NOT")]
            if ratios:
                m = statistics.median(ratios)
                verdict = "pass" if m >= PASS else "stop: the job is dropped" if m < STOP else "between the marks"
                self.result.setdefault("verdicts", {})[job["name"]] = {"ratio": m, "clips": len(ratios), "verdict": verdict}
                self.say("VERDICT %s: %.2f times (median of %d clip(s), %.2f to %.2f): %s" % (job["name"], m, len(ratios), min(ratios), max(ratios), verdict))
        if self.result.get("note"):
            self.say("NOTE: " + self.result["note"])

    def run(self):
        self.keys = {}
        self.jobs = dry_jobs() if self.dry else JOBS
        shutil.rmtree(WORK, ignore_errors=True)
        os.makedirs(WORK)
        self.facts()
        self.save()
        right = self.check()
        self.save()
        self.part("check", self.result["steps"]["check"])

        def step(name, work, least=120):
            """A step that fails is written down and does not stop the others. A step without time is left out."""
            if self.left() < least:
                self.problem("%s: left out, the time is up" % name)
                return
            try:
                work()
            except OutOfTime:
                self.problem("%s: not finished, the time is up" % name)
            except (RuntimeError, ValueError, OSError, KeyError, IndexError) as e:
                self.problem("%s: %s" % (name, e))
            for f in os.listdir(WORK):
                if not f.startswith("log"):
                    os.remove(os.path.join(WORK, f))
            self.keys = {}
            self.save()

        if self.only:
            step("rehearsal", self.rehearse, 40)
            # Last, because it spoils the card for its process.
            step("fault on purpose", self.fault, 10)
            self.result["finished"] = True
            self.say("CHECKS DONE: %s" % ("all kernels right" if right else "NOT all kernels right"))
            self.finish(0 if right else 4)
        if not right:
            self.result["stopped"] = "the kernels give wrong pictures"
            self.say("STOPPED: the kernels do not give the right pictures on this card; no times are taken")
            self.finish(4)
        setups = {}
        if not self.dry:
            step("kernels", self.kernels)
            step("limits", self.limits)
            self.part("limits", {k: self.result["steps"].get(k) for k in ("kernels", "limits")})

        def final(job, name):
            self.final(job, setups[job["name"]], name)
            self.part("%s, %s" % (job["name"], name), self.result["steps"]["final"]["%s, %s" % (job["name"], name)])

        for job in self.jobs:
            def both(job=job):
                setups[job["name"]] = self.tune(job)
                self.save()
                self.part("tuning, " + job["name"], self.result["steps"].get("tuning, " + job["name"]))
                if setups[job["name"]]:
                    final(job, job["tune"])
            step(job["name"], both)
        for i in range(2):
            for job in self.jobs:
                if setups.get(job["name"]) and i < len(job["others"]):
                    step("%s, %s" % (job["name"], job["others"][i]), lambda: final(job, job["others"][i]))
        step("damaged files", self.hostile)
        if not self.dry:
            step("frame rate", self.frame_rate)
        self.verdicts()
        self.result["finished"] = True
        self.say("done" + (" (a dry run: the numbers mean nothing)" if self.dry else ""))
        self.finish(0)


a = argparse.ArgumentParser()
a.add_argument("--deadline", type=float, default=time.time() + 45 * 60)
a.add_argument("--dry-run", action="store_true")
a.add_argument("--check-only", action="store_true")
o = a.parse_args()
Kit(o.deadline, o.dry_run, o.check_only).run()
