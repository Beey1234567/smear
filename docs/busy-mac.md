# Exporting while the Mac is busy

## Answer

1. **Low load is not an advantage of smear in itself.** ffmpeg adds as little time to other work, if it runs at background priority or entirely on VideoToolbox. What is left is a shorter export at the same added time, and not in every job.
2. Added time against the lightest ffmpeg command: **stop**, for both jobs. smear adds 0.6 and 1.1 s to a heavy job of 39 s, ffmpeg at background priority 0.1 and 0.1 s. Allowed was a third of ffmpeg's time.
3. Added time against the fastest ffmpeg command (B): pass, 0.03 and 0.18 times. This comparison was made first and flattered smear, because B was chosen for speed on an idle Mac.
4. At background priority smear adds nothing measurable either (0.1 and 0.2 s). Then the export takes 44 and 45 s with smear against 70 and 66 s with ffmpeg: **1.6 and 1.5 times as fast**.
5. At normal priority, next to ffmpeg entirely on VideoToolbox, both add about 1 s or less. 4K H.264 to 1080p takes 8.5 s against 15.1 s: **1.8 times as fast**, or about 1.4 times if ffmpeg works in two halves (one run).
6. HDR to SDR takes 8.4 to 8.6 s against 8.7 s: **no advantage**.
7. smear's export hardly slows down under load: 1.04 and 1.07 times its time on an idle Mac. **Pass**, the limit was 1.2.
8. On an idle Mac the VideoToolbox commands are slower than smear: 16.2 against 8.1 s, and 10.6 against 8.1 s. The verdicts of [benchmark-mac.md](benchmark-mac.md) stay.
9. The difference in H.264 comes from ffmpeg, which decodes 4K H.264 slowly with VideoToolbox. It is not due to the kernels.
10. One kind of heavy job that needs the processor only, one Mac, generated video. The second set has only one to three runs per case.

## Results

"Added time" is taken within each round: the heavy job next to the export minus the heavy job alone. All times in seconds, median and range.

### Verdicts

| Limits fixed beforehand | Pass | Stop | Job 1 | Job 3 |
|---|---|---|---|---|
| Added time, smear against the lightest ffmpeg command | at most 0.33 | more than 0.67 | 0.57 against 0.07 s, **stop** | 1.09 against 0.13 s, **stop** |
| Added time, smear against B | at most 0.33 | more than 0.67 | 0.03, **pass** | 0.18, **pass** |
| smear under load, against smear alone | at most 1.2 | more than 1.5 | 1.04, **pass** | 1.07, **pass** |

The added times of all light commands are about as large as the scatter of the heavy job (0.9 s between its fastest and slowest run). Ratios between them say little; "a few tenths of a second, none clearly better" is the honest reading.

### Second set: ffmpeg commands with little load

Three rounds. The heavy job alone took 38.75 and 39.02 s.

| Job | Program | Runs | Export alone | Export under load | Heavy job next to it | Added time |
|---|---|---|---|---|---|---|
| 1. 4K to 1080p | smear | 2 | 8.11 | 8.47 (8.29 to 8.66) | 39.52 | 0.57 (0.50 to 0.64) |
| | ffmpeg, all on VideoToolbox | 3 | 16.23 | 15.06 (14.92 to 15.12) | 39.47 | 0.72 (0.59 to 0.77) |
| | smear at background priority | 3 | not measured | 44.48 (43.89 to 44.97) * | 38.95 | 0.07 (-0.15 to 0.46) |
| | ffmpeg B at background priority | 3 | not measured | 69.84 (69.73 to 70.49) * | 38.96 | 0.07 (-0.03 to 0.15) |
| | ffmpeg, all on VideoToolbox, two halves | 1 | 11.87 (one run) | 12.07 | 39.79 | 0.90 |
| 3. HDR to SDR | smear | 1 | 8.06 | 8.40 | 39.98 | 1.09 |
| | ffmpeg, all on VideoToolbox | 3 | 10.64 (10.30 to 10.78) | 8.73 (8.72 to 9.01) | 39.80 | 0.90 (0.80 to 1.05) |
| | smear at background priority | 3 | not measured | 44.88 (43.91 to 45.06) * | 39.03 | 0.16 (0.01 to 0.21) |
| | ffmpeg B at background priority | 2 | not measured | 65.57 (65.43 to 65.71) * | 39.08 | 0.13 (0.02 to 0.23) |

\* The heavy job ended after about 39 s, so the last part of these exports ran without it.

Processor time of ffmpeg B at background priority is 150 and 73 s, of smear 3 s. Presumably macOS keeps such programs on the efficient cores, so that the heavy job hardly notices them; which cores were used was not recorded.

A trial round before the set gave the same picture for B at background priority: added time -0.2 and -0.1 s, exports of 69.1 and 64.7 s.

### First set: against the fastest ffmpeg command

Median of 7 rounds.

