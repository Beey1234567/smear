#!/usr/bin/env python3
"""Cuts the clips for the speed runs from the films, at key frames and without encoding the pictures again.

    python3 -I make_clips.py FILMS_DIR OUT_DIR

The sound of the films is in several forms; every clip gets AAC sound with two channels, as most videos have. The clips `tune-*` were used while
the program was made. The clips `hd-*` and `uhd-*` were not looked at before the final runs. docs/convert.md names the films and their terms.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

films, out = sys.argv[1], sys.argv[2]
BUNNY = "bbb1080/big_buck_bunny_1080p_h264.mov"
SUN = "sun1080/bbb_sunflower_1080p_30fps_normal.mp4"
SUN4 = "sun2160/bbb_sunflower_2160p_30fps_normal.mp4"
# The Matroska files, copied to MP4: ffmpeg -i IN.mkv -map 0:v:0 -map 0:a:0 -sn -dn -map_chapters -1 -c copy OUT.mp4
SINTEL = "sintel1080/sintel1080.mp4"
SINTEL4 = "sintel4k/sintel4k.mp4"
# Name, film, start in seconds, pictures. Tears of Steel is left out: its soundtrack may not be changed (CC BY-ND 3.0).
CLIPS = [
    ("tune-hd-bunny", BUNNY, 100, 400), ("tune-hd-sintel", SINTEL, 120, 400), ("tune-hd-sun", SUN, 60, 400),
    ("tune-uhd-sintel", SINTEL4, 120, 160), ("tune-uhd-sun", SUN4, 200, 160),
    ("hd-bunny-a", BUNNY, 220, 480), ("hd-bunny-b", BUNNY, 430, 480), ("hd-sintel-a", SINTEL, 300, 480), ("hd-sintel-b", SINTEL, 560, 480),
    ("hd-sun-a", SUN, 320, 480), ("hd-sun-b", SUN, 500, 480),
    ("uhd-sintel-a", SINTEL4, 300, 200), ("uhd-sintel-b", SINTEL4, 560, 200), ("uhd-sintel-c", SINTEL4, 430, 200),
    ("uhd-sun-a", SUN4, 330, 200), ("uhd-sun-b", SUN4, 480, 200), ("uhd-sun-c", SUN4, 90, 200),
]


def key_frame(film, start):
    """The time of the first key frame from `start` on, so that no hidden pictures come before the first one."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-read_intervals", "%d%%+30" % start, "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", film],
                       capture_output=True, text=True, check=True)
    times = [float(x.split(",")[0]) for x in p.stdout.split("\n") if ",K" in x]
    return min(t for t in times if t >= start)


def cut(clip):
    name, film, start, frames = clip
    path = os.path.join(out, name + ".mp4")
    if os.path.exists(path):
        return name
    film = os.path.join(films, film)
    start = str(key_frame(film, start) + 0.002)
    ffmpeg = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
    # One after the other: in one command some clips lost their sound.
    subprocess.run(ffmpeg + ["-ss", start, "-i", film, "-map", "0:v:0", "-c", "copy", "-frames:v", str(frames), "-map_chapters", "-1", path + ".v.mp4"], check=True)
    subprocess.run(ffmpeg + ["-ss", start, "-i", film, "-map", "0:a:0", "-t", str(frames / (30 if "sun" in name else 24)), "-c:a", "aac", "-ac", "2", "-b:a", "160k", "-map_chapters", "-1", path + ".a.mp4"], check=True)
    subprocess.run(ffmpeg + ["-i", path + ".v.mp4", "-i", path + ".a.mp4", "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-video_track_timescale", "24000", "-movflags", "+faststart", path], check=True)
    os.remove(path + ".v.mp4")
    os.remove(path + ".a.mp4")
    return name


os.makedirs(out, exist_ok=True)
with ThreadPoolExecutor(4) as pool:
    for done in pool.map(cut, CLIPS):
        print(done, flush=True)
