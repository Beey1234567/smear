"""Is anything heard where parts meet? joints.py BBAAC LONG.wav
bbaac: the sound is encoded twice, the second time with 128 frames of sound put before it. A joint of the first file then lies in
the middle of a part of the second one. The error of the first at its joints is compared with the error of the second there.
ffmpeg: cut into four WAV files, encoded at once, joined with the concat demuxer; the sound around the joints is compared."""
import os, subprocess, sys, tempfile
import numpy as np

EXE, SRC = sys.argv[1:3]
dec = lambda p: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-"], stdout=subprocess.PIPE, check=True).stdout, "<i2").reshape(-1, 2).astype(np.float32)


def wav(path, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "-", "-bitexact", path], input=x.astype("<i2").tobytes(), check=True)


def main():
    x = dec(SRC)
    x = x[:len(x) // 4096 * 4096]
    P, S = 256 * 1024, 128 * 1024
    with tempfile.TemporaryDirectory(dir="/dev/shm") as t:
        wav(t + "/a.wav", x)
        wav(t + "/b.wav", np.concatenate([x[-S:], x]))
        for k in "ab":
            subprocess.run([EXE, "encode", f"{t}/{k}.wav", "--bitrate", "128k", "-o", f"{t}/{k}.m4a"], check=True)
        a, b = dec(t + "/a.m4a")[:len(x)] - x, dec(t + "/b.m4a")[S:S + len(x)] - x
        # Frame i of the sound is what packets i and i + 1 make together; parts change at packets 256, 512, ...
        ea, eb = ((e[:len(x) // 1024 * 1024].reshape(-1, 2048) ** 2).mean(axis=1) + 0.1 for e in (a, b))
        d = 10 * np.log10(ea / eb)
        at = np.arange(1, len(ea)) % 256 == 255
        joint, mid, rest = d[1:][at], d[1:][np.arange(1, len(ea)) % 256 == 127], d[1:][~at]
        print(f"error of file 1 over file 2 at the {len(joint)} joints of file 1: median {np.median(joint):+.2f} dB, mean {joint.mean():+.2f}, highest {joint.max():+.2f}")
        print(f"  at the {len(mid)} joints of file 2: median {np.median(mid):+.2f} dB, mean {mid.mean():+.2f}, lowest {mid.min():+.2f}")
        print(f"  everywhere else: median {np.median(rest):+.2f} dB, mean {rest.mean():+.2f}, 1 % to 99 %: {np.percentile(rest, 1):+.2f} to {np.percentile(rest, 99):+.2f}")
        for i in np.nonzero(at)[0][np.argsort(-joint)[:2]] + 1:
            print(f"  worst joint at frame {i + 1}: sound {np.sqrt((x[i * 1024:i * 1024 + 1024] ** 2).mean()):.0f} RMS, errors {ea[i] ** .5:.1f} and {eb[i] ** .5:.1f}; frames before it {np.round(d[i - 5:i], 1)}, after {np.round(d[i + 1:i + 6], 1)}")
        q = len(x) // 4
        jobs = []
        for i in range(4):
            wav(f"{t}/p{i}.wav", x[i * q:(i + 1) * q])
            jobs.append(subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", f"{t}/p{i}.wav", "-c:a", "aac", "-aac_coder", "fast", "-b:a", "128k", f"{t}/p{i}.m4a"]))
        assert not any(j.wait() for j in jobs)
        open(t + "/list", "w").write("".join(f"file '{t}/p{i}.m4a'\n" for i in range(4)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", t + "/list", "-c", "copy", t + "/j.m4a"], check=True)
        y = dec(t + "/j.m4a")
        print(f"ffmpeg in four parts: {len(y) - len(x):+d} samples")
        for i in (1, 2, 3):
            # The loudest second near the start of the part shows the shift.
            s = i * q + 10000 + 48000 * int(np.argmax([np.abs(x[i * q + 10000 + 48000 * j:][:48000]).sum() for j in range(20)]))
            n = 1 << 17
            f = np.fft.irfft(np.fft.rfft(y[s:s + 48000 + 9000, 0], n) * np.conj(np.fft.rfft(x[s:s + 48000, 0], n)))
            off = int(np.argmax(f[:9000]))
            near = lambda z, o: np.sqrt((np.diff(z[i * q + o - 2048:i * q + o + 2048, 0]) ** 2).mean())
            e = y[i * q - 2048:i * q + 2048] - x[i * q - 2048:i * q + 2048]
            print(f"  part {i + 1} comes {off} samples late; around the joint the sound has {np.sqrt((x[i * q - 2048:i * q + 2048] ** 2).mean()):.0f} RMS and the error {np.sqrt((e ** 2).mean()):.0f}")


main()
