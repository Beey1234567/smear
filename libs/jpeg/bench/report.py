"""Tables for docs/jpeg.md from the raw results: report.py ENCODE.json DECODE.json"""
import json, statistics as st, sys
enc, dec = (json.load(open(p)) for p in sys.argv[1:3])
m = lambda v: f"{st.median(v):.3f} s ({min(v):.3f} to {max(v):.3f})"
for key, clips in enc.items():
    print(f"\n### Writing, {key}\n\n| clip | bbjpeg | libjpeg-turbo | ratio | ffmpeg | ratio | processor time | memory |\n|---|---|---|---|---|---|---|---|")
    ratios = []
    for c, e in clips.items():
        b, t, f = e["bbjpeg"], e["libjpeg-turbo"], e["ffmpeg"]
        r, q = (st.median(x["wall"]) / st.median(b["wall"]) for x in (t, f))
        ratios.append((c, r, q))
        print(f"| {c} | {m(b['wall'])} | {m(t['wall'])} | {r:.2f} | {m(f['wall'])} | {q:.2f} | " + ", ".join(f"{st.median(x['cpu']):.2f}" for x in (b, t, f)) + " s | " + ", ".join(f"{x['peak_mb']:.0f}" for x in (b, t, f)) + " MB |")
    print(f"| median | | | **{st.median(r for _, r, _ in ratios):.2f}** | | **{st.median(q for _, _, q in ratios):.2f}** | | |")
    print("\n| clip | files | bbjpeg | libjpeg-turbo | size | SSIM luma, all | SSIM of libjpeg-turbo | ffmpeg, size and SSIM |\n|---|---|---|---|---|---|---|---|")
    for c, e in clips.items():
        b, t, f = e["bbjpeg"], e["libjpeg-turbo"], e["ffmpeg"]
        s = lambda x: f"{x['ssim'][0]:.5f}, {x['ssim'][1]:.5f}"
        print(f"| {c} | {b['files']} | {b['bytes'] / 1e6:.1f} MB | {t['bytes'] / 1e6:.1f} MB | {100 * (b['bytes'] / t['bytes'] - 1):+.1f} % | {s(b)} | {s(t)} | {f['bytes'] / 1e6:.1f} MB, {s(f)} |")
for key, kinds in dec.items():
    print(f"\n### Reading, {key}\n\n| photographs | program | time | against bbjpeg | processor time |\n|---|---|---|---|---|")
    for kind, t in kinds.items():
        own = st.median(t["bbjpeg"]["wall"])
        for s in [x for x in t if x not in ("files", "bytes")]:
            print(f"| {kind} | {s} | {m(t[s]['wall'])} | {st.median(t[s]['wall']) / own:.2f} | {st.median(t[s]['cpu']):.2f} s |")
