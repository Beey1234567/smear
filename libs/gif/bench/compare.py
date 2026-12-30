"""Quality, size and memory of the commands timed by speed.py: compare.py BBGIF MEDIA_DIR OUT.json"""
import json, os, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quality import measure

BB, M, OUT = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
G = tempfile.mkdtemp() + "/o.gif"
PAL = "split[a][b];[a]palettegen[p];[b][p]paletteuse"
RUNS = [("ffmpeg none", "=dither=none"), ("ffmpeg ordered", "=dither=bayer:bayer_scale=5"), ("ffmpeg diffusion", "=dither=atkinson"), ("ffmpeg default", ""),
        ("bbgif none", ["--dither", "none"]), ("bbgif ordered", ["--dither", "ordered"]), ("bbgif diffusion", ["--dither", "diffusion"]),
        ("bbgif diffusion hold 0", ["--dither", "diffusion", "--hold", "0"]), ("bbgif none hold 0", ["--dither", "none", "--hold", "0"]),
        ("bbgif diffusion, a table per frame", ["--dither", "diffusion", "--table", "frame"])]
rows = []
for clip in ["camera", "screen", "gradient", "still", "fractal"]:
    src = f"{M}/{clip}.rgb"
    for name, how in RUNS:
        if isinstance(how, str):
            cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", *"-f rawvideo -pix_fmt rgb24 -s 640x360 -r 12 -i".split(), src, "-filter_complex", PAL + how, G]
        else:
            cmd = [BB, "make", "--size", "640x360", "--fps", "12", "--in", src, *how, "-o", G]
        # Through time(1): a child of this process would inherit its peak.
        p = subprocess.run(["/usr/bin/time", "-f", "%M", *cmd], check=True, stderr=subprocess.PIPE, text=True)
        peak = int(p.stderr.split()[-1]) // 1024
        r = dict(clip=clip, name=name, size=os.path.getsize(G), rss_mb=peak, **measure(G, src, 640, 360))
        rows.append({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()})
        json.dump(rows, open(OUT, "w"), indent=0)
        print(f"{clip:9} {name:36} {r['size'] / 1e6:6.2f} MB psnr {r['psnr']:.2f} worst {r['worst']:.2f} soft {r['soft']:.2f} oklab {r['oklab']:.2f}/{r['oksoft']:.3f} ssim {r['ssim']:.4f} flicker {r['flicker']:.2f} rss {r['rss_mb']}", flush=True)
