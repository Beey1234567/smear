"""Prints the commands of one timing table for timing.py: commands.py BBRESAMPLE DIR TABLE

search    ffmpeg's options, one hour of 48 kHz stereo (hour.wav) to 16 kHz mono, one processor
search2   the same, around the best of them
one       the same job, the best of them, sox and bbresample, one processor
four      the same with all processors, and ffmpeg in four parts
mp4       the whole job from AAC in MP4 (hour.mp4)
mp4one    the same on one processor
rates     other rates and formats, all processors
short     fifty clips of 10 s, one after the other (clip.wav)"""
import sys

BB, D, TABLE = sys.argv[1:4]
F = "ffmpeg -v error -nostdin -y"
BIG = "-max_size 1048576"
O = f"{D}/o.wav"
C1 = "taskset -c 1 "
rows = []


def add(name, cmd, out=O):
    rows.append((name, out, cmd))


def parts(source, filt, n=4, sec=3600, join=True, inp=""):
    p = " & ".join(f"{F} {inp} -ss {i * sec // n} -t {sec // n} -i {source} {filt} -f s16le {D}/p{i}.raw" for i in range(n))
    w = f"{{ {p} & wait; }}"
    if join:
        size = sec * 16000 * 2
        # The header by hand, then the parts behind it.
        w += (f" && {{ python3 -I -c \"import struct,sys; sys.stdout.buffer.write(b'RIFF'+struct.pack('<I',{size}+36)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,1,16000,32000,2,16)"
              f"+b'data'+struct.pack('<I',{size}))\"; cat {' '.join(f'{D}/p{i}.raw' for i in range(n))}; }} > {O}")
    return w


PARTS = " ".join([O] + [f"{D}/p{i}.raw" for i in range(4)])
IN = f"-i {D}/hour.wav"
OWN = "-af aresample=16000:ochl=mono"
SMALL = "-max_size 65536"
# The fastest way found: mix first, read in pieces of 64 KB.
PAN = "pan=mono|c0=0.5*c0+0.5*c1,aresample=16000"
if TABLE == "search":
    add("usual", C1 + f"{F} {IN} -ar 16000 -ac 1 {O}")
    add("packets 64 KB", C1 + f"{F} -max_size 65536 {IN} -ar 16000 -ac 1 {O}")
    add("packets 256 KB", C1 + f"{F} -max_size 262144 {IN} -ar 16000 -ac 1 {O}")
    add("packets 1 MB", C1 + f"{F} {BIG} {IN} -ar 16000 -ac 1 {O}")
    add("raw input", C1 + f"{F} -f s16le -ar 48000 -ac 2 {IN} -ar 16000 -ac 1 {O}")
    add("packets 1 MB, raw output", C1 + f"{F} {BIG} {IN} -ar 16000 -ac 1 -f s16le {O}")
    add("packets 1 MB, one thread", C1 + f"{F} -threads 1 -filter_threads 1 {BIG} {IN} -ar 16000 -ac 1 -threads 1 {O}")
    add("packets 1 MB, s16p inside", C1 + f"{F} {BIG} {IN} {OWN}:internal_sample_fmt=s16p {O}")
    add("packets 1 MB, not exact", C1 + f"{F} {BIG} {IN} {OWN}:exact_rational=0:linear_interp=0 {O}")
    add("packets 1 MB, pan first", C1 + f"{F} {BIG} {IN} -af 'pan=mono|c0=0.5*c0+0.5*c1,aresample=16000' {O}")
    add("packets 1 MB, filter 64", C1 + f"{F} {BIG} {IN} {OWN}:filter_size=64 {O}")
    add("packets 1 MB, filter 128", C1 + f"{F} {BIG} {IN} {OWN}:filter_size=128 {O}")
    add("packets 1 MB, soxr", C1 + f"{F} {BIG} {IN} {OWN}:resampler=soxr {O}")
    add("packets 1 MB, soxr 16", C1 + f"{F} {BIG} {IN} {OWN}:resampler=soxr:precision=16 {O}")
    add("copy only", C1 + f"{F} {BIG} {IN} -c copy {O}")
