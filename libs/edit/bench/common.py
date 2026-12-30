"""What opponent.py and speed.py share: the edits, the commands of both sides and one timed run.
Everything lies in memory (/dev/shm). Memory that a virtual machine has not used for some seconds can go back to its host and
is slow at the next use; so before each run as much memory as a run needs is touched and given back, for both sides alike."""
import mmap, os, resource, statistics, subprocess, threading, time

SHM = "/dev/shm/bbedit_bench"
OUT = SHM + "/out.yuv"
SIZES = {"hd": (1920, 1080), "uhd": (3840, 2160)}
EDITS = ["crop", "rotate90", "rotate180", "rotate270", "flip_h", "flip_v", "pad", "logo", "fade", "three"]


def picture(w, h):
    return w * h * 3 // 2


def edits(w, h, frames):
    """Name: (our options, ffmpeg's filter chains that do the same, width and height of the result)."""
    s = w // 1920
    logo = f"{SHM}/logo_{'uhd' if s == 2 else 'hd'}.png"
    cw, ch, x, y = 1280 * s, 720 * s, 320 * s, 180 * s
    lx, ly = w - 360 * s, 40 * s
    tw, th, tx, ty = 1600 * s, 900 * s, 160 * s, 90 * s
    fade = f"fade=in:0:{frames}"
    return {
        "crop": (["--crop", f"{cw}x{ch}+{x}+{y}"], [f"crop={cw}:{ch}:{x}:{y}"], cw, ch),
        "rotate90": (["--rotate", "90"], ["transpose=clock"], h, w),
        "rotate180": (["--rotate", "180"], ["hflip,vflip", "vflip,hflip", "transpose=clock,transpose=clock"], w, h),
        "rotate270": (["--rotate", "270"], ["transpose=cclock"], h, w),
        "flip_h": (["--flip", "h"], ["hflip"], w, h),
        "flip_v": (["--flip", "v"], ["vflip"], w, h),
        "pad": (["--pad", f"{w}x{h + 200 * s}:black"], [f"pad={w}:{h + 200 * s}:0:{100 * s}:black", f"pad={w}:{h + 200 * s}:0:{100 * s}:black,format=yuv420p"], w, h + 200 * s),
        "logo": (["--logo", f"{logo}:{lx}:{ly}"], [f"[0][1]overlay={lx}:{ly}", f"[1]format=yuva420p[l];[0][l]overlay={lx}:{ly}:eval=init", f"[0][1]overlay={lx}:{ly}:format=auto"], w, h),
        "fade": (["--fade", f"in:0:{frames}f"], [fade], w, h),
        "three": (["--crop", f"{tw}x{th}+{tx}+{ty}", "--logo", f"{logo}:{tw - 360 * s}:{40 * s}", "--fade", f"in:0:{frames}f"], [f"[0]crop={tw}:{th}:{tx}:{ty}[a];[a][1]overlay={tw - 360 * s}:{40 * s},{fade}", f"[1]format=yuva420p[l];[0]crop={tw}:{th}:{tx}:{ty}[a];[a][l]overlay={tw - 360 * s}:{40 * s}:eval=init,{fade}"], tw, th),
    }


def ours(tool, size, clip, name, frames, threads, out=OUT):
    w, h = SIZES[size]
    return [([tool, "--size", f"{w}x{h}", "--fps", "30"] + edits(w, h, frames)[name][0] + ["--threads", str(threads), clip, "-o", out], None)]


def theirs(ffmpeg, size, clip, name, frames, chain=0, threads=None, parts=1, more=(), out=OUT):
    """The commands with the place in the output where each begins. With parts, several ffmpeg run at once, each on its share of the
    pictures, and write to their places in one file."""
    w, h = SIZES[size]
    _, chains, ow, oh = edits(w, h, frames)[name]
    s = 2 if size == "uhd" else 1
    cmds = []
    for k in range(parts):
        a, b = frames * k // parts, frames * (k + 1) // parts
        c = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
        c += ["-filter_threads", str(threads), "-filter_complex_threads", str(threads)] if threads else []
        c += ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", "30"] + (["-skip_initial_bytes", str(a * picture(w, h))] if a else []) + ["-i", clip]
        vf = chains[chain]
        if a:
            # By time instead of by number, because the numbers begin at 0 again.
            vf = vf.replace(f"fade=in:0:{frames}", f"setpts=PTS+{a}/30/TB,fade=t=in:st=0:d={frames / 30}")
        c += ["-i", f"{SHM}/logo_{size}.png", "-filter_complex", vf] if name in ("logo", "three") else ["-vf", vf]
        # A part whose first picture has a later time would get copies of it in front without this.
        c += ["-fps_mode", "passthrough"] if a and "-fps_mode" not in more else []
        c += ["-frames:v", str(b - a), *more, "-f", "rawvideo"]
        cmds.append((c + (["pipe:1"] if parts > 1 else [out]), a * picture(ow, oh) if parts > 1 else None))
    return cmds


def run(cmds):
    """Returns wall time, processor time (both in seconds) and a number for memory that is of no use: a child begins with the peak
    of this process, which touches 900 MiB. memory.py measures memory."""
    if os.path.exists(OUT):
        os.remove(OUT)
    mmap.mmap(-1, 900 << 20, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS | mmap.MAP_POPULATE).close()
    t = time.perf_counter()
    ps = []
    for c, at in cmds:
        if at is None:
            ps.append(subprocess.Popen(c))
        else:
            fd = os.open(OUT, os.O_RDWR | os.O_CREAT, 0o644)
            os.lseek(fd, at, 0)
            ps.append(subprocess.Popen(c, stdout=fd))
            os.close(fd)
    cpu, peak = 0, 0
    for p in ps:
        _, status, u = os.wait4(p.pid, 0)
        p.returncode = os.waitstatus_to_exitcode(status)
        cpu += u.ru_utime + u.ru_stime
        peak = max(peak, u.ru_maxrss / 1024)
    t = time.perf_counter() - t
    if any(p.returncode for p in ps):
        raise SystemExit(f"failed: {cmds}")
    return round(t, 4), round(cpu, 4), round(peak, 1)


def middle(rows, i=0):
    return statistics.median(r[i] for r in rows)
