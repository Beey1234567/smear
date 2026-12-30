"""Compares `bbhls mp4` and `bbhls probe` with ffmpeg and ffprobe.

Usage: check_mp4.py BBHLS OUT.jsonl FILE...

Each file is a transport stream or a playlist. The packets in our MP4 file must be those in the file that
ffmpeg -c copy makes, at the same times, and both must decode to the same pictures and sound. For a transport
stream, the list of `bbhls probe --packets` must be that of ffprobe."""
import json
import os
import subprocess
import sys
import tempfile

from common import decoded, packets, pick, run, tail

TICK = 0.0012


def zero(tracks):
    return min(p[0] for t in tracks for p in t[:1] if p[0] is not None)


def compare(ours, theirs):
    notes = []
    a0, b0 = zero(ours), zero(theirs)
    for k, (a, b) in enumerate(zip(ours, theirs)):
        if len(a) != len(b):
            notes.append("track %d: %d packets, ffmpeg %d" % (k, len(a), len(b)))
            continue
        for what, i in (("pts", 0), ("dts", 1)):
            bad = [n for n in range(len(a)) if None in (a[n][i], b[n][i]) or abs(a[n][i] - a0 - b[n][i] + b0) > TICK]
            if bad:
                n = bad[0]
                notes.append("track %d: %d %s differ, first %d: %s, ffmpeg %s" % (
                    k, len(bad), what, n, a[n][i] and round(a[n][i] - a0, 6), b[n][i] and round(b[n][i] - b0, 6)))
        bad = [n for n in range(len(a)) if a[n][3] != b[n][3]]
        if bad:
            notes.append("track %d: %d key flags differ, first %d: %s" % (k, len(bad), bad[0], a[bad[0]][3]))
        bad = [n for n in range(len(a)) if a[n][4] != b[n][4]]
        if bad:
            notes.append("track %d: %d packets differ in content, first %d" % (k, len(bad), bad[0]))
    return notes


def check_probe(tool, path):
    """Compares the lists of packets of a transport stream."""
    code, out, err = run([tool, "probe", path, "--packets"])
    if code != 0:
        return ["probe: " + tail(err)]
    ours = json.loads(out)
    notes = []
    for s, t in zip([s for s in pick(path) if s], ours["tracks"]):
        _, out, _ = run(["ffprobe", "-v", "error", "-select_streams", str(s["index"]), "-show_packets", "-show_entries",
                         "packet=pts,dts,size,pos,flags", "-of", "json", path])
        theirs = json.loads(out)["packets"]
        mine = [p for p in ours["packets"] if p["track"] == t["track"]]
        for key in ("width", "height", "channels"):
            if key in t and t[key] != s.get(key):
                notes.append("probe %s: %s %s, ffprobe %s" % (t["type"], key, t[key], s.get(key)))
        if len(mine) != len(theirs):
            notes.append("probe %s: %d packets, ffprobe %d" % (t["type"], len(mine), len(theirs)))
            continue
        for a, b in (("dts", "dts"), ("pts", "pts"), ("size", "size"), ("position", "pos")):
            # ffprobe takes a whole turn of the 33-bit clock off when it starts shortly before its end.
            turn = 0
            if a in ("dts", "pts") and b in theirs[0]:
                turn = round((mine[0][a] - int(theirs[0][b])) / 2 ** 33) * 2 ** 33
            bad = [i for i in range(len(mine)) if b in theirs[i] and abs(mine[i][a] - turn - int(theirs[i][b])) > (1 if a in ("dts", "pts") else 0)]
            if bad:
                i = bad[0]
                notes.append("probe %s: %d %s differ, first %d: %d, ffprobe %s" % (t["type"], len(bad), a, i, mine[i][a], theirs[i][b]))
        bad = [i for i in range(len(mine)) if mine[i]["keyframe"] != ("K" in theirs[i]["flags"])]
        if bad:
            notes.append("probe %s: %d key flags differ, first %d" % (t["type"], len(bad), bad[0]))
    return notes


def check(tool, path, work):
    row = {"file": "/".join(path.split("/")[-2:]) if path.endswith("m3u8") else os.path.basename(path)}
    wanted = [s for s in pick(path) if s]
    ours, theirs = os.path.join(work, "ours.mp4"), os.path.join(work, "theirs.mp4")
    code, _, err = run([tool, "mp4", path, "-o", ours])
    row["exit"], row["said"] = code, tail(err)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", path]
    for s in wanted:
        cmd += ["-map", "0:%d" % s["index"]]
    reference, _, err = run(cmd + ["-c", "copy", "-movflags", "+faststart", theirs])
    row["ffmpeg_exit"] = reference
    if code != 0 or reference != 0:
        row["notes"] = ["ours: %d, ffmpeg: %d %s" % (code, reference, tail(err))]
        return row
    sa, sb = [s for s in pick(ours) if s], [s for s in pick(theirs) if s]
    if len(sa) != len(sb):
        row["notes"] = ["%d tracks, ffmpeg %d" % (len(sa), len(sb))]
        return row
    pa, pb = [packets(ours, s) for s in sa], [packets(theirs, s) for s in sb]
    row["packets"] = [len(p) for p in pa]
    notes = compare(pa, pb)
    for s, t in zip(sa, sb):
        for key in ("width", "height", "sample_aspect_ratio", "channels", "sample_rate", "codec_tag_string"):
            if s.get(key) != t.get(key):
                notes.append("%s: %s %s, ffmpeg %s" % (s["codec_type"], key, s.get(key), t.get(key)))
        x, complaint = decoded(ours, s)
        y, theirs_too = decoded(theirs, t)
        if complaint and not theirs_too:
            notes.append("decoder: " + complaint)
        if x != y:
            notes.append("%s decodes differently" % s["codec_type"] + (": %d and %d pictures" % (len(x), len(y)) if s["codec_type"] == "video" else ""))
    if not path.endswith("m3u8"):
        notes += check_probe(tool, path)
    row["notes"] = notes
    return row


def main():
    tool, out = sys.argv[1:3]
    good = total = 0
    with tempfile.TemporaryDirectory() as work, open(out, "w", encoding="utf8") as log:
        for path in sys.argv[3:]:
            if not [s for s in pick(path) if s]:
                code, _, err = run([tool, "mp4", path, "-o", work + "/x.mp4"])
                print("%s: no stream for us; exit %d, %s" % (os.path.basename(path), code, tail(err)))
                log.write(json.dumps({"file": os.path.basename(path), "exit": code, "said": tail(err), "unsupported": True}) + "\n")
                continue
            try:
                row = check(tool, path, work)
            except Exception as e:
                row = {"file": os.path.basename(path), "notes": ["script: %r" % e]}
            total += 1
            good += not row["notes"]
            log.write(json.dumps(row) + "\n")
            log.flush()
            if row["notes"]:
                print(row["file"], "; ".join(row["notes"]), "|", row.get("said", ""))
    print("%d of %d are the same" % (good, total))


main()
