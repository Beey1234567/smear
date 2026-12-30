"""Fetches the clips for the sizes and for the starting states: more_clips.py MEDIA_DIR STATES_DIR

Only the frames that are needed are read. MEDIA_DIR gets ed_8_420 (Elephants Dream, Blender Foundation, CC BY 2.5),
aspen_8_422 (NTIA) and boat_10_420 (Netflix El Fuente, CC BY-NC-ND 4.0). STATES_DIR gets the frames for
tools/start_states.c, which are not used for measuring speed or the sizes in the limits."""
import os, subprocess, sys, urllib.request

BASE = "https://media.xiph.org/video/derf/"
M, S = sys.argv[1], sys.argv[2]


def frames(name, size, first, count):
    """Raw frames of a Y4M file; each stands behind the word FRAME."""
    get = lambda a, b: urllib.request.urlopen(urllib.request.Request(BASE + name, headers={"Range": f"bytes={a}-{b}"})).read()
    head = get(0, 199).index(b"\n") + 1
    d = get(head + (size + 6) * first, head + (size + 6) * (first + count) - 1)
    out = []
    for i in range(count):
        assert d[i * (size + 6):][:6] == b"FRAME\n"
        out.append(d[i * (size + 6) + 6:(i + 1) * (size + 6)])
    return out


def ten(d):
    """Four samples of 8 bits become one of 10."""
    return subprocess.run("ffmpeg -v error -f rawvideo -pix_fmt yuv420p -s 3840x2160 -i - -vf scale=1920:1080:flags=area+accurate_rnd+full_chroma_int -pix_fmt yuv422p10le -f rawvideo -".split(), input=d, capture_output=True, check=True).stdout


def write(path, parts):
    with open(path, "wb") as f:
        f.writelines(parts)
    print(path, os.path.getsize(path), flush=True)


os.makedirs(M, exist_ok=True), os.makedirs(S, exist_ok=True)
ed = frames("y4m/elephants_dream_1080p24.y4m", 3110400, 3000, 48)
write(f"{M}/ed_8_420.yuv", ed)
write(f"{S}/ed_8_420.yuv", ed[5:6])
aspen = frames("y4m/aspen_1080p.y4m", 4147200, 100, 48)
write(f"{M}/aspen_8_422.yuv", aspen)
write(f"{S}/aspen_8_422.yuv", aspen[5:6])
boat = []
for d in frames("ElFuente/Netflix_Boat_4096x2160_60fps_10bit_420.y4m", 26542080, 0, 23):
    boat.append(subprocess.run("ffmpeg -v error -f rawvideo -pix_fmt yuv420p10le -s 4096x2160 -i - -vf crop=1920:1080:900:600 -f rawvideo -".split(), input=d, capture_output=True, check=True).stdout)
write(f"{M}/boat_10_420.yuv", boat)
write(f"{S}/boat_10_420.yuv", boat[5:6])
write(f"{S}/blue_sky_8_420.yuv", frames("y4m/blue_sky_1080p25.y4m", 3110400, 50, 1))
for n in ("ducks_take_off", "in_to_tree"):
    write(f"{S}/{n}_8_420.yuv", [frames(f"y4m/{n}_1080p50.y4m", 3110400, i, 1)[0] for i in (60, 300)])
    write(f"{S}/{n}_10_422.yuv", [ten(frames(f"y4m/{n}_2160p50.y4m", 12441600, i, 1)[0]) for i in (60, 300)])
