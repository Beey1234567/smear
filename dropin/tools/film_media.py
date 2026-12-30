"""Small generated films of every kind that is decoded here, for lists/decoders.txt and lists/raw.txt. Nothing is loaded from outside."""
V = "testsrc2=s=320x180:r=25:d=5"
M = "mandelbrot=s=322x182:r=24000/1001"
S = "sine=440:d=5:r=48000,aformat=channel_layouts=stereo"
H = ["-c:v", "libx264", "-preset", "veryfast", "-g", "50"]
E = ["-c:v", "libx265", "-preset", "veryfast", "-x265-params", "log-level=none:keyint=50"]
P = ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "400k", "-g", "50"]
O = ["-c:v", "libsvtav1", "-preset", "10", "-crf", "38", "-g", "50", "-svtav1-params", "lp=2"]
A = ["-c:a", "aac", "-aac_pns", "0", "-b:a", "96k"]
Q = ["-c:a", "libopus", "-b:a", "64k"]
F = ["-f", "lavfi", "-i"]
C = ["-c", "copy"]
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
HDR = ["-colorspace", "bt2020nc", "-color_primaries", "bt2020", "-color_trc", "smpte2084", "-color_range", "tv"]
FIELDS = "testsrc2=s=320x180:r=50:d=5,tinterlace=interleave_top"

ROUNDS = [{
    # H.264 with fields, 10 bits, 4:2:2
    "h_tff.mp4": [*F, FIELDS + ",setfield=tff", *F, S, *H, "-pix_fmt", "yuv420p", "-flags", "+ilme+ildct", "-x264-params", "tff=1", *A],
    "h_bff.mp4": [*F, FIELDS + ",setfield=bff", *H, "-pix_fmt", "yuv420p", "-flags", "+ilme+ildct", "-x264-params", "bff=1"],
    "h_10.mp4": [*F, V, *F, S, *H, "-pix_fmt", "yuv420p10le", *A],
    "h_422.mp4": [*F, V, *H, "-pix_fmt", "yuv422p", *BT709],
    "h_42210.mov": [*F, M, "-t", "4", *H, "-pix_fmt", "yuv422p10le"],
    "h_8.mp4": [*F, V, *F, S, *H, "-pix_fmt", "yuv420p", "-bf", "3", *A],
    # For a live stream
    "tv.mp4": [*F, "testsrc2=s=160x90:r=25:d=20", *F, "sine=440:d=20:r=48000,aformat=channel_layouts=stereo", *H[:-2], "-g", "25", "-pix_fmt", "yuv420p", *A],
    # HEVC
    "x_8.mp4": [*F, V, *F, S, *E, "-pix_fmt", "yuv420p", "-tag:v", "hvc1", *A],
    "x_10.mp4": [*F, M, "-t", "4", *E, "-pix_fmt", "yuv420p10le", *HDR],
    "x_709.mov": [*F, "testsrc2=s=192x108:r=30:d=4", *E, "-pix_fmt", "yuv420p", "-tag:v", "hvc1", *BT709],
    # VP9
    "v_8.webm": [*F, V, *F, S, *P, "-pix_fmt", "yuv420p", *Q],
    "v_10.webm": [*F, M, "-t", "4", *P, "-pix_fmt", "yuv420p10le"],
    "v_8.mp4": [*F, V, *P, "-pix_fmt", "yuv420p"],
    "v_709.webm": [*F, V, *P, "-pix_fmt", "yuv420p", *BT709],
    # AV1
    "a_8.mp4": [*F, V, *F, S, *O, "-pix_fmt", "yuv420p", *A],
    "a_10.mkv": [*F, M, "-t", "4", *O, "-pix_fmt", "yuv420p10le"],
    "a_8.webm": [*F, V, *F, S, *O, "-pix_fmt", "yuv420p", *Q],
    "a_709.mp4": [*F, V, *O, "-pix_fmt", "yuv420p", *BT709],
    # Left to ffmpeg
    "h_444.mp4": [*F, V, *H, "-pix_fmt", "yuv444p"],
    "x_422.mp4": [*F, V, *E, "-pix_fmt", "yuv422p10le"],
    "v_444.webm": [*F, V, *P, "-pix_fmt", "yuv444p"],
    "p2.mp4": [*F, V, "-c:v", "mpeg4", "-q:v", "4"],
    "odd.webm": [*F, "testsrc2=s=321x181:r=25:d=2", *P, "-pix_fmt", "yuv420p"],
}, {
    "tv.m3u8": ["-i", "{tv.mp4}", *C, "-f", "hls", "-hls_time", "1", "-hls_playlist_type", "vod"],
    "h_8.mkv": ["-i", "{h_8.mp4}", *C],
    "h_10.mkv": ["-i", "{h_10.mp4}", *C],
    "h_tff.mkv": ["-i", "{h_tff.mp4}", *C],
    "x_8.mkv": ["-i", "{x_8.mp4}", *C],
    "x_10.mkv": ["-i", "{x_10.mp4}", *C],
    "v_10.mp4": ["-i", "{v_10.webm}", *C],
    "late.webm": ["-i", "{v_8.webm}", "-itsoffset", "1", "-i", "{v_709.webm}", "-map", "0:a", "-map", "1:v", *C],
    "cut.mkv": ["-ss", "1.3", "-i", "{h_8.mp4}", *C],
    "cut.mp4": ["-ss", "1.3", "-i", "{x_8.mp4}", *C],
    "turned.mp4": ["-display_rotation", "90", "-i", "{x_8.mp4}", *C],
}]
