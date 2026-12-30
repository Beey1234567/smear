"""Prints the commands of one timing table for libs/resample/bench/timing.py: commands.py BBSOUND DIR TABLE

s-NAME    the search for the fastest command of ffmpeg and SoX; NAME is volume, mix, fade, cut, join, trim or inside
four      every command but trim on one hour, all processors, against the fastest commands found
trim      silence at both ends; inside: silence inside too
one       the table `four` on one processor
formats   24 bit and floating point, half an hour
extra     work at every sample: a limiter that never rests, long fades, lowering music
mp4       from AAC in MP4, decoded by ffmpeg or bbaac (BBAAC names it)
talk      an hour made of a real recording (talk.wav, talk2.wav)

DIR holds hour.wav, bed.wav, h1.wav and h2.wav (its halves) and the list files, see `prepare.py`."""
import os, sys

BB, D, TABLE = sys.argv[1:4]
F, O = "ffmpeg -v error -nostdin -y", f"{D}/o.wav"
rows = []


def add(name, cmd, out=O):
    rows.append((name, out, cmd))


def m(k):
    return f"-max_size {k * 1024}"


def sox(k=256):
    return f"sox -D --buffer {k * 1024}"


H, B = f"{D}/hour.wav", f"{D}/bed.wav"
START = "silenceremove=start_periods=1:start_threshold=-50dB:detection=peak"
FADES = "afade=t=in:d=3,afade=t=out:st=3597:d=3"
AMIX = "[1]volume=-3dB[b];[0][b]amix=inputs=2:normalize=0"
OURS = dict(volume=f"volume {H} --gain -6", mix=f"mix {H} {B}:-3", fade=f"fade {H} --in 3 --out 3", cut=f"cut {H} --from 300 --to 3300",
            join=f"join {D}/h1.wav {D}/h2.wav", trim=f"trim {H} --silence -50 --keep 0", inside=f"trim {H} --silence -50 --keep 0 --inside")
THEIRS = dict(
    volume={"ffmpeg": f"{F} {m(128)} -i {H} -af volume=-6dB {O}", "ffmpeg fixed point": f"{F} {m(64)} -i {H} -af volume=-6dB:precision=fixed {O}", "sox": f"{sox()} -v 0.501187 {H} {O}"},
    mix={"ffmpeg": f"{F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex '{AMIX}' {O}", "ffmpeg held on one processor": f"taskset -c 1 {F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex '{AMIX}' {O}", "sox": f"{sox()} -m -v 1 {H} -v 0.707946 {B} {O}"},
    fade={"ffmpeg": f"{F} {m(1024)} -i {H} -af {FADES} {O}", "ffmpeg 256 KB": f"{F} {m(256)} -i {H} -af {FADES} {O}", "sox": f"{sox()} {H} {O} fade t 3 0 3"},
    cut={"ffmpeg copy": f"{F} {m(64)} -ss 300 -t 3000 -i {H} -c copy {O}", "ffmpeg copy 32 KB": f"{F} {m(32)} -ss 300 -t 3000 -i {H} -c copy {O}", "sox": f"{sox()} {H} {O} trim 300 3000"},
    join={"ffmpeg copy": f"{F} -f concat -safe 0 -i {D}/list64.txt -c copy {O}", "ffmpeg copy 32 KB": f"{F} -f concat -safe 0 -i {D}/list32.txt -c copy {O}", "sox": f"{sox()} {D}/h1.wav {D}/h2.wav {O}"},
    trim={"ffmpeg": f"{F} {m(256)} -i {H} -af {START},areverse,{START},areverse {O}", "sox": f"{sox()} {H} {O} silence 1 0 -50d reverse silence 1 0 -50d reverse"},
    inside={"ffmpeg": f"{F} {m(256)} -i {H} -af {START}:stop_periods=-1:stop_threshold=-50dB:stop_duration=0.5 {O}", "sox": f"{sox()} {H} {O} silence 1 0 -50d -1 0.5 -50d"})