| Job | Program | Export alone | Export under load | Ratio | Heavy job next to it | Added time |
|---|---|---|---|---|---|---|
| none | | | | | 39.16 (38.83 to 39.70) | |
| 1. 4K to 1080p | smear | 8.12 (8.11 to 8.13) | 8.46 (8.16 to 8.95) | 1.04 | 39.25 (39.04 to 39.91) | 0.23 (-0.46 to 0.58) |
| | ffmpeg B | 8.83 (8.82 to 8.87) | 17.23 (17.08 to 17.41) | 1.95 | 45.92 (45.73 to 46.14) | 6.78 (6.23 to 7.20) |
| 3. HDR to SDR | smear | 8.07 (8.06 to 8.08) | 8.62 (8.34 to 8.96) | 1.07 | 39.87 (39.54 to 39.98) | 0.68 (0.11 to 1.03) |
| | ffmpeg B | 8.76 (8.69 to 10.19) | 24.29 (23.77 to 24.56) | 2.77 | 42.82 (42.53 to 42.99) | 3.66 (3.21 to 4.06) |

Processor time of the whole machine for an export on the idle Mac, everything else that ran included: job 1 smear 15.2 s, B 63.8 s; job 3 smear 14.6 s, B 31.1 s.

Raw data: [busy-mac-runs.jsonl](busy-mac-runs.jsonl) for the first set, [busy-mac-light-runs.jsonl](busy-mac-light-runs.jsonl) for the second. Round 0 is the warm-up or trial.

## Method

- Machine, programs, sources and the export commands are those of [benchmark-mac.md](benchmark-mac.md): MacBook Air M4 (4 fast and 6 efficient cores), 60 s of 4K to 1080p H.264, 8 Mbit/s. B is the fastest ffmpeg command found there.
- Heavy job: `libx264 -preset slow -crf 20` of 300 generated, noisy 1080p frames, read raw and written nowhere. It keeps 9.3 of the 10 cores busy.
- The export starts 1 s after the heavy job and ends before it, except at background priority.
- One round of the first set has nine runs: the heavy job alone, next to each of the four exports, and each export alone. The order rotates by one from round to round.
- Before each run: load average below 3, mains power, no thermal warning before or after (`pmset -g therm`). The first set has 32 minutes of run time with the warm-up, and 102 minutes of waiting.
- Second set: the same heavy job, the cases in changing order, limited to one hour. Round 1 has no run of the heavy job alone; the median of the other two stands in. Round 3 lacks ffmpeg B at background priority in job 3. smear itself ran only once per round, because the first set has seven rounds of it.
- In the first set the first and last measured run differ by at most 6.3 % (smear's HDR export under load), otherwise by less than 2 %.

```sh
zsh scripts/build.sh
for i in 0 1 2 3 4 5; do zsh scripts/make-media.sh sdr $i; zsh scripts/make-media.sh hdr $i; done
zsh scripts/make-media.sh join
python3 scripts/busy.py prepare
for r in 0 1 2 3 4 5 6 7; do python3 scripts/busy.py round $r; done
python3 scripts/busy.py show

export BUSY_SET=light BUSY_LOG=~/smear/out/busy-light.jsonl
for r in 1 2 3; do python3 scripts/busy.py round $r; done
python3 scripts/busy.py show
```

The heavy job:

```sh
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -stream_loop 4 -f rawvideo -pix_fmt yuv420p -s 1920x1080 -r 30 -i ~/smear/media/heavy.yuv -c:v libx264 -preset slow -crf 20 -f null -
```

The commands of the second set:

```sh
# job 1, all on VideoToolbox
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld -i ~/smear/media/sdr.mp4 -vf scale_vt=1920:1080 -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
# job 3, all on VideoToolbox
~/smear/tools/ff2/bin/ffmpeg -v error -nostdin -y -hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld -i ~/smear/media/hdr.mp4 -vf scale_vt=1920:1080:color_matrix=bt709:color_primaries=bt709:color_transfer=bt709,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709 -c:v h264_videotoolbox -profile:v high -b:v 8M -g 60 -bf 2 -c:a copy out.mp4
# background priority, needs no administrator rights
taskpolicy -b COMMAND
```

The output of the VideoToolbox command for job 3 has the same tags, frames and sound as that of B, and its picture is close to it (40.9 dB). smear maps the tones differently (26 dB from both), so the programs do not make the same picture in this job.

## What went wrong

- The first version of this report compared with B only and called the low load a real advantage. B was the fastest command on an idle Mac, not the lightest one.
- The second set was planned with 15 cases and five rounds. It would have taken more than three hours and was cut to the cases that decide. Two runs of ffmpeg with `nice -n 19` were interrupted without a result.

- The first heavy job was four times as long (173 s) and was shortened before the measurement.
- The program that started the rounds stopped after two hours, in round 7, after three of its nine cases. The other six were run a few minutes later. Both parts of the round are in the data.
- One run of B in job 3 on the idle Mac took 10.19 s instead of 8.7 s. The same had happened in the earlier benchmark; the cause is unknown.

## What is not known

- Other heavy jobs: compiling, many small processes, or anything that needs the GPU, the media engine or much memory.
- How it feels: the response of windows and typing during an export was not measured.
- `nice -n 19` for ffmpeg: not measured. Background priority does what it was meant to do.
- Why ffmpeg's HDR export on VideoToolbox is faster under load (8.7 s) than on an idle Mac (10.6 s).
- 4K HEVC to 1080p without HDR: ffmpeg decodes HEVC fast with VideoToolbox, so the advantage of job 1 may be gone there.
- Energy use and battery time.
- Longer loads: the Mac has no fan, and every run lasted less than a minute after a pause.