elif TABLE == "search2":
    for kb in (16, 32, 64, 128, 256):
        add(f"pan first, packets {kb} KB", C1 + f"{F} -max_size {kb * 1024} {IN} -af '{PAN}' {O}")
    add("pan first, s16p inside, 64 KB", C1 + f"{F} {SMALL} {IN} -af '{PAN}:internal_sample_fmt=s16p' {O}")
    add("pan first, raw output, 64 KB", C1 + f"{F} {SMALL} {IN} -af '{PAN}' -f s16le {O}")
    add("pan first, one thread, 64 KB", C1 + f"{F} -threads 1 -filter_threads 1 {SMALL} {IN} -af '{PAN}' -threads 1 {O}")
    add("pan first, soxr, 64 KB", C1 + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr' {O}")
    add("pan first, soxr 16, 64 KB", C1 + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr:precision=16' {O}")
    add("pan first, filter 64, 64 KB", C1 + f"{F} {SMALL} {IN} -af '{PAN}:filter_size=64' {O}")
    add("soxr, 64 KB", C1 + f"{F} {SMALL} {IN} {OWN}:resampler=soxr {O}")
    add("bbresample", C1 + f"{BB} {D}/hour.wav --rate 16000 --channels 1 -o {O}")
elif TABLE in ("one", "four"):
    pre = C1 if TABLE == "one" else ""
    add("bbresample", pre + f"{BB} {D}/hour.wav --rate 16000 --channels 1 -o {O}")
    add("ffmpeg usual", pre + f"{F} {IN} -ar 16000 -ac 1 {O}")
    add("ffmpeg fastest", pre + f"{F} {SMALL} {IN} -af '{PAN}' {O}")
    add("ffmpeg fastest, soxr", pre + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr' {O}")
    add("ffmpeg fastest, soxr 16", pre + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr:precision=16' {O}")
    if TABLE == "four":
        add("ffmpeg fastest, held on one processor", C1 + f"{F} {SMALL} {IN} -af '{PAN}' {O}")
        add("the same, soxr", C1 + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr' {O}")
        add("the same, soxr 16", C1 + f"{F} {SMALL} {IN} -af '{PAN}:resampler=soxr:precision=16' {O}")
    add("sox", pre + f"sox {D}/hour.wav -c 1 -r 16000 {O}")
    if TABLE == "four":
        add("ffmpeg in four parts", parts(f"{D}/hour.wav", f"-af '{PAN}'", join=False, inp=SMALL), PARTS)
        add("ffmpeg in four parts, joined", parts(f"{D}/hour.wav", f"-af '{PAN}'", inp=SMALL), PARTS)
        add("bbresample to f32", f"{BB} {D}/hour.wav --rate 16000 --channels 1 --format f32 -o {O}")
        add("ffmpeg fastest to f32", f"{F} {SMALL} {IN} -ar 16000 -ac 1 -c:a pcm_f32le {O}")
elif TABLE in ("mp4", "mp4one"):
    pre = C1 if TABLE == "mp4one" else ""
    M = f"-i {D}/hour.mp4 -vn"
    raw = f"--in-rate 48000 --in-channels 2 --rate 16000 --channels 1 --format s16 - -o {O}"
    add("ffmpeg alone", pre + f"{F} {M} -ar 16000 -ac 1 {O}")
    add("ffmpeg alone, mixing first", pre + f"{F} {M} -af '{PAN}' {O}")
    add("ffmpeg alone, soxr", pre + f"{F} {M} {OWN}:resampler=soxr {O}")
    add("ffmpeg, decoding only", pre + f"{F} {M} -f null -")
    add("ffmpeg s16 | bbresample", f"{pre}{F} {M} -f s16le - | {pre}{BB} --in-format s16 {raw}")
    add("ffmpeg f32 | bbresample", f"{pre}{F} {M} -c:a pcm_f32le -f f32le - | {pre}{BB} --in-format f32 {raw}")
    if TABLE == "mp4":
        add("ffmpeg alone, mixing first, one processor", C1 + f"{F} {M} -af '{PAN}' {O}")
        add("ffmpeg in four parts, joined", parts(f"{D}/hour.mp4", "-vn -ar 16000 -ac 1"), PARTS)
elif TABLE == "rates":
    H = f"-i {D}/hour441.wav"
    add("44.1 to 48, s16: bbresample", f"{BB} {D}/hour441.wav --rate 48000 -o {O}")
    add("44.1 to 48, s16: ffmpeg", f"{F} {SMALL} {H} -ar 48000 {O}")
    add("44.1 to 48, s24: bbresample", f"{BB} {D}/hour441.wav --rate 48000 --format s24 -o {O}")
    add("44.1 to 48, s24: ffmpeg", f"{F} {SMALL} {H} -ar 48000 -c:a pcm_s24le {O}")
    add("44.1 to 48, s24: ffmpeg soxr", f"{F} {SMALL} {H} -af aresample=48000:resampler=soxr:precision=28 -c:a pcm_s24le {O}")
    add("48 to 44.1, s16: bbresample", f"{BB} {D}/hour.wav --rate 44100 -o {O}")
    add("48 to 44.1, s16: ffmpeg", f"{F} {SMALL} {IN} -ar 44100 {O}")
    add("44.1 to 16 mono, s16: bbresample", f"{BB} {D}/hour441.wav --rate 16000 --channels 1 -o {O}")
    add("44.1 to 16 mono, s16: ffmpeg", f"{F} {SMALL} {H} -ar 16000 -ac 1 {O}")
    add("48 to 47.999, s16: bbresample", f"{BB} {D}/hour.wav --rate 47999 -o {O}")
    add("48 to 47.999, s16: ffmpeg", f"{F} {SMALL} {IN} -ar 47999 {O}")
elif TABLE == "short":
    add("bbresample", f"for i in $(seq 50); do {BB} {D}/clip.wav --rate 16000 --channels 1 -o {O}; done")
    add("ffmpeg", f"for i in $(seq 50); do {F} -i {D}/clip.wav -ar 16000 -ac 1 {O}; done")
    add("ffmpeg, 64 KB", f"for i in $(seq 50); do {F} {SMALL} -i {D}/clip.wav -ar 16000 -ac 1 {O}; done")
for r in rows:
    print("\t".join(r))