def search(job):
    if job == "cut":
        for k in (16, 32, 64, 128, 256):
            add(f"copy, packets {k} KB", f"{F} {m(k)} -ss 300 -t 3000 -i {H} -c copy {O}")
        add("copy, 64 KB, held on one processor", f"taskset -c 1 {F} {m(64)} -ss 300 -t 3000 -i {H} -c copy {O}")
        add("copy, 64 KB, no flush", f"{F} {m(64)} -ss 300 -t 3000 -i {H} -c copy -flush_packets 0 {O}")
        add("copy, 64 KB, raw output", f"{F} {m(64)} -ss 300 -t 3000 -i {H} -c copy -f s16le {O}")
        add("atrim, 256 KB", f"{F} {m(256)} -i {H} -af atrim=300:3300 {O}")
    elif job == "join":
        for k in (32, 64, 256):
            add(f"copy, packets {k} KB", f"{F} -f concat -safe 0 -i {D}/list{k}.txt -c copy {O}")
        add("copy, usual packets", f"{F} -f concat -safe 0 -i {D}/list.txt -c copy {O}")
        add("copy, 64 KB, held on one processor", f"taskset -c 1 {F} -f concat -safe 0 -i {D}/list64.txt -c copy {O}")
        add("concat filter, 256 KB", f"{F} {m(256)} -i {D}/h1.wav {m(256)} -i {D}/h2.wav -filter_complex concat=n=2:v=0:a=1 {O}")
    elif job in ("volume", "fade"):
        af = "volume=-6dB" if job == "volume" else FADES
        # The usual packets of 4 KB need 6 to 7 s.
        for k in (4, 64, 128, 256, 1024) if job == "volume" else (64, 128, 256, 1024):
            add(f"packets {k} KB", f"{F} {m(k)} -i {H} -af {af} {O}")
        add("256 KB, held on one processor", f"taskset -c 1 {F} {m(256)} -i {H} -af {af} {O}")
        add("256 KB, one filter thread", f"{F} -filter_threads 1 {m(256)} -i {H} -af {af} {O}")
        add("256 KB, raw output", f"{F} {m(256)} -i {H} -af {af} -f s16le {O}")
        if job == "volume":
            add("256 KB, fixed point", f"{F} {m(256)} -i {H} -af {af}:precision=fixed {O}")
            add("64 KB, fixed point", f"{F} {m(64)} -i {H} -af {af}:precision=fixed {O}")
    elif job == "mix":
        add("amix with weights, 64 KB", f"{F} {m(64)} -i {H} {m(64)} -i {B} -filter_complex \"amix=inputs=2:normalize=0:weights='1 0.707946'\" {O}")
        for k in (64, 256, 1024):
            add(f"amix, packets {k} KB", f"{F} {m(k)} -i {H} {m(k)} -i {B} -filter_complex '{AMIX}' {O}")
        add("amix with weights, 256 KB", f"{F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex \"amix=inputs=2:normalize=0:weights='1 0.707946'\" {O}")
        add("amerge and pan, 256 KB", f"{F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex 'amerge=inputs=2,pan=stereo|c0=c0+0.707946*c2|c1=c1+0.707946*c3' {O}")
        add("amix with weights, held on one", f"taskset -c 1 {F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex \"amix=inputs=2:normalize=0:weights='1 0.707946'\" {O}")
    if job in THEIRS:
        add("sox", THEIRS[job]["sox"])
        if job in ("trim", "inside"):
            add("ffmpeg", THEIRS[job]["ffmpeg"])
            add("sox, 1 MB", THEIRS[job]["sox"].replace("262144", "1048576"))


if TABLE.startswith("s-"):
    search(TABLE[2:])
elif TABLE in ("four", "one", "trim", "inside"):
    # SoX was slower than ffmpeg in every search, so only the searches have it.
    pre = "taskset -c 1 " if TABLE == "one" else ""
    for job in (TABLE,) if TABLE in OURS else ("volume", "mix", "fade", "cut", "join"):
        add(f"{job}: bbsound", f"{pre}{BB} {OURS[job]} -o {O}")
        for k, c in THEIRS[job].items():
            if k != "sox" and not (pre and "held" in k):
                add(f"{job}: {k}", pre + c)
elif TABLE == "formats":
    for k in ("s24", "f32"):
        i = f"{D}/half-{k}.wav"
        add(f"volume {k}: bbsound", f"{BB} volume {i} --gain -6 -o {O}")
        add(f"volume {k}: ffmpeg", f"{F} {m(256)} -i {i} -af volume=-6dB -c:a pcm_{k}le {O}")
elif TABLE == "extra":
    add("limiter all the time: bbsound", f"{BB} volume {H} --gain 30 -o {O} 2>/dev/null")
    add("limiter all the time: ffmpeg", f"{F} {m(256)} -i {H} -af volume=30dB,alimiter=level=0 {O}")
    add("fades of half an hour: bbsound", f"{BB} fade {H} --in 1800 --out 1800 --curve power -o {O}")
    add("fades of half an hour: ffmpeg", f"{F} {m(256)} -i {H} -af afade=t=in:d=1800:curve=qsin,afade=t=out:st=1800:d=1800:curve=qsin {O}")
    add("lowering music: bbsound", f"{BB} mix {H} {B} --duck 12 -o {O}")
    add("lowering music: ffmpeg", f"{F} {m(256)} -i {H} {m(256)} -i {B} -filter_complex '[0]asplit[v][k];[1][k]sidechaincompress=threshold=0.01:ratio=4[b];[v][b]amix=inputs=2:normalize=0' {O}")
elif TABLE == "mp4":
    M, raw = f"{D}/hour.mp4", "--in-rate 48000 --in-channels 2 --in-format s16"
    add("volume: ffmpeg alone", f"{F} -i {M} -vn -af volume=-6dB {O}")
    add("volume: ffmpeg | bbsound", f"{F} -i {M} -vn -f s16le - | {BB} volume - {raw} --gain -6 -o {O}")
    add("volume: bbaac, then bbsound", f"{os.environ['BBAAC']} decode {M} -o {D}/t.wav && {BB} volume {D}/t.wav --gain -6 -o {O}", f"{O} {D}/t.wav")
    add("ffmpeg, decoding only", f"{F} -i {M} -vn -f null -")
elif TABLE == "talk":
    t, u = f"{D}/talk.wav", f"{D}/talk2.wav"
    swap = lambda c: c.replace(H, t).replace(B, u)
    for job in ("volume", "mix", "cut", "inside"):
        add(f"{job}: bbsound", swap(f"{BB} {OURS[job]} -o {O}"))
        k = {"cut": "ffmpeg copy"}.get(job, "ffmpeg")
        add(f"{job}: {k}", swap(THEIRS[job][k]))
for r in rows:
    print("\t".join((r[0], r[1], r[2])))
