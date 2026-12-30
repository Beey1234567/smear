"""Times bbgif against ffmpeg, interleaved: speed.py BBGIF MEDIA_DIR OUT.json [raw|one|job ...] [RUNS]

raw   from the raw 640x360 frames in a file to the GIF, all processors
one   the same on a single processor (taskset -c 0)
job   from the 4K H.264 file to the GIF; ffmpeg decodes and scales on both sides
A round runs every command once on every clip; the first round only warms up. Every run is kept in OUT.json."""
import json, os, resource, subprocess, sys, tempfile, time

BB, M, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
WHAT = [a for a in sys.argv[4:] if not a.isdigit()] or ["raw", "one", "job"]
RUNS = next((int(a) for a in sys.argv[4:] if a.isdigit()), 10)
T = tempfile.mkdtemp()
CLIPS = ["camera", "screen", "gradient", "still", "fractal"]
FF = "ffmpeg -v error -nostdin -y"
RAW = "-f rawvideo -pix_fmt rgb24 -s 640x360 -r 12"
SCALE = "fps=12,scale=640:360:flags=lanczos"
PAL = "split[a][b];[a]palettegen[p];[b][p]paletteuse"
KINDS = {"none": "=dither=none", "ordered": "=dither=bayer:bayer_scale=5", "diffusion": "=dither=atkinson"}


def commands(what, clip):
    raw, mp4, out = f"{M}/{clip}.rgb", f"{M}/{clip}.mp4", f"{T}/o.gif"
    c = {}
    for kind, use in KINDS.items():
        ours = f"{BB} make --size 640x360 --fps 12 --dither {kind}"
        if what == "job":
            c["ffmpeg " + kind] = f"{FF} -i {mp4} -filter_complex '{SCALE},format=rgb24,{PAL}{use}' {out}"
            c["bbgif " + kind] = f"{FF} -i {mp4} -vf {SCALE} -f rawvideo -pix_fmt rgb24 - | {ours} -o {out}"
        else:
            c["ffmpeg " + kind] = f"{FF} {RAW} -i {raw} -filter_complex '{PAL}{use}' {out}"
            c["bbgif " + kind] = f"{ours} --in {raw} -o {out}"
    if what == "job":
        c["ffmpeg usual"] = f"{FF} -i {mp4} -filter_complex '{SCALE},{PAL}' {out}"
        c["decode and scale only"] = f"{FF} -i {mp4} -vf {SCALE} -f rawvideo -pix_fmt rgb24 /dev/null"
    else:
        c["ffmpeg default"] = f"{FF} {RAW} -i {raw} -filter_complex '{PAL}' {out}"
    if what == "one":
        c = {k: "taskset -c 0 " + v for k, v in c.items()}
    return c


rows = []
for what in WHAT:
    for run in range(RUNS + 1):
        for clip in CLIPS:
            for name, cmd in commands(what, clip).items():
                load = os.getloadavg()[0]
                a = resource.getrusage(resource.RUSAGE_CHILDREN)
                t = time.monotonic()
                subprocess.run(["bash", "-o", "pipefail", "-c", cmd], check=True)
                t = time.monotonic() - t
                b = resource.getrusage(resource.RUSAGE_CHILDREN)
                if run:
                    rows.append(dict(what=what, clip=clip, name=name, run=run, wall=round(t, 4), cpu=round(b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime, 3), load=round(load, 2)))
                elif clip == CLIPS[0]:
                    print(what, "|", name, "|", cmd, flush=True)
        json.dump(rows, open(OUT, "w"), indent=0)
        print(time.strftime("%H:%M:%S"), what, "round", run, flush=True)
