# Everyday sound edits in Blood: `bbsound`

28 December 2026. Blood v0.0.25, ffmpeg 6.1.1 and SoX 14.4.2 (Ubuntu 24.04), 4 processors (AMD EPYC, virtual machine), one hour of generated sound, five real recordings.

## Answer

1. **Mixing, volume, fades and trimming pass the fixed marks. Cutting misses the speed mark, and joining is only just on it.** All results are right to the sample, and at most one step of 16 bit from ffmpeg and from exact arithmetic.
2. One hour of 48 kHz stereo WAV takes 0.19 to 0.25 s for every command, as long as neither the limiter nor `--duck` has work to do (then up to 1.1 s). Against ffmpeg's fastest command: volume 3.5 to 4.3 times faster, mixing 8.2, fades 3.5, trimming both ends 14, trimming silence inside 37. The mark was 3.
3. **Cutting is 2.6 to 2.7 times faster (2.3 on a real recording), joining 2.8 to 3.0.** The stop number was 1.5.
4. The reason is the same for all: writing 690 MB into one file in memory takes about 0.2 s, and Linux lets only one thread at a time write to a file. A bare copy loop in C is no faster than `bbsound cut`.
5. **From an MP4 nothing is gained with ffmpeg as the decoder**: the pipe makes the job slower (10.2 instead of 7.9 s). With `bbaac` as the decoder the whole job takes 1.1 s, 7 times faster than ffmpeg alone.
6. **ffmpeg itself can be made about 6 times faster** at changing the volume of a WAV with `-max_size 131072` before `-i`. For many users that is the easier gain. SoX was slower than ffmpeg's best command in every job.
7. Sound that goes over full scale is never cut off silently. A limiter lowers it around the peak and a message says by how much; `--over clip` cuts it off and counts the samples.
8. Memory was 3 to 13 MB, also for 4.5 hours of sound. ffmpeg needs 1.4 GB to trim the end of the same hour.
9. An hour of damaged files and odd commands (3.3 million runs) brought no crash and no hang.
10. `mix --duck` lowers music while someone speaks. Nobody has listened to any result.

## Checks fixed before the work

| Check | Pass | Stop | Result |
|---|---|---|---|
| Samples against ffmpeg or exact arithmetic, all formats | at most 1 step of 16 bit; lengths and places exact | any larger difference left | at most 1 step in 1,200 random jobs, half of them on recordings; lengths and places exact: pass |
| Volume, one hour in memory, 4 processors | 3 times faster | below 1.5 | 4.3 and 4.5; 3.5 and 3.7 against ffmpeg's inexact fixed point: pass |
| Mix | 3 | 1.5 | 8.2 and 8.7: pass |
| Fade | 3 | 1.5 | 3.5 and 4.2: pass |
| Trim, both ends / inside too | 3 | 1.5 | 13.9 / 37: pass |
| Join | 3 | 1.5 | 2.8 and 3.0: **on the line, counted as missed** |
| Cut | 3 | 1.5 | 2.6 and 2.7: **missed**, above the stop |
| Whole job from an MP4 | reported | none | 30 % slower with ffmpeg as decoder, 7.5 times faster with `bbaac` |
| Same bytes for 1, 2 and 4 threads | equal | unequal | equal in 300 random commands, also with 3 threads and from a pipe: pass |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 3,327,678 runs, no crash, slowest 0.12 s, at most 49 MB: pass |

The two numbers are those of two rounds of 10 runs each, always against the faster of the ffmpeg commands in that round.

## Commands

```
bbsound mix voice.wav music.wav:-12 jingle.wav:-3:62.5 -o OUT.wav      # gain in dB, then start in seconds
bbsound mix voice.wav music.wav --duck 12 --length first -o OUT.wav    # music 12 dB lower while the voice speaks
bbsound volume IN.wav --gain -6 -o OUT.wav
bbsound fade IN.wav --in 2 --out 3.5 --curve smooth -o OUT.wav
bbsound trim IN.wav --silence -50 --keep 0.2 -o OUT.wav                # both ends
bbsound trim IN.wav --silence -50 --inside --min 0.8 -o OUT.wav        # long pauses inside too
bbsound join A.wav B.wav C.wav --crossfade 1.5 -o OUT.wav
bbsound cut IN.wav --from 1:30 --to 2:45.5 -o OUT.wav
ffmpeg -v error -i IN.mp4 -vn -f s16le - | \
  bbsound volume - --in-rate 48000 --in-channels 2 --in-format s16 --gain -6 -o OUT.wav
```

