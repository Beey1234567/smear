"""What the check scripts share: running programs, reading playlists, and lists of packets."""
import json
import os
import re
import subprocess


def run(cmd, limit=300):
    """Runs a program and returns its exit status, output and errors. -1 stands for too much time."""
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=limit)
    except subprocess.TimeoutExpired:
        return -1, b"", b"timeout"
    return p.returncode, p.stdout, p.stderr


def tail(err):
    text = err.decode("utf8", "replace").strip().split("\n")
    return " / ".join(text[-3:])


def streams(path):
    code, out, _ = run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path])
    if code != 0:
        return []
    found = json.loads(out or b"{}").get("streams", [])
    # A file with a program lists its streams twice in some versions.
    seen = {}
    for s in found:
        seen.setdefault(s["index"], s)
    return [seen[i] for i in sorted(seen)]


def pick(path):
    """The first H.264 or HEVC stream and the first AAC stream."""
    video = audio = None
    for s in streams(path):
        cover = s.get("disposition", {}).get("attached_pic")
        if s.get("codec_type") == "video" and s.get("codec_name") in ("h264", "hevc") and not video and not cover:
            video = s
        if s.get("codec_type") == "audio" and s.get("codec_name") == "aac" and not audio:
            audio = s
    return video, audio


def packets(path, stream):
    """Packets of a stream with times in seconds: (pts, dts, duration, key, hash). The hash leaves out
    parameter sets and delimiters, which a container may add or drop."""
    code, out, err = run(["ffprobe", "-v", "error", "-select_streams", str(stream["index"]), "-show_packets",
                          "-show_entries", "packet=pts_time,dts_time,duration_time,flags,size", "-of", "json", path])
    if code != 0:
        raise RuntimeError("ffprobe: " + tail(err))
    rows = json.loads(out)["packets"]
    cmd = ["ffmpeg", "-v", "error", "-copyts", "-i", path, "-map", "0:%d" % stream["index"], "-c", "copy"]
    if stream["codec_name"] == "h264":
        cmd += ["-bsf:v", "h264_mp4toannexb,filter_units=remove_types=7|8|9"]
    if stream["codec_name"] == "hevc":
        cmd += ["-bsf:v", "hevc_mp4toannexb,filter_units=remove_types=32|33|34|35"]
    code, out, err = run(cmd + ["-f", "framemd5", "-"])
    hashes = [l.split(b",")[5].strip().decode() for l in out.split(b"\n") if l and not l.startswith(b"#")]

    def number(x):
        return float(x) if x not in (None, "N/A") else None
    result = []
    for i, r in enumerate(rows):
        result.append((number(r.get("pts_time")), number(r.get("dts_time")), number(r.get("duration_time")),
                       "K" in r.get("flags", ""), hashes[i] if len(hashes) == len(rows) else None))
    return result


def playlist(path):
    """The lengths and the files of a playlist."""
    lengths, files, tags = [], [], []
    for line in open(path, encoding="utf8"):
        line = line.strip()
        if line.startswith("#EXTINF:"):
            lengths.append(float(re.match(r"#EXTINF:([0-9.]+)", line).group(1)))
        elif line.startswith("#"):
            tags.append(line)
        elif line:
            files.append(os.path.join(os.path.dirname(path), line))
    return lengths, files, tags


def joined(path, out, only=None):
    """All segments of a playlist, or one of them, in one file behind the initialization segment."""
    _, files, tags = playlist(path)
    # Segments that are ranges of one file name it again and again.
    files = [f for i, f in enumerate(files) if i == 0 or f != files[i - 1]] if only is None else files
    maps = [re.search(r'URI="([^"]+)"', t).group(1) for t in tags if t.startswith("#EXT-X-MAP")]
    head = [os.path.join(os.path.dirname(path), m) for m in maps]
    out += ".mp4" if head else ".ts"
    with open(out, "wb") as f:
        for name in head + (files if only is None else [files[only]]):
            with open(name, "rb") as part:
                f.write(part.read())
    return out


def decoded(path, stream):
    """Hashes of all decoded pictures or of the whole sound, and what the decoder complained about."""
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-map", "0:%d" % stream["index"]]
    if stream["codec_type"] == "video":
        cmd += ["-fps_mode", "passthrough", "-f", "framemd5", "-"]
    else:
        cmd += ["-f", "md5", "-"]
    _, out, err = run(cmd)
    if stream["codec_type"] == "video":
        out = [l.split(b",")[-1].strip().decode() for l in out.split(b"\n") if l and not l.startswith(b"#")]
    return out, tail(err)
