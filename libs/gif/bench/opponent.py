"""Every main option of ffmpeg's palettegen and paletteuse on every clip, one run each: opponent.py MEDIA_DIR OUT.json"""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quality import measure
M, OUT = sys.argv[1], sys.argv[2]
TMP = tempfile.mkdtemp() + "/o.gif"
CLIPS = ["camera", "screen", "gradient", "still", "fractal"]
DITHER = ["none", "bayer:bayer_scale=0", "bayer:bayer_scale=1", "bayer:bayer_scale=2", "bayer:bayer_scale=3", "bayer:bayer_scale=4", "bayer:bayer_scale=5",
          "heckbert", "floyd_steinberg", "sierra2", "sierra2_4a", "sierra3", "burkes", "atkinson"]
COMBOS = [("", d, "") for d in DITHER]
COMBOS += [(s, d, m) for d in ("sierra2_4a", "bayer:bayer_scale=2") for s, m in (("stats_mode=diff", ""), ("", ":diff_mode=rectangle"), ("stats_mode=diff", ":diff_mode=rectangle"))]
COMBOS += [("stats_mode=single", "sierra2_4a", ":new=1")]
rows = []
for c in CLIPS:
    for gen, dither, mode in COMBOS:
        fc = f"split[a][b];[a]palettegen{'=' + gen if gen else ''}[p];[b][p]paletteuse=dither={dither}{mode}"
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", "12", "-i", f"{M}/{c}.rgb", "-filter_complex", fc, TMP]
        t = time.monotonic(); p = subprocess.Popen(cmd); _, st, ru = os.wait4(p.pid, 0); t = time.monotonic() - t
        assert st == 0, cmd
        r = dict(clip=c, gen=gen or "default", dither=dither + mode, wall=round(t, 3), cpu=round(ru.ru_utime + ru.ru_stime, 3), rss=ru.ru_maxrss // 1024, size=os.path.getsize(TMP), **measure(TMP, f"{M}/{c}.rgb", 640, 360))
        rows.append(r); json.dump(rows, open(OUT, "w"), indent=0)
        print(f"{c:9} {r['gen']:18} {r['dither']:40} {t:6.2f} s cpu {r['cpu']:6.2f} {r['size']/1e6:7.2f} MB psnr {r['psnr']:.2f} worst {r['worst']:.2f} soft {r['soft']:.2f} ssim {r['ssim']:.4f} flicker {r['flicker']:.2f} frames {r['frames']} rss {r['rss']}", flush=True)
