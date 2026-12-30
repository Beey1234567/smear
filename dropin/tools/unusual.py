#!/usr/bin/env python3
"""Files unlike those of small_media.py, and the usual commands on them: unusual.py SMEAR FOLDER

Other profiles, colours, rates, shapes, roles, tags, brands and encoders' settings, all made by ffmpeg in FOLDER unless they are there. compare.py's rules decide, for the text on standard error
too. These files were made after the program was finished; the first run found what the lists had not (docs/dropin.md, "What was compared").
"""
import os, shlex, subprocess, sys, tempfile

tool, media = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
FF = os.environ.get("FFMPEG", "ffmpeg")
# One file on each line: the words behind the global options. Some are made of others above them.
FILES = r'''
-f lavfi -i testsrc2=s=640x360:d=4:r=24000/1001 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -profile:v baseline -c:a aac v01.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=50 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -profile:v main -c:a aac -ar 32000 v02.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=15 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -ac 2 v03.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -pix_fmt yuv420p -colorspace smpte170m -color_primaries bt470bg -color_trc smpte170m -c:a aac v04.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=60000/1001 -f lavfi -i sine=440:d=4:r=48000 -c:v libx265 -x265-params log-level=none -pix_fmt yuv420p10le -tag:v hvc1 -c:a aac v05.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=25 -f lavfi -i sine=440:d=4:r=48000 -c:v libx265 -x265-params log-level=none -colorspace bt2020nc -color_primaries bt2020 -color_trc smpte2084 -pix_fmt yuv420p10le -c:a aac v06.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=12.5 -f lavfi -i "sine=440:d=4:r=48000,aformat=channel_layouts=5.1" -c:v libx264 -pix_fmt yuv422p -c:a aac v07.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -bsf:v h264_metadata=sample_aspect_ratio=0/1 -c:a aac v08.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a libopus v09.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a ac3 v10.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -metadata title="A \"b\" ü" -metadata comment="c" -metadata album_artist=x -metadata track=3/9 -metadata genre=Film -metadata date=2020 v11.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -metadata:s:v language=fre -metadata:s:a title=Main -metadata:s:v handler_name=Cam v12.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=29.97 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -video_track_timescale 90000 v13.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac v14.mov
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -movflags +faststart -metadata creation_time=2023-01-02T03:04:05Z v15.mov
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -metadata title=T v16.mkv
-f lavfi -i testsrc2=s=640x360:d=4:r=24000/1001 -f lavfi -i sine=440:d=4:r=48000 -c:v libx265 -x265-params log-level=none -c:a libopus v17.mkv
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a flac v18.mkv
-f lavfi -i "testsrc2=s=641x361:r=30:d=4,format=yuv444p" -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac v19.mp4
-f lavfi -i "testsrc2=s=720x576:r=25:d=4,setsar=16/11" -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -pix_fmt yuv420p -c:a aac v20.mp4
-display_rotation 90 -i v03.mp4 -c copy r90.mp4
-display_rotation 180 -i v03.mp4 -c copy r180.mp4
-display_rotation 270 -i v03.mp4 -c copy r270.mp4
-i v16.mkv -c copy v21.mp4
-i v13.mp4 -c copy -t 1.234 v22.mp4
-ss 1.3 -i v01.mp4 -c copy v23.mp4
-i v03.mp4 -i v03.mp4 -map 0:v -map 1:v -map 0:a -c copy v24.mp4
-f lavfi -i sine=440:d=5:r=44100 -ac 2 -b:a 320k s01.mp3
-f lavfi -i sine=440:d=5:r=44100 -ac 2 -b:a 128k -abr 1 s02.mp3
-f lavfi -i sine=440:d=5:r=44100 -ac 2 -write_xing 0 -b:a 192k s03.mp3
-f lavfi -i sine=440:d=5:r=44100 -ac 2 -id3v2_version 3 -metadata title=Hi -metadata album=B s04.mp3
-f lavfi -i sine=440:d=5:r=44100 -ar 24000 -b:a 48k s05.mp3
-f lavfi -i sine=440:d=5:r=44100 -ac 2 -joint_stereo 0 s06.mp3
-f lavfi -i sine=440:d=5:r=44100 -ar 96000 -sample_fmt s32 s07.flac
-f lavfi -i sine=440:d=5:r=44100 -metadata track=2 -metadata disc=1 -metadata album_artist=Q -metadata comment=zz s08.flac
-f lavfi -i sine=440:d=5:r=44100 -ar 8000 s09.wav
-f lavfi -i sine=440:d=5:r=44100 -c:a pcm_f32le -ac 2 -ar 96000 s10.wav
-f lavfi -i sine=440:d=5:r=44100 -c:a pcm_s24le s11.wav
-f lavfi -i sine=440:d=5:r=44100 -metadata title=t -metadata track=4 -metadata genre=g s12.wav
-f lavfi -i sine=440:d=5:r=44100 -c:a libopus -b:a 32k s13.opus
-f lavfi -i sine=440:d=5:r=44100 -c:a libopus -metadata title=x -metadata track=1 -ac 2 s14.ogg
-f lavfi -i sine=440:d=5:r=44100 -c:a libvorbis -q:a 9 -ac 2 s15.ogg
-f lavfi -i sine=440:d=5:r=44100 -c:a aac -ar 22050 s16.m4a
-f lavfi -i sine=440:d=5:r=44100 -c:a aac -profile:a aac_low -ac 2 -b:a 256k -metadata track=1/2 -metadata disc=1 s17.m4a
-f lavfi -i sine=440:d=5:r=44100 -ar 32000 -c:a ac3 -b:a 448k -ac 2 s18.ac3
-f lavfi -i sine=440:d=5:r=44100 -ar 48000 -c:a dca -strict -2 -b:a 768k -ac 2 s19.dts
-f lavfi -i testsrc2=s=333x217 -frames:v 1 -pix_fmt rgba p01.png
-f lavfi -i testsrc2=s=300x200 -frames:v 1 -pix_fmt pal8 p02.png
-f lavfi -i testsrc2=s=300x200 -frames:v 1 -pix_fmt yuvj420p p03.jpg
-f lavfi -i testsrc2=s=300x200 -frames:v 1 -pix_fmt yuvj422p p04.jpg
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac w01.mkv
-f lavfi -i testsrc2=s=640x360:d=4:r=25 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -tune zerolatency -c:a aac w02.mkv
-f lavfi -i testsrc2=s=640x360:d=4:r=30000/1001 -f lavfi -i sine=440:d=4:r=48000 -c:v libvpx-vp9 -deadline realtime -c:a libopus w03.webm
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -g 1 -c:a aac w04.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -bf 0 -c:a aac -shortest -metadata description=abc w05.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -c:v libx264 w06.mkv
-f lavfi -i sine=440:d=4:r=48000 -c:a aac w07.mkv
-f lavfi -i testsrc2=s=640x360:d=4:r=1 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac w08.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=119.88 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac w09.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -ar 11025 w10.mp4
-itsoffset 0.4 -f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac w11.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -itsoffset 0.7 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac w12.mp4
-f lavfi -i "testsrc2=s=640x360:d=4:r=30,select='lt(random(1),0.6)'" -f lavfi -i sine=440:d=4:r=48000 -fps_mode vfr -c:v libx264 -c:a aac w13.mp4
-f lavfi -i "testsrc2=s=640x360:d=4:r=30,setpts=PTS+random(2)*0.01/TB" -f lavfi -i sine=440:d=4:r=48000 -fps_mode vfr -c:v libx264 -c:a aac w14.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -movflags use_metadata_tags -metadata foo=bar w15.mp4
-f lavfi -i testsrc2=s=640x360:d=4:r=30 -f lavfi -i sine=440:d=4:r=48000 -c:v libx264 -c:a aac -brand mp42 w16.mp4
-i w01.mkv -c copy w17.mp4
-i w03.webm -c copy w18.mp4
-i w12.mp4 -c copy w19.mkv
-i w01.mkv -map 0:a -map 0:v -c copy w20.mp4
-i w04.mp4 -disposition:a 0 -c copy w21.mp4
-i w04.mp4 -disposition:a default+comment -c copy w22.mkv
-ss 2.37 -i w04.mp4 -c copy w23.mkv
-ss 2.37 -i w17.mp4 -t 1.5 -c copy w24.mp4
'''.strip().splitlines()
FILM = ["-y -i F -c copy o.mp4", "-y -ss 1.1 -i F -t 2 -c copy o.mp4", "-y -i F -vn -c copy o.m4a", "-y -i F -an -c copy o.mov", "-y -i F -c copy -hls_time 2 -hls_list_size 0 o.m3u8", "-y -i F -vn o.wav",
        "-y -ss 1 -i F -frames:v 1 o.png", "-y -i F -vf fps=5,scale=160:-1 o.gif", "-y -i F -vf fps=2 -q:v 3 o%d.jpg", "-y -i F -c copy -movflags +faststart o.mov"]
