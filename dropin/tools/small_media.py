"""Small generated files for check.py: every kind that dropin/ takes, and kinds that it must leave to ffmpeg. Nothing is loaded from outside."""
import os, subprocess
from concurrent.futures import ThreadPoolExecutor

FF = os.environ.get("FFMPEG", "ffmpeg")
V = "testsrc2=s=320x180:r=25:d=8"
A = "sine=440:d=8:r=48000,aformat=channel_layouts=stereo"
X = ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
C = ["-c:a", "aac", "-aac_pns", "0", "-b:a", "96k"]

# name: arguments behind the global options; `{x}` is a file of the same folder that was made in an earlier round.
ROUNDS = [{
    "a.mp4": ["-f", "lavfi", "-i", V, "-f", "lavfi", "-i", A, *X, "-g", "50", "-bf", "2", *C],
    "b.mp4": ["-f", "lavfi", "-i", "mandelbrot=s=322x182:r=30000/1001", "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.1:d=9:seed=3", "-t", "9", *X, "-g", "90", "-bf", "3", "-b_strategy", "0", *C, "-metadata", "title=A title", "-metadata", "artist=Somebody", "-metadata:s:a", "language=deu"],
    "nob.mp4": ["-f", "lavfi", "-i", "testsrc=s=192x108:r=10:d=6", "-f", "lavfi", "-i", "sine=300:d=6:r=44100", *X, "-g", "20", "-bf", "0", *C],
    "silent.mp4": ["-f", "lavfi", "-i", V, *X, "-g", "30"],
    "vfr.mp4": ["-f", "lavfi", "-i", V + ",select='not(mod(n,3))+gt(n,100)'", "-fps_mode", "vfr", *X, "-g", "25"],
    "hevc.mp4": ["-f", "lavfi", "-i", V, "-f", "lavfi", "-i", A, "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "log-level=none", "-tag:v", "hvc1", *C],
    "tall.mp4": ["-f", "lavfi", "-i", "testsrc2=s=180x320:r=25:d=5", "-f", "lavfi", "-i", "sine=500:d=5", *X, *C],
    "full.mp4": ["-f", "lavfi", "-i", "testsrc2=s=256x144:r=25:d=4", "-vf", "scale=out_range=full:out_color_matrix=bt709", *X, "-color_range", "pc", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"],
    "wide.mp4": ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=25:d=3", *X],
    "sar.mp4": ["-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=3,setsar=4/3", *X],
    "ten.mp4": ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=3", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p10le"],
    "s444.mp4": ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=2", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv444p"],
    "lace.mp4": ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=50:d=3", "-vf", "interlace", *X, "-flags", "+ilme+ildct"],
    "m2.mp4": ["-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=3", "-c:v", "mpeg4", "-q:v", "4"],
    "s16.wav": ["-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.3:d=6:c=pink:seed=1,aformat=channel_layouts=stereo", "-metadata", "title=Pink", "-metadata", "artist=Noise"],
    "mono.wav": ["-f", "lavfi", "-i", "sine=1000:d=5:r=48000"],
    "s24.wav": ["-f", "lavfi", "-i", "sine=700:d=5:r=48000,aformat=channel_layouts=stereo", "-c:a", "pcm_s24le"],
    "f32.wav": ["-f", "lavfi", "-i", "sine=700:d=5:r=48000,volume=0.9", "-c:a", "pcm_f32le"],
    "u8.wav": ["-f", "lavfi", "-i", "sine=700:d=3:r=22050", "-c:a", "pcm_u8"],
    "low.wav": ["-f", "lavfi", "-i", "sine=300:d=4:r=16000"],
    "six.wav": ["-f", "lavfi", "-i", "sine=300:d=3:r=48000,aformat=channel_layouts=5.1"],
    "p.png": ["-f", "lavfi", "-i", "testsrc2=s=640x360", "-frames:v", "1", "-pix_fmt", "rgb24"],
    "rgba.png": ["-f", "lavfi", "-i", "testsrc2=s=200x120,format=rgba,colorchannelmixer=aa=0.5", "-frames:v", "1"],
    "gray.png": ["-f", "lavfi", "-i", "testsrc2=s=300x200", "-frames:v", "1", "-pix_fmt", "gray"],
    "p.jpg": ["-f", "lavfi", "-i", "mandelbrot=s=640x426", "-frames:v", "1", "-q:v", "3"],
    "p444.jpg": ["-f", "lavfi", "-i", "mandelbrot=s=321x213", "-frames:v", "1", "-q:v", "3", "-pix_fmt", "yuvj444p"],
    "p.webp": ["-f", "lavfi", "-i", "mandelbrot=s=640x426", "-frames:v", "1", "-c:v", "libwebp", "-q:v", "80"],
    "less.webp": ["-f", "lavfi", "-i", "mandelbrot=s=200x150", "-frames:v", "1", "-c:v", "libwebp", "-lossless", "1"],
    "p.gif": ["-f", "lavfi", "-i", "testsrc=s=160x120:r=10:d=2"],
}, {
    "a.mov": ["-i", "{a.mp4}", "-c", "copy"],
    "b.mov": ["-i", "{b.mp4}", "-c", "copy", "-metadata", "comment=Yes", "-metadata", "album=Some"],
    "a.mkv": ["-i", "{a.mp4}", "-c", "copy"],
    "b.mkv": ["-i", "{b.mp4}", "-c", "copy"],
    "a.ts": ["-i", "{a.mp4}", "-c", "copy"],
    "b.ts": ["-i", "{b.mp4}", "-c", "copy"],
    "a.m3u8": ["-i", "{a.mp4}", "-c", "copy", "-f", "hls", "-hls_time", "2", "-hls_playlist_type", "vod"],
    "hevc.mkv": ["-i", "{hevc.mp4}", "-c", "copy"],
    "cut.mp4": ["-ss", "3", "-i", "{a.mp4}", "-c", "copy"],
    "late.mp4": ["-itsoffset", "1", "-i", "{a.mp4}", "-i", "{a.mp4}", "-map", "0:v", "-map", "1:a", "-c", "copy"],
    "frag.mp4": ["-i", "{a.mp4}", "-c", "copy", "-movflags", "frag_keyframe+empty_moov"],
    "turned.mp4": ["-display_rotation", "90", "-i", "{tall.mp4}", "-c", "copy"],
    "two.mp4": ["-i", "{a.mp4}", "-i", "{nob.mp4}", "-map", "0", "-map", "1:a", "-c", "copy"],
    "chap.mp4": ["-i", "{a.mp4}", "-i", "{chapters.txt}", "-map_metadata", "1", "-c", "copy"],
    "subs.mp4": ["-i", "{a.mp4}", "-i", "{words.srt}", "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text"],
    "place.mp4": ["-i", "{a.mp4}", "-c", "copy", "-metadata", "location=+27.5916+086.5640/", "-metadata", "title=Up here"],
    "synopsis.mp4": ["-i", "{a.mp4}", "-c", "copy", "-metadata", "synopsis=A long story"],
    "born.mp4": ["-i", "{a.mp4}", "-c", "copy", "-metadata", "creation_time=2024-05-06T07:08:09Z"],
    "vp9.webm": ["-i", "{a.mp4}", "-t", "4", "-c:v", "libvpx-vp9", "-b:v", "200k", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus"],
    "a.m4a": ["-i", "{s16.wav}", *C],
    "noise.m4a": ["-i", "{s16.wav}", "-c:a", "aac", "-b:a", "128k"],
    "mono.m4a": ["-i", "{mono.wav}", *C],
    "a.mp3": ["-i", "{s16.wav}", "-b:a", "128k"],
    "vbr.mp3": ["-i", "{s16.wav}", "-q:a", "3", "-metadata", "genre=Rock", "-metadata", "comment=Fine"],
    "mono.mp3": ["-i", "{mono.wav}", "-b:a", "64k"],
    "low.mp3": ["-i", "{low.wav}", "-b:a", "32k"],
    "a.flac": ["-i", "{s16.wav}"],
    "s24.flac": ["-i", "{s24.wav}"],
    "a.opus": ["-i", "{s16.wav}", "-c:a", "libopus", "-b:a", "64k"],
    "a.ogg": ["-i", "{s16.wav}", "-c:a", "libvorbis"],
    "a.aac": ["-i", "{a.mp4}", "-vn", "-c:a", "copy"],
    "a.ac3": ["-i", "{a.mp4}", "-vn", "-c:a", "ac3"],
    "one.ogg": ["-i", "{mono.wav}", "-c:a", "libvorbis"],
    "one.ac3": ["-i", "{mono.wav}", "-c:a", "ac3", "-b:a", "96k"],
    "six.ac3": ["-i", "{six.wav}", "-c:a", "ac3"],
    "a.eac3": ["-i", "{a.mp4}", "-vn", "-c:a", "eac3"],
    "a.dts": ["-i", "{a.mp4}", "-vn", "-ac", "2", "-c:a", "dca", "-strict", "-2"],
    "six.dts": ["-i", "{six.wav}", "-c:a", "dca", "-strict", "-2"],
}, {
    "cover.mp3": ["-i", "{a.mp3}", "-i", "{p.jpg}", "-map", "0", "-map", "1", "-c", "copy", "-disposition:v", "attached_pic"],
    "cover.m4a": ["-i", "{a.m4a}", "-i", "{p.jpg}", "-map", "0", "-map", "1", "-c", "copy", "-disposition:v", "attached_pic"],
}]


def run(rounds, out):
    """Makes the files of a table such as ROUNDS."""
    os.makedirs(out, exist_ok=True)
    p = lambda n: os.path.join(out, n)

    def one(x):
        a = [p(w[1:-1]) if w.startswith("{") else w for w in x[1]]
        subprocess.run([FF, "-v", "error", "-nostdin", "-y", *a, p(x[0])], check=True)
    for r in rounds:
        with ThreadPoolExecutor(4) as e:
            list(e.map(one, r.items()))


def make(out):
    os.makedirs(out, exist_ok=True)
    p = lambda n: os.path.join(out, n)
    open(p("words.srt"), "w").write("1\n00:00:01,000 --> 00:00:03,000\nHello\n\n2\n00:00:04,000 --> 00:00:05,000\nAgain\n")
    open(p("chapters.txt"), "w").write(";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1\nSTART=0\nEND=4\ntitle=One\n[CHAPTER]\nTIMEBASE=1/1\nSTART=4\nEND=8\ntitle=Two\n")
    open(p("list.txt"), "w").write("file 'a.mp4'\nfile 'cut.mp4'\n")
    open(p("twice.txt"), "w").write("file a.mp4\nfile a.mp4\nfile a.mp4\n")
    open(p("mixed.txt"), "w").write("file 'a.mp4'\nfile 'nob.mp4'\n")
    open(p("trash.mp4"), "wb").write(bytes(range(256)) * 40)
    open(p("empty.mp3"), "wb").close()
    run(ROUNDS, out)
    d = open(p("a.mp4"), "rb").read()
    open(p("short.mp4"), "wb").write(d[: len(d) * 2 // 3])
    d = open(p("a.mp3"), "rb").read()
    open(p("hurt.mp3"), "wb").write(d[:20000] + bytes(3000) + d[23000:])
