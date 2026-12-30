"""Compares `bbhls make` with what ffmpeg makes of the same files, and with the files themselves.

Usage: check_make.py BBHLS OUT.jsonl SECONDS FILE...

Each file goes through TS (H.264) and fragmented MP4. For both, the packets that ffprobe finds in our
segments must be those in the segments of ffmpeg, at the same times, and the segments must start at the same
pictures and have the same lengths. The segments are put together for this, because ffprobe moves sound by a
frame when it reads it through a playlist. The playlist is decoded, and the pictures must be the same.

Where ours and ffmpeg's differ, the packets of the source decide: "notes" has the differences from ffmpeg and
"source" those from the input file."""
import json
import os
import shutil
import sys
import tempfile

from common import decoded, joined, packets, pick, playlist, run, tail

TICK = 0.0012


def zero(tracks):
    """Times count from the first picture, or from the first sound where there is no picture."""
    first = tracks[0]
    return min([p[0] for p in first if p[0] is not None], default=0.0)


def compare(ours, theirs):
    """What differs between two lists of tracks."""
    notes = []
    a0, b0 = zero(ours), zero(theirs)
    for k, (a, b) in enumerate(zip(ours, theirs)):
        if len(a) != len(b):
            notes.append("track %d: %d packets, other %d" % (k, len(a), len(b)))
            continue
        for n, what in enumerate(("pts", "dts")):
            def f(p, z):
                return p[n] - z
            # Packets of a transport stream need not have a time; then neither may have one.
            bad = [i for i in range(len(a)) if (a[i][n] is None) != (b[i][n] is None)]
            if bad:
                notes.append("track %d: %d %s are missing on one side, first %d" % (k, len(bad), what, bad[0]))
                continue
            bad = [i for i in range(len(a)) if a[i][n] is not None and abs(f(a[i], a0) - f(b[i], b0)) > TICK]
            if bad:
                i = bad[0]
                notes.append("track %d: %d %s differ, first %d: %.6f, other %.6f" % (
                    k, len(bad), what, i, f(a[i], a0), f(b[i], b0)))
        bad = [i for i in range(len(a)) if a[i][3] != b[i][3]]
        if bad:
            notes.append("track %d: %d key flags differ, first %d" % (k, len(bad), bad[0]))
        bad = [i for i in range(len(a)) if a[i][4] != b[i][4]]
        if bad:
            notes.append("track %d: %d packets differ in content, first %d" % (k, len(bad), bad[0]))
        elif a and a[0][4] is None:
            notes.append("track %d: content not compared" % k)
    return notes


def check(tool, path, seconds, fragments, work):
    video, audio = pick(path)
    wanted = [s for s in (video, audio) if s]
    row = {"file": os.path.basename(path), "form": "fmp4" if fragments else "ts"}
    ours, theirs = os.path.join(work, "ours"), os.path.join(work, "theirs")
    for d in (ours, theirs):
        shutil.rmtree(d, ignore_errors=True)
    os.mkdir(theirs)
    code, out, err = run([tool, "make", path, "--seconds", seconds, "--fmp4" if fragments else "--ts", "-o", ours])
    row["exit"] = code
    row["said"] = tail(err)
    cmd = ["ffmpeg", "-v", "error", "-i", path]
    for s in wanted:
        cmd += ["-map", "0:%d" % s["index"]]
    cmd += ["-c", "copy", "-f", "hls", "-hls_time", seconds, "-hls_playlist_type", "vod"]
    if fragments:
        cmd += ["-hls_segment_type", "fmp4"]
    reference, _, err = run(cmd + ["-hls_segment_filename", os.path.join(theirs, "s%05d." + ("m4s" if fragments else "ts")),
                                   os.path.join(theirs, "index.m3u8")])
    row["ffmpeg_exit"] = reference
    if code != 0:
        row["notes"] = ["refused: " + row["said"].split(" / ")[-1]]
        return row
    if reference != 0:
        row["notes"] = ["ffmpeg fails: " + tail(err)]
        return row
    a, b = os.path.join(ours, "index.m3u8"), os.path.join(theirs, "index.m3u8")
    sa, sb = [s for s in pick(a) if s], [s for s in pick(b) if s]
    row["packets"] = []
    if len(sa) != len(wanted) or len(sb) != len(wanted):
        row["notes"] = ["%d tracks, ffmpeg %d, wanted %d" % (len(sa), len(sb), len(wanted))]
        return row
    ja, jb = joined(a, work + "/ours_joined"), joined(b, work + "/theirs_joined")
    pa = [packets(ja, s) for s in pick(ja) if s]
    pb = [packets(jb, s) for s in pick(jb) if s]
    row["packets"] = [len(p) for p in pa]
    notes = compare(pa, pb)
    row["source"] = compare(pa, [packets(path, s) for s in wanted])
    la, fa, ta = playlist(a)
    lb, fb, tb = playlist(b)
    row["segments"] = len(la)
    if len(la) != len(lb):
        notes.append("%d segments, ffmpeg %d" % (len(la), len(lb)))
    else:
        row["lengths"] = [la, lb]
        bad = [i for i in range(len(la)) if abs(la[i] - lb[i]) > TICK]
        if bad:
            notes.append("%d lengths differ, first %d: %f, ffmpeg %f" % (len(bad), bad[0], la[bad[0]], lb[bad[0]]))
    # Every segment must start with a keyframe, at the time that the lengths before it add up to.
    begin, start = None, 0.0
    for i, name in enumerate(fa):
        alone = joined(a, work + "/one", i)
        head = packets(alone, [s for s in pick(alone) if s][0])[0]
        if head[0] is None:
            notes.append("segment %d starts without a time" % i)
            break
        begin = head[0] if begin is None else begin
        if not head[3] or abs(head[0] - begin - start) > TICK * 2:
            notes.append("segment %d starts at %f, key %s, expected %f" % (i, head[0] - begin, head[3], start))
        start += la[i]
    target = [int(t.split(":")[1]) for t in ta if t.startswith("#EXT-X-TARGETDURATION")][0]
    if any(int(x + 0.5) > target for x in la):
        notes.append("a segment is longer than the target duration")
    for s, t in zip(wanted, sa):
        x, complaint = decoded(a, t)
        y, before = decoded(path, s)
        z, theirs_too = decoded(b, [u for u in sb if u["codec_type"] == t["codec_type"]][0])
        if complaint and not before:
            notes.append("decoder: " + complaint + (" (same with ffmpeg's files)" if theirs_too else ""))
        if x != z:
            notes.append("%s decodes differently from ffmpeg's files" % t["codec_type"])
        if x != y:
            row["source"].append("%s decodes differently from the source" % t["codec_type"])
    row["notes"] = notes
    return row


def main():
    tool, out, seconds = sys.argv[1:4]
    good = total = 0
    with tempfile.TemporaryDirectory() as work, open(out, "w", encoding="utf8") as log:
        for path in sys.argv[4:]:
            video, audio = pick(path)
            if not video and not audio:
                continue
            for fragments in (False, True):
                if video and video["codec_name"] == "hevc" and not fragments:
                    continue
                try:
                    row = check(tool, path, seconds, fragments, work)
                except Exception as e:
                    row = {"file": os.path.basename(path), "form": "fmp4" if fragments else "ts", "notes": ["script: %r" % e]}
                total += 1
                good += not row["notes"]
                log.write(json.dumps(row) + "\n")
                log.flush()
                if row["notes"]:
                    print(row["file"], row["form"], "; ".join(row["notes"]), "| SOURCE", "; ".join(row.get("source", [])) or "same")
    print("%d of %d are the same" % (good, total))


main()
