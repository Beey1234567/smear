"""Plays what `bbhls` writes in GStreamer, without any part that uses FFmpeg's code.

Usage: check_play.py BBHLS OUT.jsonl FILE...

An MP4 file goes through TS and fragmented MP4 segments, and the TS segments through one stream back into an MP4
file. A transport stream or playlist goes into an MP4 file. Each result is demuxed, parsed and decoded by
GStreamer (openh264dec, libde265dec, faad). The pictures must be bit for bit those that ffmpeg
decodes from the source, or those that GStreamer decodes from it: openh264dec makes slightly different pictures
from the same H.264 data than ffmpeg. There must be as much sound, and there must be no error.

GStreamer does not play playlists from a disk in all versions, so the segments go in one after the other, which is
what a player does with them."""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

from common import joined, pick, run, tail


def play(path, video, audio, work):
    """Decodes the tracks with GStreamer into files; returns the hash of the pictures, their bytes, the number of
    sound samples and the complaints."""
    demux = "tsdemux" if path.endswith(".ts") else "qtdemux"
    cmd = ["gst-launch-1.0", "filesrc", "location=" + path, "!", demux, "name=d"]
    queue = ["!", "queue", "max-size-buffers=0", "max-size-bytes=0", "max-size-time=0", "!"]
    for name in ("pictures", "sound"):
        if os.path.exists(work + "/" + name):
            os.remove(work + "/" + name)
    if video:
        hevc = video["codec_name"] == "hevc"
        # libde265dec does not know version 1 of the decoder settings, which is the only one there is.
        cmd += ["d."] + queue + (["h265parse", "!", "video/x-h265,stream-format=byte-stream", "!", "libde265dec"] if hevc
                                 else ["h264parse", "!", "openh264dec"]) + ["!", "filesink", "location=" + work + "/pictures"]
    if audio:
        cmd += ["d."] + queue + ["aacparse", "!", "faad", "!", "audioconvert", "!", "audio/x-raw,format=S16LE", "!",
                                 "filesink", "location=" + work + "/sound"]
    code, out, err = run(cmd, 120)
    text = (out + err).decode("utf8", "replace")
    said = [l.strip() for l in text.split("\n") if re.search("ERROR|WARN|rror:", l)]
    if code != 0 and not said:
        said = ["exit status %d" % code]
    picture = hash_of(work + "/pictures") if video else None
    sound = os.path.getsize(work + "/sound") // 2 // int(audio["channels"]) if audio and os.path.exists(work + "/sound") else None
    return picture, sound, said[:3]


def hash_of(path):
    if not os.path.exists(path):
        return ["", 0]
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            part = f.read(1 << 20)
            if not part:
                return [h.hexdigest(), os.path.getsize(path)]
            h.update(part)


def expected(path, video, audio, work):
    """The same from ffmpeg and the source file: hash and bytes of the pictures, and the sound samples."""
    picture = sound = None
    if video:
        run(["ffmpeg", "-v", "error", "-y", "-i", path, "-map", "0:%d" % video["index"], "-fps_mode", "passthrough", "-pix_fmt",
             "yuv420p", "-f", "rawvideo", work + "/wanted"])
        picture = hash_of(work + "/wanted")
    if audio:
        out = run(["ffprobe", "-v", "error", "-select_streams", str(audio["index"]), "-count_packets", "-show_entries",
                   "stream=nb_read_packets", "-of", "csv=p=0", path])[1]
        n = out.split()[0].strip(b",")
        sound = int(n) * 1024 if n.isdigit() else 0
    return picture, sound


def main():
    tool, out = sys.argv[1:3]
    good = total = cannot = 0
    with tempfile.TemporaryDirectory() as work, open(out, "w", encoding="utf8") as log:
        for path in sys.argv[3:]:
            video, audio = pick(path)
            if not video and not audio:
                continue
            forms = {}
            if path.endswith((".m3u8", ".ts", ".m2ts")):
                if run([tool, "mp4", path, "-o", work + "/a.mp4"])[0] == 0:
                    forms["mp4"] = work + "/a.mp4"
            else:
                for form in ("ts", "fmp4"):
                    shutil.rmtree(work + "/" + form, ignore_errors=True)
                    if run([tool, "make", path, "--seconds", "1", "--" + form, "-o", work + "/" + form])[0] == 0:
                        forms[form] = joined(work + "/" + form + "/index.m3u8", work + "/joined_" + form)
                if "ts" in forms and run([tool, "mp4", work + "/ts/index.m3u8", "-o", work + "/b.mp4"])[0] == 0:
                    forms["ts to mp4"] = work + "/b.mp4"
            want = expected(path, video, audio, work) if forms else None
            source = heard = None
            unknown, trouble = False, []
            if forms:
                same = joined(path, work + "/source") if path.endswith(".m3u8") else path
                if path.endswith(".m2ts"):
                    same = None
                if same:
                    source, heard, trouble = play(same, *pick(same), work)
                    # A decoder that makes nothing from the source says nothing about our files.
                    unknown = (source is None or source[1] == 0) and not heard
            for form, made in forms.items():
                picture, sound, said = play(made, *pick(made), work)
                row = {"file": "/".join(path.split("/")[-2:]), "form": form, "pictures": [picture, want[0], source], "sound": [sound, want[1], heard], "said": said}
                if unknown and (picture is None or picture[1] == 0) and not sound:
                    row["note"] = "GStreamer cannot decode the source either"
                    log.write(json.dumps(row) + "\n")
                    cannot += 1
                    continue
                total += 1
                # A decoder of sound may keep the first frame or two for itself, and may double the rate (SBR).
                near = sound is None or any(abs(sound - want[1] * k) <= 2048 * k for k in (1, 2)) or (heard and abs(sound - heard) <= 4096)
                same = (not said or bool(trouble)) and picture in (want[0], source) and near and (sound is None) == (want[1] is None)
                good += same
                log.write(json.dumps(row) + "\n")
                log.flush()
                if not same:
                    print(row["file"], form, "pictures", picture, want[0], source, "sound", sound, want[1], heard, "; ".join(said)[:300], flush=True)
    print("%d of %d play with the same pictures and as much sound; %d more cannot be decoded in GStreamer, and their sources neither" % (good, total, cannot))


main()