SOUND = ["-y -i F o.wav", "-y -i F -ar 16000 -ac 1 o.wav", "-y -i F o.flac", "-y -i F -b:a 128k o.m4a", "-y -ss 1 -t 2 -i F -c:a pcm_s24le o.wav", "-hide_banner -i F -af volumedetect -f null -"]
PICTURE = ["-y -i F o.png", "-y -i F o.jpg", "-y -i F -vf scale=100:-1 -q:v 3 o.jpg", "-y -i F -lossless 1 o.webp"]

if not os.path.isdir(media):
    os.makedirs(media)
    for line in FILES:
        subprocess.run([FF, "-v", "error", "-nostdin", "-y", *shlex.split(line)], cwd=media, check=True)
    from PIL import Image
    i = Image.open(os.path.join(media, "p01.png")).convert("RGB").resize((320, 200))
    for name, more in (("p05.jpg", dict(progressive=True)), ("p06.jpg", dict(dpi=(300, 300))), ("p07.jpg", {}), ("p08.png", dict(dpi=(96, 96))), ("p09.webp", dict(quality=70)), ("p10.webp", dict(lossless=True)),
                       ("p11.jpg", dict(subsampling=2, exif=b"Exif\0\0II*\0\x08\0\0\0\0\0\0\0\0\0"))):
        i.save(os.path.join(media, name), **more)
lines = []
for f in sorted(os.listdir(media)):
    e = f.split(".")[-1]
    lines += [l.replace("F", f, 1) for l in (FILM if e in ("mp4", "mov", "mkv", "webm") else PICTURE if e in ("png", "jpg", "webp") else SOUND)]
with tempfile.NamedTemporaryFile("w", suffix=".txt") as t:
    t.write("\n".join(lines) + "\n")
    t.flush()
    sys.exit(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare.py"), tool, media, t.name]).returncode)