In a script the pipe needs `set -o pipefail`: when ffmpeg stops half-way, `bbsound` cannot know that sound is missing.

- Input: what `libs/resample/` reads (its reader is used): WAV, RF64 and BW64 with 16, 24 or 32 bit whole numbers or 32 bit floating point, 1 to 8 channels, 8,000 to 192,000 Hz. One input can be raw samples from standard input. They are first stored in a file beside the output that has no name and vanishes by itself.
- Output: WAV in the format of the first input, or `--format`; RF64 when it is over 4 GB. The answer is one line of JSON: rate, channels, format, frames, how far the limiter went, samples cut off.
- A name in `mix` that itself ends in something like `:2` is written with `::` behind it.

### What was decided

- **Over full scale.** In 16, 24 and 32 bit the default is a limiter, for every command. It lowers all channels together, begins 5 ms before the peak, holds for 10 ms and comes back in a straight line, at a speed of 0.5 s for the way from silence to full level. Sound further away stays untouched, to the bit. It works on samples, not on the curve between them: `bbloud` is the tool for true peaks. Floating point can hold more than full scale and is left alone. A floating point sample of exactly 1.0 becomes 32,767, one step less, without a message.
- **Mixing** adds up. Nothing is lowered because there are more inputs (ffmpeg's `amix` does that unless told `normalize=0`). The output has the loudspeakers of the input with the most channels; the others are brought there with the gains of `libs/resample/`, so mono comes out 3 dB lower in both channels of stereo, as with ffmpeg. Rates must be equal.
- **Silence** is a frame in which no channel is further from 0 than the level. There is no averaging: one loud click counts as sound. `--keep` (0.1 s unless given) stays at both ends. With `--inside`, a silence of at least `--min` (0.5 s) is shortened to `--keep`, half after the sound before and half before the next one, so that neither the end nor the start of a word is lost. A file that is silent throughout is an error.
- **Fades.** In a rise of n frames, frame k has the height k/n of the curve; in a fall, the last frame has 1/n. So a fall and a rise over each other add up to exactly 1 (`linear`, `smooth`). ffmpeg's `afade` does the same, but its `acrossfade` adds up to 1 - 1/n, a small dip. That is a hundredth of the sound in a crossfade of 100 frames, and less than one step of 16 bit in one of a second at 48 kHz.
- **Lowering music** (`--duck`): 50 ms ahead of the voice, held for 0.4 s, back at a speed of 1 s for the way from silence to full level. The voice counts as speaking above `--duck-level` (-40 dB).
- **Times** are exact to a billionth of a second and go to the nearest frame. `--to` behind the end means the end.
- Copying commands use two threads unless `--threads` says otherwise. More brought nothing and cost twice the processor time.

## Speed

Seconds, median (lowest to highest) after a round of warm-up. The commands ran in turn and nothing else was running. All files were in memory (`/dev/shm`), and the old output was removed before every run. "Processor seconds" counts all processes of a command together. Memory is that of the largest process of a command, including the shell that starts it (13 MB); measured alone, `bbsound` needed 4 to 9 MB, and up to 13 MB with limiter or `--duck`. On 4.5 hours it needed 3 to 11 MB.

The sound is one hour, 48 kHz, stereo, 16 bit (691 MB).

### All processors, two rounds of 10 runs

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume: bbsound | 0.244 (0.216 to 0.259) | 1.00 | 0.94 | 13 |
| volume: ffmpeg | 1.058 (0.755 to 1.283) | 4.33 | 1.63 | 57 |
| volume: ffmpeg fixed point | 0.844 (0.663 to 0.959) | 3.46 | 1.43 | 54 |
| mix: bbsound | 0.231 (0.218 to 0.257) | 1.00 | 0.90 | 13 |
| mix: ffmpeg | 1.891 (1.616 to 2.453) | 8.17 | 2.51 | 71 |
| mix: ffmpeg held on one processor | 2.022 (1.946 to 2.280) | 8.74 | 2.02 | 71 |
| fade: bbsound | 0.215 (0.198 to 0.249) | 1.00 | 0.43 | 13 |
| fade: ffmpeg | 0.757 (0.698 to 1.084) | 3.53 | 1.02 | 66 |
| fade: ffmpeg 256 KB | 0.888 (0.751 to 1.102) | 4.14 | 1.30 | 57 |
| cut: bbsound | 0.189 (0.159 to 0.223) | 1.00 | 0.37 | 13 |
| cut: ffmpeg copy | 0.491 (0.407 to 0.618) | 2.60 | 0.72 | 53 |
| cut: ffmpeg copy 32 KB | 0.543 (0.405 to 0.654) | 2.87 | 0.91 | 51 |
| join: bbsound | 0.219 (0.199 to 0.255) | 1.00 | 0.43 | 13 |
| join: ffmpeg copy | 0.684 (0.625 to 0.819) | 3.12 | 0.99 | 56 |
| join: ffmpeg copy 32 KB | 0.622 (0.538 to 0.896) | 2.84 | 1.03 | 52 |

The second round:

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume: bbsound | 0.237 (0.209 to 0.266) | 1.00 | 0.92 | 13 |
| volume: ffmpeg | 1.059 (0.807 to 1.349) | 4.47 | 1.59 | 56 |
| volume: ffmpeg fixed point | 0.878 (0.612 to 0.999) | 3.70 | 1.52 | 53 |
| mix: bbsound | 0.230 (0.203 to 0.247) | 1.00 | 0.90 | 13 |
| mix: ffmpeg | 2.433 (1.647 to 2.814) | 10.59 | 3.27 | 71 |
| mix: ffmpeg held on one processor | 2.001 (1.907 to 2.057) | 8.71 | 2.00 | 71 |
| fade: bbsound | 0.220 (0.197 to 0.239) | 1.00 | 0.43 | 13 |
| fade: ffmpeg | 0.915 (0.729 to 1.067) | 4.17 | 1.40 | 66 |
| fade: ffmpeg 256 KB | 1.035 (0.889 to 1.256) | 4.71 | 1.52 | 57 |
| cut: bbsound | 0.190 (0.164 to 0.202) | 1.00 | 0.38 | 13 |
| cut: ffmpeg copy | 0.514 (0.431 to 0.587) | 2.70 | 0.79 | 53 |
| cut: ffmpeg copy 32 KB | 0.533 (0.434 to 0.665) | 2.80 | 0.92 | 51 |
| join: bbsound | 0.227 (0.197 to 0.249) | 1.00 | 0.45 | 13 |
| join: ffmpeg copy | 0.687 (0.606 to 0.781) | 3.03 | 0.99 | 55 |
| join: ffmpeg copy 32 KB | 0.769 (0.566 to 0.871) | 3.39 | 1.30 | 53 |

"Fixed point" is `volume=...:precision=fixed`. It is ffmpeg's fastest, but not the same result: up to 39 steps of 16 bit off at -6 dB and 57 at -40 dB. An earlier round of 10 with a build that differs only in the threads for long fades gave 3.0 (volume, fixed point), 8.8, 3.3, 2.4 and 3.1 in the same order; its raw file was overwritten by mistake.

### Trimming silence, 10 runs

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| trim: bbsound | 0.200 (0.188 to 0.243) | 1.00 | 0.39 | 13 |
| trim: ffmpeg | 2.770 (2.368 to 3.163) | 13.87 | 3.37 | 1379 |
| inside: bbsound | 0.216 (0.195 to 0.266) | 1.00 | 0.55 | 13 |
| inside: ffmpeg | 8.066 (7.830 to 8.421) | 37.42 | 8.66 | 57 |

ffmpeg finds the end by turning the sound around twice, which holds all of it in memory.

### One processor, 5 runs

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume: bbsound | 0.457 (0.450 to 0.479) | 1.00 | 0.46 | 13 |
| volume: ffmpeg | 0.963 (0.943 to 0.975) | 2.11 | 0.96 | 56 |
| volume: ffmpeg fixed point | 0.832 (0.812 to 0.850) | 1.82 | 0.83 | 54 |
| mix: bbsound | 0.639 (0.633 to 0.645) | 1.00 | 0.64 | 13 |
| mix: ffmpeg | 2.041 (1.954 to 2.082) | 3.20 | 2.04 | 71 |
| fade: bbsound | 0.290 (0.279 to 0.291) | 1.00 | 0.29 | 13 |
| fade: ffmpeg | 0.892 (0.885 to 0.917) | 3.08 | 0.89 | 67 |
| fade: ffmpeg 256 KB | 0.927 (0.895 to 1.001) | 3.20 | 0.93 | 57 |
| cut: bbsound | 0.236 (0.224 to 0.266) | 1.00 | 0.24 | 13 |
| cut: ffmpeg copy | 0.542 (0.538 to 0.595) | 2.30 | 0.54 | 53 |
| cut: ffmpeg copy 32 KB | 0.603 (0.589 to 0.619) | 2.56 | 0.60 | 51 |
| join: bbsound | 0.269 (0.256 to 0.289) | 1.00 | 0.27 | 13 |
| join: ffmpeg copy | 0.779 (0.762 to 0.786) | 2.90 | 0.78 | 55 |
| join: ffmpeg copy 32 KB | 0.775 (0.752 to 0.795) | 2.89 | 0.77 | 52 |

### An hour made of a real recording, 6 runs

The speech `massie` (44.1 kHz, stereo, 16 bit) over and over.

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume: bbsound | 0.213 (0.201 to 0.229) | 1.00 | 0.83 | 13 |
| volume: ffmpeg | 0.918 (0.688 to 1.016) | 4.31 | 1.47 | 56 |
| mix: bbsound | 0.690 (0.655 to 0.767) | 1.00 | 2.68 | 13 |
| mix: ffmpeg | 2.060 (1.880 to 2.432) | 2.98 | 2.76 | 70 |
| cut: bbsound | 0.158 (0.144 to 0.196) | 1.00 | 0.31 | 13 |
| cut: ffmpeg copy | 0.356 (0.344 to 0.525) | 2.25 | 0.57 | 53 |
| inside: bbsound | 0.225 (0.216 to 0.235) | 1.00 | 0.56 | 13 |
| inside: ffmpeg | 6.509 (6.149 to 6.867) | 28.87 | 7.09 | 57 |

Here the mix goes up to 3.15 dB over full scale, and the limiter of `bbsound` has work to do. ffmpeg's command cuts the peaks off.

### Other formats and heavier work, 5 runs

Half an hour in 24 bit and floating point; the rest is the full hour. "Limiter all the time" raises the sound by 30 dB.

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume s24: bbsound | 0.217 (0.201 to 0.230) | 1.00 | 0.84 | 13 |
| volume s24: ffmpeg | 0.704 (0.573 to 0.782) | 3.24 | 1.08 | 52 |
| volume f32: bbsound | 0.232 (0.209 to 0.283) | 1.00 | 0.90 | 13 |
| volume f32: ffmpeg | 0.561 (0.414 to 0.673) | 2.42 | 1.02 | 52 |
| limiter all the time: bbsound | 1.119 (0.988 to 1.262) | 1.00 | 4.43 | 13 |
| limiter all the time: ffmpeg | 3.849 (3.665 to 3.971) | 3.44 | 4.46 | 57 |
| fades of half an hour: bbsound | 0.696 (0.690 to 0.861) | 1.00 | 2.75 | 13 |
| fades of half an hour: ffmpeg | 3.658 (3.460 to 3.692) | 5.26 | 4.18 | 57 |
| lowering music: bbsound | 0.585 (0.570 to 0.601) | 1.00 | 2.27 | 13 |
| lowering music: ffmpeg | 9.817 (9.509 to 10.235) | 16.77 | 10.76 | 78 |

In floating point the gain is 2.4 times, below the mark for 16 bit. ffmpeg's `sidechaincompress` is not the same thing as `--duck`; the two results were not compared.

### From AAC in MP4, 5 runs

One hour, 160 kbit/s, volume lowered by 6 dB.

| | seconds | times bbsound | processor seconds | memory MB |
|---|---|---|---|---|
| volume: ffmpeg alone | 7.886 (7.761 to 8.989) |  | 10.05 | 55 |
| volume: ffmpeg and bbsound | 10.236 (7.748 to 10.692) |  | 14.22 | 55 |
| volume: bbaac, then bbsound | 1.058 (0.996 to 1.139) |  | 4.09 | 13 |
| ffmpeg, decoding only | 7.612 (7.477 to 9.061) |  | 9.45 | 55 |

### How ffmpeg's fastest commands were found

A few runs each. The packets of 4 KB that ffmpeg uses for WAV unless told otherwise make it 6 to 7 times slower.

Volume, 3 runs:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| packets 4 KB | 6.551 (6.434 to 6.828) | 9.17 | 51 |
| packets 64 KB | 1.287 (1.108 to 1.349) | 1.92 | 54 |
| packets 128 KB | 0.863 (0.803 to 1.517) | 1.41 | 56 |
| packets 256 KB | 1.018 (0.929 to 1.506) | 1.41 | 56 |
| packets 1024 KB | 0.939 (0.823 to 1.316) | 1.57 | 69 |
| 256 KB, held on one processor | 1.059 (1.055 to 1.304) | 1.06 | 56 |
| 256 KB, one filter thread | 0.920 (0.876 to 1.202) | 1.26 | 57 |
| 256 KB, raw output | 0.858 (0.837 to 1.007) | 1.19 | 57 |
| 256 KB, fixed point | 0.789 (0.723 to 0.896) | 1.14 | 57 |
| 64 KB, fixed point | 0.670 (0.588 to 0.879) | 1.17 | 53 |
| sox | 1.966 (1.951 to 1.985) | 1.97 | 13 |

Mix, 2 runs:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| amix with weights, 64 KB | 2.398 (2.394 to 2.402) | 3.45 | 56 |
| amix, packets 64 KB | 2.320 (2.268 to 2.371) | 3.35 | 59 |
| amix, packets 256 KB | 2.135 (2.050 to 2.219) | 2.85 | 70 |
| amix, packets 1024 KB | 2.441 (2.237 to 2.644) | 3.09 | 102 |
| amix with weights, 256 KB | 2.188 (1.958 to 2.418) | 2.87 | 70 |
| amerge and pan, 256 KB | 2.850 (2.783 to 2.918) | 3.49 | 70 |
| amix with weights, held on one | 1.990 (1.871 to 2.109) | 1.99 | 71 |
| sox | 5.149 (5.057 to 5.241) | 5.15 | 13 |

Fade, 3 runs:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| packets 64 KB | 1.054 (0.722 to 1.206) | 1.70 | 53 |
| packets 128 KB | 1.016 (0.747 to 1.157) | 1.56 | 56 |
| packets 256 KB | 0.941 (0.881 to 1.178) | 1.38 | 57 |
| packets 1024 KB | 0.906 (0.828 to 1.206) | 1.29 | 66 |
| 256 KB, held on one processor | 0.924 (0.898 to 0.946) | 0.92 | 57 |
| 256 KB, one filter thread | 0.954 (0.775 to 1.046) | 1.41 | 56 |
| 256 KB, raw output | 0.840 (0.834 to 0.868) | 1.25 | 56 |
| sox | 1.544 (1.527 to 1.623) | 1.54 | 13 |

Cut, 4 runs:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| copy, packets 16 KB | 0.663 (0.601 to 0.734) | 1.18 | 50 |
| copy, packets 32 KB | 0.466 (0.416 to 0.523) | 0.80 | 51 |
| copy, packets 64 KB | 0.446 (0.409 to 0.644) | 0.69 | 53 |
| copy, packets 128 KB | 0.638 (0.503 to 0.745) | 0.83 | 56 |
| copy, packets 256 KB | 0.751 (0.720 to 0.851) | 0.92 | 57 |
| copy, 64 KB, held on one processor | 0.562 (0.544 to 0.589) | 0.56 | 53 |
| copy, 64 KB, no flush | 0.479 (0.444 to 0.623) | 0.65 | 53 |
| copy, 64 KB, raw output | 0.540 (0.413 to 0.564) | 0.76 | 53 |
| atrim, 256 KB | 0.886 (0.747 to 1.007) | 1.22 | 56 |
| sox | 0.832 (0.818 to 0.842) | 0.83 | 13 |

Join, 4 runs:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| copy, packets 32 KB | 0.676 (0.556 to 0.764) | 1.11 | 53 |
| copy, packets 64 KB | 0.748 (0.626 to 0.926) | 1.07 | 55 |
| copy, packets 256 KB | 1.287 (1.248 to 1.321) | 1.45 | 63 |
| copy, usual packets | 1.672 (1.407 to 2.282) | 3.02 | 51 |
| copy, 64 KB, held on one processor | 0.793 (0.757 to 0.849) | 0.79 | 56 |
| concat filter, 256 KB | 1.424 (1.219 to 1.557) | 1.93 | 68 |
| sox | 0.917 (0.878 to 0.930) | 0.92 | 13 |

Trim both ends, then inside too, 1 run each:

| seconds | times bbsound | memory MB |
|---|---|---|---|
| sox | 4.580 (4.580 to 4.580) | 3.59 | 13 |
| ffmpeg | 2.337 (2.337 to 2.337) | 2.78 | 1378 |
| sox, 1 MB | 4.462 (4.462 to 4.462) | 4.04 | 30 |
| sox | 9.446 (9.446 to 9.446) | 9.45 | 13 |
| ffmpeg | 7.786 (7.786 to 7.786) | 8.39 | 57 |
| sox, 1 MB | 9.390 (9.390 to 9.390) | 9.39 | 14 |

## How it works

1. **One plan.** Every command becomes a list of pieces: which frames of which input go where, with which gain and fades. Trimming silence inside makes a piece for each stretch that stays, a mix one for each input.
2. **Blocks.** The output is cut into blocks of 256 KB. Each thread takes the next free block, reads what it needs, adds it up and writes it. Any stretch can be worked out from the plan alone, so the number of threads cannot matter.
3. **Copying.** A block without any change is read straight into the output.
4. **Numbers.** Output in 16 bit is added up in 32-bit floating point, all other output in 64 bit.
5. **Limiter.** All blocks are made without it first. Blocks with a peak that is too high, and their neighbours as far as the curve reaches, are made again with it. The curve is worked out in whole numbers: the lowest gain around each point, a straight rise, and a mean. Each step looks only a fixed distance around, so the curve is the same to the last bit wherever a block begins.
6. **Silence.** Each block reports its first and last loud frame and the long gaps between them; the reports are joined in order. For both ends alone the file is read only up to the first and from the last loud frame.

Other packages can call the same parts: `sound.Plan.new` and `sound.make` (files to a file), `sound.render` (one stretch into memory), `sound.Search` (silence in a file), `sound.listen` (silence in samples), `sound.Ride` (the gain curve).

## Correctness

- 14 tests in Blood.
- 600 random jobs on generated sound and the same 600 on pieces of five recordings (`libs/sound/bench/check.py`), all formats, 1 to 8 channels, 8 to 96 kHz. Each is compared with the formula in 64 bit, and 521 of the 600 also with ffmpeg. Lengths and places are exact. The largest difference is one step of 16 bit, from rounding halves; in 24 bit, 32 bit and floating point there is none from the formula.
- Not compared with ffmpeg are 79 of the 100 trims: ffmpeg has another rule for the silence that stays. They are compared with a frame by frame search in Python.
- Limiter and lowering of music: 100 jobs against the definition worked out in Python in another way, at most one step of 16 bit. No limited sample is over full scale.
- Threads: 300 random commands, among them limiter and lowering, give the same file with 1, 2, 3 and 4 threads and from a pipe.
- More than 4 GB: a mix of 4.5 hours in floating point (6.2 GB) was written as RF64, read by ffprobe, and the part cut out of it again was the same as the source.
- A full disk ends with an error, and no output is left.
- Mono mixed into stereo is the same as with ffmpeg within 0.002 steps.

**Damaged files.** For one hour, three processes side by side changed bytes and whole numbers in the first part of small files, or cut the files, and drew commands and options at random, some of them nonsense. Every fifth run got its first input through the pipe. In 3,327,678 runs every answer was a file of the right length (582,298 times) or an error message, and nothing was left behind after an error. The slowest run took 0.12 s, the most memory was 49 MB.

### Recordings

From Wikimedia Commons; not in the repository. Pages and checksums are in `libs/resample/results/recordings-sources.json`, the checksums used here in `libs/sound/results/machine.txt`: `roosevelt`, `massie`, `marshall` (speech, public domain), `brahms` (orchestra, public domain), `jimenez` (speech, CC BY-SA 4.0, by Luis Alvaz). All speeds were tuned on the generated hour; `massie` was only timed at the end.

### Terms of what was downloaded

Read on 28 December, everything is under a free licence: Blood 0.0.25 (MIT; its parts are in `THIRD-PARTY-NOTICES.md` of the release), and from Ubuntu's `main` and `universe` SoX (GPL and LGPL), numpy and scipy (BSD) with the packages they need (BSD, MIT, Apache 2.0 and the like). The recordings are in the public domain or under CC BY-SA 4.0, as above. Nothing was left out because of its terms.

## What is refused

- Everything but WAV and raw samples, and what the reader of `libs/resample/` refuses: other sample formats, rates outside 8,000 to 192,000 Hz, more than 8 channels, files that are cut off or contradict themselves.
- Inputs with different rates. `bbresample` brings them to one.
- More than 256 inputs, more than 1,048,576 silences in one file, silences shorter than 0.01 s, and more than 2^40 frames of output.
- Fades longer than the sound, sounds shorter than their crossfades, a cut that begins behind the end, options that belong to another command.
- Writing over an input. After an error no output file is left; an output that was there before is lost once the work has begun.

Not refused, but changed: where samples in floating point are worked on, those that are not a number or more than 180 dB over full scale become silence. Where they are only copied they stay. Text and marker chunks (`LIST`, `bext`, `cue`) are not carried over. No dither is added when the output has fewer bits.

## What is not known

- **Nobody listened**: not to the limiter, not to the lowering of music, not to the seams that `trim --inside` makes. At a seam both sides are below the level, so a step there is at most twice the level.
- Only this processor was timed. It is a virtual machine, and its speed varies: see the ranges.
- With files on a slow disk, reading and writing take most of the time, and little of the gain is left.
- ARM processors, macOS and Windows were not tested.
- A named pipe that nobody writes to is waited for, as with other programs.

## Faults found in Blood

- **No wrong result, crash or memory fault was traced to Blood.** The tests also pass with the address checker (`blood test --asan`).
- A parameter that takes a function cannot name the failures of that function (`a closure type forwards fails E`). It has to return a `Result`.
- `let xs = [a, b]` followed by `f(move xs)` is refused where `f([a, b])` is accepted; the list needs its type written out.
- A package with `caps` and a function that needs `std.sys.Host` gets the message that `std.sys.Signals.Live` cannot be provided. Naming only the services used (`std.sys.Fs`, `std.sys.Stdio`) solves it.
- Vectors of `f64` have no way to round or to become whole numbers. Adding 1.5 * 2^52 and reading the lowest bits does it, and made 24 bit output a third faster.
- The library can map a file for reading only, so writing through a mapping could not be tried in Blood. In C it was hardly faster.

## Running it

In the root of the repository, with Blood 0.0.25:

```
blood build sound.main --release -o bbsound
blood test --release libs/sound
```

Measuring needs ffmpeg, sox, numpy and scipy, and 4 GB in `/dev/shm`. `D` is a folder there.

```
python3 libs/sound/bench/check.py ./bbsound ffmpeg,exact 600 [RECORDINGS]      # check.txt, check-real.txt
python3 libs/sound/bench/check.py ./bbsound ride 100
python3 libs/sound/bench/check.py ./bbsound threads 300
python3 libs/sound/bench/hostile.py ./bbsound 60 hostile-11.json 11            # and 12, 13 beside it
python3 libs/sound/bench/prepare.py ./bbsound D hour                           # half, talk
python3 libs/sound/bench/commands.py ./bbsound D four | python3 libs/resample/bench/timing.py libs/sound/results/time-four.json 10
python3 libs/sound/bench/report.py libs/sound/results                               # the tables above
```

The search for ffmpeg's fastest commands is in the tables `s-volume`, `s-mix` and so on of `commands.py`. `hour.mp4` was made with `ffmpeg -i hour.wav -c:a aac -b:a 160k hour.mp4`; the table `mp4` needs `BBAAC` to name the program of `libs/aac/`.

Reading and writing WAV files, turning samples into numbers and back, and the gains between loudspeakers come from the package `libs/resample/`. No other code was taken from anywhere. The parts of the gain curve are common knowledge: a sliding minimum with a queue (D. Lemire, "Streaming maximum-minimum filter using no more than three comparisons per element", 2006, [arXiv cs/0610046](https://arxiv.org/abs/cs/0610046)) and smoothing it with a mean over the time ahead (P. Hämäläinen, "Smoothing of the control signal without clipped output in digital peak limiters", [DAFx-02](https://dafx.de/paper-archive/details/2dX27PlQqGX5v6cI6sqMwQ), 2002). ffmpeg and SoX were only run, never read.
