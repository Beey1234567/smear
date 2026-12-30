# H.264 for files that are kept: `bbh264enc --final`

29 December 2026. Blood v0.0.25, compared with ffmpeg 8.1.4 (static GPL 3 build of BtbN with libx264), 4 processors (AMD EPYC, Zen 5, virtual machine, 8 GB), 18 real clips at 1080p.

## Answer

1. **After a second round files are 5.9 % smaller than those of x264 `medium` by VMAF and 7.9 % by SSIM** at equal quality (medians over 18 clips). On the seven clips that never had a part in tuning it is -6.6 % and -3.1 %, on the four film scenes of the second round -4.8 % and -2.8 %. Before that round it was -1.4 % and -2.9 %.
2. It takes **0.89 times the time** of x264 `medium` (median, 0.74 to 1.06), 0.97 times the processor time, and 40 % of the memory. Before it was 0.64. That is at equal quality. With the same quality number on both sides (23) it is 1.04 times on six clips (0.85 to 1.32), because where our files are larger at that number they take longer, too; on the four film scenes it is about 0.8 either way.
3. **The large losses of the check on other films came from how it was measured,** see "Why that check found such losses". Measured with the same colour tags on both sides, the first version was already level on the four worst scenes. What was right about it: chroma was up to 40 % worse than that of x264, which no table here had shown, and weak texture was a little smoother.
4. The weakest clips by VMAF are `blue_sky` (+11 %), `trees` (+11 %) and `station2` (+6.8 %); the best is `wikipedia` (-42 %).
5. **x264 with `-tune ssim` is still better by SSIM:** against it the files are +6.1 % by SSIM and -4.3 % by VMAF.
6. All 272 combinations of size, length, quality, rate and content are decoded exactly by FFmpeg and by the decoder of this repository, and by OpenH264 where it can judge. The bytes are the same for 1, 2 and 4 threads.
7. A bit rate is kept within 3 % in 49 of 54 cases from a file, the other 5 cannot be reached by any quality. Through a pipe it is 40 of 54, 5 cannot be reached, and the worst miss of the rest is 5.4 %. `--max-size` was never exceeded.
8. 21 minutes of damaged and hostile input: 33,913 runs, no fault, slowest 4.5 s, at most 153 MB. An hour with the first version gave none either.
9. `--quick` is at -3.6 % by VMAF and -1.5 % by SSIM, in 0.68 times the time of `medium`. The fast encoder without `--final` makes the same bytes as before.
10. **Where to be careful:** short clips, one kind of processor, two measures and a few pictures looked at, no hardware player tried.

## A check on other films

Done after the report by somebody else, with 13 scenes of 8 seconds that had no part in it: Tears of Steel (seven, two of them scaled to 960 wide), Big Buck Bunny (three, one scaled), Sintel (three, 720p). All are under CC BY and come from files that were compressed before. ffmpeg n9.0.2 with libx264, qualities 20, 24, 28 and 33 on both sides, both sides with the same colour tags, BD-rate with straight lines between the points, time the median of 3 runs in turns. SSIM is that of all three planes. The four scenes of the table further down took part in tuning the second version, the other nine did not.

| Against x264 `medium` | VMAF | VMAF NEG | SSIM | Best and worst scene, VMAF | Time |
|---|---|---|---|---|---|
| First version | -3 % | -4 % | +3 % | -14 to +8 % | 0.57 |
| **Second version** | -4 % | -5 % | -3 % | -17 to +5 % | 0.83 |

- **The marks of the second round (at most 5 % larger by VMAF and SSIM, in at most x264's time) are met.**
- The weakest are two scenes of Tears of Steel at 960 wide: 3 to 5 % larger by both.
- 258 small files with settings by chance: two versions of ffmpeg and `bbh264` give the same pictures for all (one has a level above those that `bbh264` takes). The fast way without `--final` gives the same bytes as before and one thread the same as four, 30 of 30. 208,000 damaged inputs: no crash, slowest 5.9 s.
- **The first form of this check was wrong**: medians of +6 % by VMAF and +12 % by SSIM, and up to +38 % for Big Buck Bunny, for the first version. The next section says why.

## Why that check found such losses

Four of its scenes were measured again with the same encoder. The numbers of the check came back, and so did their cause: **the two sides did not say the same about their colours.** `bbh264enc` writes into the file that its colours are BT.709, as players assume for that size. Y4M and the files that x264 makes from it say nothing. When FFmpeg compares a file that says BT.709 with one that says nothing, it converts one of them first, without a word. That happens on one side only, and what the conversion changes counts as loss. The better the picture, the more it weighs.

| Scene | Told by the check: VMAF, NEG, SSIM | The same files here, no tags | **First version, equal tags** | **Second version, equal tags** | Second version, no tags |
|---|---|---|---|---|---|
| Big Buck Bunny, 60 s | +38 %, +45 %, +21 % | +38 %, +45 %, +21 % | **-12 %, -12 %, -0.5 %** | **-14 %, -14 %, -9.7 %** | SSIM +11 % |
| Tears of Steel, 40 s | +17 %, +25 %, +22 % | +14 %, +23 %, +22 % | **-2.1 %, -3.2 %, +6.6 %** | **-2.6 %, -2.9 %, -0.2 %** | SSIM +16 % |
| Tears of Steel, 415 s | +17 %, +20 %, +22 % | +17 %, +20 %, +22 % | **-0.6 %, -1.1 %, +5.2 %** | **-5.9 %, -5.9 %, -2.2 %** | SSIM +15 % |
| Tears of Steel, 520 s | -3 %, +2 %, +18 % | -2.8 %, +1.5 %, +18 % | **+1.1 %, -0.1 %, +9.5 %** | **-3.7 %, -4.2 %, +1.6 %** | SSIM +9.9 % |

SSIM is that of all three planes here, in dB, as in the check; in all other tables it is that of luma. (The second version's VMAF and NEG are from `results/final-curves.json`.)

One and the same file of Big Buck Bunny (quality 24) gets VMAF 92.4 without tags and 95.9 with them. So the table above says too much against `--final`; how much is only known for these four scenes. **A check without equal tags will find losses with the second version, too.** Either of these is right:

```
bbh264enc --final --colour unknown film.y4m -o film.mp4        # the file says nothing, like that of x264
ffmpeg -i film.mp4 -i film.y4m -lavfi "[0:v]setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[a];[1:v]setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[b];[a][b]libvmaf" -f null -
```

`tools/curves.py` sets the tags on both sides, and now measures VMAF NEG and chroma, too.

## The second round

What was changed, one after the other, with the gain on the clips that may be used for tuning: the four scenes, and 60 pictures each of eight earlier ones (median; `results/final-steps.json`).

| Change | VMAF | NEG | SSIM | Chroma (PSNR) |
|---|---|---|---|---|
| Chroma gets a QP 2 steps smaller | +2.9 % | +3.1 % | +3.4 % | -18 % |
| Ways to code a macroblock are compared by what would really be written; prediction from the neighbours pays for its chroma, too; motion that many blocks share is offered to all | -4.7 % | -4.6 % | -4.2 % | -3.4 % |
| Decisions count detail that gets lost or made up | -0.6 % | -0.2 % | +0.1 % | +1.2 % |
| Weak texture is left out less easily | -2.0 % | -1.8 % | -0.9 % | +3.1 % |
| Corners in the motion search, cheaper prediction from the neighbours, and a truer price in the choice of groups for blocks that have no match | -0.4 % | -0.3 % | -1.0 % | -0.9 % |
| The flattest areas keep more bits, for the eye | +1.1 % | +1.0 % | +0.1 % | +0.6 % |
| **All together, with smaller steps not listed** | -2.9 % | -2.1 % | -3.4 % | -19 % |

- **Where the bits went.** With adaptive QP and propagation switched off on both sides the first version was 21 % behind x264 by PSNR; these two tools had covered that up. Pictures predicted from their neighbours were level (2 to 4 %), so the loss was in P pictures.
- **Prediction from the neighbours looked too cheap.** Its cost was worked out with carefully chosen levels, that of motion with rough ones, and its chroma was left out. The sign of it: offering more ways to code a macroblock made files *larger*.
- **Scrolling was found too late.** Blocks at the top of a page did not know of a motion that those further down had found, and it took ten rows to get around. Together with the choice of groups that made screen recordings 46 % smaller (`wikipedia`).
- **Big Buck Bunny** has three key pictures with 40 % of the bytes, and more P pictures than x264 makes. Measured right it was -14 % by VMAF before and is -14 % now, at low and at high quality alike.
- **A fault of this round, found and repaired:** two runs of one command gave two sizes. A macroblock without levels was priced by the levels that another one had left in memory, and which one that was depended on the threads. A test now fills this memory with junk.
- **For the eye.** Skin, fur, smoke and dark structures of the four scenes were compared at the same size as x264 (quality 30, enlarged, smoke also with more contrast). Faces and fine structures are as good or a little better, fur is level. The best numbers had visible blocks in smoke; so the flattest areas got more bits again, which costs about 1 % by VMAF. It was a language model that looked, not people.
- **Tried and dropped:** improving both motions of a B block together (0.2 %); stopping early when leaving a block out is nearly good enough (loses more than it saves); blocks with few levels made dearer (up to 5 % worse; the opposite was right); a higher price for bits; larger steps for B pictures (better by SSIM, worse by VMAF); a fixed preference for or against B pictures.

## Against the numbers fixed before the work

Those of the second round:

| Check | Pass | Result | |
|---|---|---|---|
| Median against x264 `medium` over films not used for tuning, VMAF and SSIM | at most +5 % each | done by somebody else; here -6.6 % and -3.1 % on seven clips that were never used | |
| Worst of the four scenes by VMAF | at most +12 % | -2.6 % | **pass** |
| The 18 clips of the first report | median at most 1 point worse | VMAF -5.9 % after -1.4 %, SSIM -7.9 % after -2.9 % | **pass** |
| Time | at most that of `medium`, median | 0.89 times on the 18 clips, 0.81 times on the four scenes | **pass** |
| Valid files; 1, 2 and 4 threads equal | all | 272 of 272, 7,846 pictures | **pass** |
| Hostile input, 20 minutes | no fault | 33,913 runs, 0 faults | **pass** |
| Without `--final` | the same bytes | 96 files, all the same | **pass** |

Those of the first round, with the results of that time:

| Check | Pass | Stop | Result | |
|---|---|---|---|---|
| Valid files: ffmpeg, OpenH264 where it supports the form, our own decoder; at least 200 combinations | all | any left wrong | 272 of 272, 7,846 pictures | **pass** |
| Size at equal quality against x264 `medium`, median over at least 10 real clips, half of them not used for tuning | at most 10 % larger, in at most its time | x264 `veryfast` smaller and faster | VMAF -1.4 %, SSIM -2.9 % over 18 clips; -1.1 % and -1.3 % over the 7 that had no part in tuning; even these with the 7 worst of the others give -1.1 % and -1.7 %; 0.64 times the time | **pass** |
| Bit rate over a whole clip; `--max-size` | within 3 %; never exceeded | more than 10 % off | from files 50 of 54, the other 4 cannot be reached by any quality; 34 sizes, none exceeded. Through a pipe 45 of 54, 4 not reachable, the worst of the rest 10.9 % off | **pass** from files; **not held** through a pipe |
| Same result for 1, 2 and 4 threads | equal | unequal | equal in all combinations, also for rates through a pipe | **pass** |
| Damaged and hostile input, 1 hour | no crash, no hang over 5 s, bounded memory | a memory fault | 221,075 runs in 60 minutes, no fault, slowest 2.84 s, at most 276 MB | **pass** |

## Use

```
blood build h264enc.cli.main -o bbh264enc --release
bbh264enc --final film.y4m -o film.mp4
bbh264enc --final --quality 20 film.y4m -o film.mp4
bbh264enc --final --bitrate 5M film.y4m -o film.mp4
bbh264enc --final --max-size 700M film.y4m -o film.mp4
ffmpeg -i film.mov -f yuv4mpegpipe -strict -1 - | bbh264enc --final - -o film.mp4
bbconvert film.mp4 --height 720 --final -o small.mp4
```

| Option | Meaning |
|---|---|
| `--final` | the slow, thorough encoder described here. Without it everything is as before, byte for byte |
| `--quick` | about 0.7 of the time, files about 3 % larger |
| `--quality` | 12 to 51, 23 if nothing is said. The numbers are set so that the size is about that of x264 with the same CRF; for 60 pictures in a second x264 saves more at the same number |
| `--bitrate` | a file is looked at from beginning to end first, then encoded; if the rate is still missed by more than 3 %, once more. What comes through a pipe can only be looked at 40 pictures ahead |
| `--max-size` | bytes for the whole file. Input and output must be files. If one attempt is too large the file is made again, up to six times; if that does not help either there is an error and no file |
| `--gop` | the most pictures from one key frame to the next, 250 if nothing is said. New scenes get a key frame of their own |
| `--main-profile`, `--no-b-pictures`, `--no-filter` | for old or slow players |

The files are High profile, level by size and rate (4.1 for 1080p up to 30 pictures in a second, 4.2 for 60), 8 bit 4:2:0, progressive, at most 4 pictures to keep and 3 to reorder. Other packages use `h264enc.Studio` and `h264enc.Film`; the way is shown at the top of `libs/h264enc/final/film.blood`.

## Size at equal quality

BD-rate against x264 `medium`: by how much files are larger (+) or smaller (-) at equal quality, from four qualities each (20, 24, 28, 33 on both sides). 120 pictures of each clip, 8 seconds of the four film scenes, which took part in tuning.

| Clip | `--final`, VMAF | `--final`, SSIM | `--final`, PSNR | `--quick`, VMAF | `--quick`, SSIM | x264 `-tune ssim`, VMAF | x264 `-tune ssim`, SSIM | x264 `slow`, VMAF | x264 `slow`, SSIM | x264 `veryfast`, VMAF | x264 `veryfast`, SSIM |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pedestrian | -12 % | -16 % | -15 % | -8.0 % | -10 % | -8.4 % | -15 % | -3.9 % | +0.9 % | +17 % | -4.8 % |
| tractor | -1.5 % | -7.2 % | -4.8 % | +1.3 % | -1.2 % | +1.0 % | -12 % | -5.2 % | -3.1 % | +38 % | +5.7 % |
| riverbed | -11 % | -10 % | -10 % | -9.0 % | -7.1 % | -7.2 % | -13 % | -4.0 % | +2.4 % | +11 % | -5.5 % |
| glasshalf | -0.3 % | -9.2 % | -3.0 % | +3.6 % | -4.4 % | -11 % | -16 % | -3.3 % | -2.0 % | +23 % | +11 % |
| dota2 | -5.1 % | -3.6 % | -5.3 % | -3.0 % | -0.3 % | -2.9 % | -11 % | -3.9 % | -2.2 % | +37 % | +11 % |
| wikipedia | -42 % | -38 % | -40 % | -41 % | -36 % | -5.1 % | -4.1 % | -2.2 % | -0.6 % | +55 % | +31 % |
| worldcup | -11 % | -8.6 % | -11 % | -7.1 % | -1.6 % | -11 % | -13 % | -3.2 % | -3.9 % | +23 % | +7.7 % |
| walking | -2.4 % | -5.7 % | -6.0 % | +1.1 % | -1.4 % | +5.2 % | -12 % | -3.9 % | -0.3 % | +42 % | +4.3 % |
| station2 | +6.8 % | -3.9 % | +0.2 % | +14 % | +3.2 % | -5.8 % | -15 % | -9.5 % | -2.3 % | +50 % | +20 % |
| blue_sky | +11 % | -8.8 % | -4.7 % | +14 % | -5.1 % | -5.6 % | -17 % | -2.7 % | -2.2 % | +58 % | +7.1 % |
| rush_hour | -14 % | -22 % | -18 % | -11 % | -16 % | -11 % | -24 % | -5.4 % | +2.4 % | +20 % | -8.5 % |
| **sunflower** | -11 % | -14 % | -8.4 % | -9.1 % | -11 % | -6.9 % | -18 % | -5.3 % | +4.6 % | +43 % | +7.5 % |
| **bike** | -6.6 % | -3.6 % | -3.5 % | -4.3 % | +0.5 % | +1.2 % | -7.3 % | -0.3 % | +0.7 % | +21 % | +3.3 % |
| **motorcycle** | -4.0 % | -2.4 % | -0.9 % | -1.6 % | +1.1 % | +1.3 % | -8.8 % | -1.6 % | +0.1 % | +29 % | +3.6 % |
| **trees** | +11 % | +7.0 % | +4.7 % | +14 % | +10 % | +6.2 % | -8.7 % | -0.2 % | -2.5 % | +34 % | +11 % |
| **minecraft** | -5.2 % | +2.3 % | +2.7 % | -2.1 % | +5.5 % | -0.2 % | -7.8 % | -1.3 % | -1.4 % | +41 % | +16 % |
| **spreadsheet** | -25 % | -25 % | -23 % | -14 % | -11 % | -5.3 % | -8.6 % | -3.7 % | -3.9 % | +72 % | +58 % |
| **sniper** | -6.6 % | -3.1 % | -0.9 % | -5.0 % | -1.2 % | -0.6 % | -8.2 % | -0.1 % | -1.0 % | +33 % | +3.3 % |
| Median of all 18 | **-5.9 %** | **-7.9 %** | **-5.0 %** | **-3.6 %** | **-1.5 %** | **-5.2 %** | **-12 %** | **-3.5 %** | **-1.2 %** | **+35 %** | **+7.3 %** |
| Median of the 11 that took part in tuning | **-5.1 %** | **-8.8 %** | **-6.0 %** | **-3.0 %** | **-4.4 %** | **-5.8 %** | **-13 %** | **-3.9 %** | **-2.0 %** | **+37 %** | **+7.1 %** |
| **Median of the 7 others** | **-6.6 %** | **-3.1 %** | **-0.9 %** | **-4.3 %** | **+0.5 %** | **-0.2 %** | **-8.6 %** | **-1.3 %** | **-1.0 %** | **+34 %** | **+7.5 %** |
| Big Buck Bunny, 60 s | -14 % | -9.3 % | -14 % | -13 % | -5.2 % | -18 % | -12 % | | | | |
| Tears of Steel, 40 s | -2.6 % | -1.2 % | -4.9 % | -0.2 % | +5.3 % | -4.8 % | -9.6 % | | | | |
| Tears of Steel, 415 s | -5.9 % | -3.8 % | -3.6 % | -2.3 % | +2.5 % | -3.9 % | -9.0 % | | | | |
| Tears of Steel, 520 s | -3.7 % | -1.8 % | -0.6 % | -0.1 % | +3.6 % | -5.1 % | -9.7 % | | | | |

The same for VMAF NEG and chroma (PSNR), medians:

| | NEG | Chroma |
|---|---|---|
| `--final` | -6.0 % | -5.0 % |
| `--final`, first version | -3.4 % | +18 % |
| `--final --quick` | -4.2 % | -0.4 % |
| x264 `-tune ssim` | -5.8 % | +14 % |

- The first eleven clips took part in tuning: eight from the start; `station2` since it was used to find a fault (see "What the numbers taught"); `blue_sky` and `rush_hour` because parts of them are in two made-up clips, a fade and one with four scenes, that were looked at later. The last seven, in bold, were only measured.
- **x264 can do better than its defaults.** With `-tune ssim` its files are 12 % smaller by SSIM and 5 % by VMAF than those of plain `medium`. Against that, those of this encoder are at -4.3 % by VMAF and +6.1 % by SSIM.
- **Weak spots:** foliage in the wind (`trees`), slow rotation (`blue_sky`) and slow zoom (`station2`): +11 %, +11 % and +6.8 % by VMAF.
- Fades to and from black, a clip made with ffmpeg, first version: +5.0 % by VMAF, -9.9 % by SSIM. Before there were weights for them it was +41 % and +18 %. A clip with four scenes: -0.6 % and -5.8 %.

## Size and quality over time: the opponent

Time and size of x264 from `ultrafast` to `slow`, and of this encoder. The times of x264 are medians over six clips from the first round (3 runs, against `medium` in the same turn), those of this encoder over six clips now (5 runs, `results/final-quick.json`). Sizes are the medians over all 18 clips.

| | Time, median of six clips against `medium` | Range | Size, VMAF | Size, SSIM |
|---|---|---|---|---|
| x264 `ultrafast` | 0.16 | 0.10 to 0.31 | +92 % | +192 % |
| x264 `superfast` | 0.30 | 0.20 to 0.54 | +54 % | +25 % |
| x264 `veryfast` | 0.40 | 0.34 to 0.60 | +35 % | +7.3 % |
| x264 `faster` | 0.58 | 0.51 to 0.90 | +7.1 % | -0.3 % |
| x264 `fast` | 0.77 | 0.72 to 0.86 | +6.0 % | +0.9 % |
| x264 `medium` | 1.00 | 1.00 to 1.00 | +0.0 % | +0.0 % |
| x264 `slow` | 1.55 | 1.36 to 1.81 | -3.5 % | -1.2 % |
| **`bbh264enc --final --quick`** | 0.68 | 0.54 to 0.87 | -3.6 % | -1.5 % |
| **`bbh264enc --final`** | 1.04 | 0.85 to 1.32 | -5.9 % | -7.9 % |

The times of this encoder in the table are those with the same quality number as x264 (23), where some files are larger than those of x264 (`dota2`: 4.69 MB, 2.67 MB). At equal quality `--final` takes 0.89 times as long, see "Speed".

**The best command.** Six ways to call `medium` took turns on three clips (`results/final-opponent.json`). With `-threads 12` instead of its own choice of 6 it took 0.81 to 1.06 times as long, with 4 or 5 more often longer than shorter. `-tune ssim` took 0.83 to 0.98 times as long. The table and the marks use plain `medium`, as the task was set. Those are times of the first round. In the runs for this one `-tune ssim` took 1.06 times as long as `medium`.

```
ffmpeg -i IN.y4m -c:v libx264 -preset medium -crf 23 OUT.mp4
ffmpeg -i IN.y4m -c:v libx264 -preset medium -tune ssim -threads 12 -crf 23 OUT.mp4     # best by both measures
```

## Speed

Whole programs, raw pictures in memory (Y4M in /dev/shm) to an MP4 file in memory, 120 pictures. Median of 10 runs after a warm-up, taken in turns, with the lowest and highest. x264 `medium` with CRF 23; `bbh264enc --final` with the largest quality number at which both VMAF and SSIM are not below those of x264, worked out from the curves.

| Clip | Q | x264 `medium` | `--final` | Share of the time | Size | Processor time | Memory |
|---|---|---|---|---|---|---|---|
| pedestrian | 23 | 3.87 s (3.12 to 5.42) | 3.31 s (2.57 to 4.11) | 0.86 | 2.92 MB, 2.75 MB | 12.9 s, 12.0 s | 591 MB, 233 MB |
| tractor | 24 | 3.78 s (3.46 to 5.35) | 3.33 s (3.13 to 4.35) | 0.88 | 5.11 MB, 4.86 MB | 12.6 s, 12.0 s | 588 MB, 241 MB |
| riverbed | 21 | 9.40 s (6.91 to 16.97) | 6.95 s (5.03 to 11.52) | 0.74 | 12.72 MB, 14.47 MB | 32.3 s, 26.5 s | 608 MB, 252 MB |
| glasshalf | 23 | 3.26 s (2.97 to 3.86) | 2.62 s (2.48 to 2.98) | 0.80 | 3.65 MB, 3.70 MB | 10.6 s, 9.3 s | 596 MB, 234 MB |
| dota2 | 27 | 3.56 s (3.25 to 3.73) | 3.23 s (2.95 to 3.44) | 0.91 | 2.67 MB, 2.65 MB | 11.0 s, 9.7 s | 590 MB, 229 MB |
| wikipedia | 25 | 1.16 s (1.09 to 1.40) | 1.22 s (1.11 to 1.28) | 1.06 | 0.94 MB, 0.59 MB | 3.6 s, 4.3 s | 600 MB, 229 MB |
| worldcup | 23 | 3.88 s (3.64 to 4.30) | 3.26 s (3.07 to 3.66) | 0.84 | 2.91 MB, 2.93 MB | 12.8 s, 11.7 s | 586 MB, 232 MB |
| walking | 24 | 5.20 s (4.68 to 5.69) | 4.65 s (4.46 to 5.11) | 0.90 | 10.63 MB, 10.60 MB | 17.0 s, 17.6 s | 598 MB, 216 MB |
| station2 | 22 | 3.17 s (2.73 to 3.57) | 2.93 s (2.55 to 3.49) | 0.93 | 2.00 MB, 2.65 MB | 10.1 s, 10.7 s | 584 MB, 244 MB |
| blue_sky | 23 | 3.89 s (3.45 to 4.38) | 2.89 s (2.56 to 3.51) | 0.74 | 2.81 MB, 2.56 MB | 12.5 s, 10.6 s | 591 MB, 235 MB |
| rush_hour | 23 | 4.40 s (3.53 to 5.25) | 3.96 s (3.10 to 4.54) | 0.90 | 2.69 MB, 2.56 MB | 14.3 s, 14.2 s | 590 MB, 236 MB |
| sunflower | 23 | 2.46 s (2.36 to 2.84) | 2.07 s (1.92 to 2.16) | 0.84 | 1.69 MB, 1.70 MB | 7.6 s, 7.4 s | 585 MB, 234 MB |
| bike | 23 | 9.31 s (8.88 to 10.05) | 7.71 s (7.45 to 8.29) | 0.83 | 17.60 MB, 18.98 MB | 32.2 s, 29.1 s | 599 MB, 259 MB |
| motorcycle | 23 | 7.72 s (5.98 to 8.27) | 6.94 s (5.55 to 7.83) | 0.90 | 16.05 MB, 17.50 MB | 26.8 s, 25.3 s | 593 MB, 262 MB |
| trees | 23 | 7.04 s (5.78 to 8.06) | 6.08 s (5.26 to 6.94) | 0.86 | 12.38 MB, 15.12 MB | 22.5 s, 22.1 s | 610 MB, 248 MB |
| minecraft | 26 | 5.84 s (5.47 to 6.23) | 5.53 s (5.27 to 5.77) | 0.95 | 7.23 MB, 8.33 MB | 19.3 s, 20.1 s | 599 MB, 251 MB |
| spreadsheet | 25 | 2.10 s (1.52 to 2.79) | 1.91 s (1.57 to 2.91) | 0.91 | 1.24 MB, 1.01 MB | 5.9 s, 6.5 s | 593 MB, 229 MB |
| sniper | 23 | 5.52 s (5.24 to 6.07) | 5.68 s (5.27 to 6.18) | 1.03 | 18.62 MB, 20.26 MB | 19.2 s, 21.0 s | 596 MB, 263 MB |
| **Median** | | | | **0.89** | +0 % | 0.97 times | 592 MB, 234 MB |

The four scenes: Big Buck Bunny, 60 s 0.86 times, Tears of Steel, 40 s 0.79 times, Tears of Steel, 415 s 0.79 times, Tears of Steel, 520 s 0.83 times.

- With whole quality numbers and both measures at least equal the sizes in this table are not a comparison at equal quality; the curves above are.
- The machine is shared and uneven, as the ranges show. Turns keep the comparison fair.

Threads, medians of 3 runs in seconds (`results/final-threads.json`):

| Clip | x264 `medium`, 1 thread | `--final`, 1 thread | 2 threads | 4 threads |
|---|---|---|---|---|
| pedestrian | 10.82 | 9.48 | 5.32 | 2.98 |
| walking | 14.29 | 15.61 | 8.77 | 4.34 |
| sunflower | 6.98 | 6.49 | 3.44 | 2.00 |

So on one core it takes 0.88 to 1.09 times as long as `medium`, and four are used to 3.2 to 3.6 times. At 1080p four threads need about 235 MB and one thread 170 MB. A 4K clip needed 580 MB, x264 1750 MB.

## Bit rate and size

All 18 clips with 1.5, 4 and 10 Mbit/s, and with `--max-size` for 2 and 6 Mbit/s (`results/final-rate.json`):

| | Cases | Within 3 % | Not reachable by any quality | Largest miss of the rest | Median miss |
|---|---|---|---|---|---|
| `--bitrate`, from a file | 54 | 49 | 5 | 2.2 % | 0.2 % |
| `--bitrate`, through a pipe | 54 | 40 | 5 | 5.4 % | 1.4 % |
| `--max-size` | 34 | 32 | 1 | 8.5 % below | 0.9 % below |

- None of the sizes was exceeded. 2 more cases were refused with an error, because even the worst quality is too large.
- A rate that is missed by more than 3 % from a file gets a second try with a corrected aim.
- Through a pipe the misses are clips of 2 to 5 seconds whose hard part comes last.

## How it works

Written from Rec. ITU-T H.264 and published papers. No source of x264, FFmpeg, OpenH264 or JM was read; they were only run. The code is in `libs/h264enc/final/`; tables, the 4x4 and 8x8 transforms and the edge filters are those of the packages in this repository.

- **Looking ahead** (`ahead.blood`). The most common motions of a picture are tried for every block. Every picture is first compared at half its size with those 1, 2, 4 and 8 before it, and with those around it. From that follow new scenes, groups of 1, 2, 4 or 8 pictures with B pictures between them that refer to each other, fades, and where motion search begins.
- **Quality by what lives on** (`film.blood`). A macroblock that many later ones are made from gets a smaller QP. The idea is from Garrett-Glaser, "A novel macroblock-tree algorithm for high-performance optimization of dependent video coding in H.264/AVC". A block that moves passes on only 80 % of its quality here, because samples between samples are blurred. Busy macroblocks get a larger QP. Chroma gets one 2 steps smaller than usual.
- **Motion** (`search.blood`). Three earlier pictures for P, two and a later one for B. Every place that is tried gives a cost for each 8x8 block, too; that tells whether dividing is worth a closer look. The samples between the samples are worked out once for each picture.
- **Decisions** (`decide.blood`, `both.blood`, `within.blood`). What looks good by transformed differences is compared by true distortion and the price in bits with the CABAC states of the moment. What comes near the best is worked out as it would be written. A difference in the amount of fine detail counts a little, too. Distortion is counted in steps of the quantiser, so that one price for a bit fits every QP.
- **Levels** (`levels.blood`). Each level is chosen between two values and zero by the same measure.
- **Rate** (`purse.blood`). The level for the whole file follows from what the survey found. Sizes count only from a fixed number of pictures later on, so the result does not depend on the threads.
- **Threads.** Each thread encodes a picture while the next ones follow a few rows behind. B pictures are handed out one group later than they could be, so that threads do not wait for the picture before.

## What each tool is worth

Measured with the first version. How much larger files become without it, median of seven short clips (60 pictures, tuning clips only; x264 is not involved).

| Without | VMAF | SSIM | Largest loss (SSIM) |
|---|---|---|---|
| a smaller QP for what lives on | +15 % | +19 % | +28 %, pedestrian |
| the filter for block edges | +1.0 % | +10 % | +22 %, worldcup |
| B pictures | -0.1 % | +8.4 % | +20 %, pedestrian |
| a larger QP for busy macroblocks | -7.4 % | +6.2 % | +17 %, wikipedia |
| the 8x8 transform (Main profile) | +8.1 % | +5.2 % | +9.7 %, pedestrian |
| choosing levels by their price (rounding instead) | +8.0 % | +1.9 % | +3.4 %, station2 |
| dividing macroblocks for motion | +1.5 % | +1.7 % | +3.6 %, wikipedia |
| more than one earlier picture | +0.5 % | +1.2 % | +3.9 %, wikipedia |
| a smaller QP for key pictures (3 steps) | +1.2 % | +0.8 % | +3.2 %, dota2 |
| groups of eight pictures | +0.0 % | +0.0 % | +0.0 %, tractor |
| weights for fades, on a clip that fades in and out | +34 % | +37 % | |

- A larger QP for busy macroblocks is a trade: it costs 7 % by VMAF and gains 6 % by SSIM. It was 0.85 of a step for each doubling of the variance, because both measures count, and is a whole one since the second round.
- B pictures gain nothing by VMAF here, and 8 % by SSIM; they are also what keeps four threads busy.
- Groups of eight pictures were never chosen in these clips. They pay in videos that stand nearly still and cost about 5 % of the time. They could go.

### What the numbers taught

- The first complete version was 38 to 51 % larger than x264 `medium`. One line was at fault: the price of a negative level was looked up as that of a huge one. Every file was valid all the same, so only the comparison with x264 showed it.
- On the slow zoom of `station2` P pictures came out better than the key picture before them, each one paying again for the same detail. A smaller QP for key pictures and the loss through motion closed about a third of the gap, and helped nearly all other clips.
- Lower prices for bits than the usual lambda (0.85 * 2 ^ ((QP - 12) / 3)) were better: 61 % of it for motion, 72 % without (65 % since the second round).
- Tried and dropped: more reluctance to code single small levels, two of the three starting tables of CABAC in turn, a floor under costs when groups are chosen, comparing 8x8 blocks already in whole samples.

## Checks

- The checks of this list were repeated with the second version, except for the long film, the time of the fast encoder, and `bbconvert` with damaged movies.
- `tools/check_final.py`: 272 combinations, 16x16 to 3840x2160, 1 to 75 pictures, qualities 12 to 51, rates and sizes, clips, noise, extreme noise, cuts, fast motion, scenes, stills, fades, scrolling. Each with one of six forms (High or Main profile, with or without B pictures and filter). FFmpeg 6.1.1 and `bbh264` must give exactly the encoder's own pictures, FFmpeg without a word, from the stream and from the MP4 file with its times and key frames. One size was refused, rightly: noise does not fit into it.
- **OpenH264 2.7.0 can only judge files without B pictures**: all 90 are right. It filters B pictures wrongly, and without the filter it still gets a block wrong now and then, in 6 of 32 files of x264 as well. Of the 90 files with B pictures and without the filter it agrees with 89. The version 2.4.1 of Ubuntu gets B pictures of x264 wrong as soon as motion is derived.
- The check found three faults that ffmpeg forgives or no single run shows: steps of the QP beyond what the standard allows (our own decoder refused them), waiting for ever with one thread and long groups, and bytes that could depend on when the end of a pipe was seen. All are repaired and have tests or cases.
- 15 Blood tests: the fast functions against the formulas of the standard, bins read back by the arithmetic decoder that the standard describes, prices against bins counted one by one, films through the decoder of this repository, rates, sizes, wrong use. The tests of all packages pass after merging main.
- 96 files of the fast encoder, with six sets of options, are byte for byte those of main before this work. It is as fast as it was: 0.95 to 1.02 times the time and 0.99 to 1.02 times the processor time on six clips, 10 runs each in turns (`results/final-fast-way.json`).
- `tools/hostile.py --final`: 21 minutes with the second version (`results/final-hostile.txt`), 33,913 runs, 0 faults, slowest 4.53 s, largest 153 MB, while two other checks ran on the same four cores. With the first version it was an hour with 221,075 runs and no fault: damaged headers, absurd sizes and options, short and endless input, random pictures. One accepted file in eight was decoded by FFmpeg and was exactly the encoder's own pictures.
- Memory with a long film: 1,440 pictures of 1080p through a pipe, four of the clips in turn, took 520 to 540 MB from the first seconds to the end; a file needs less than half, because pictures wait in the file.
- `bbconvert`: its tests, and 313,870 damaged movies, a quarter of them with `--final`.

## Limits

- 8 bit 4:2:0, progressive, even sizes from 16x16. Everything else is refused with a message.
- No blocks smaller than 8x8 move on their own, no field coding, no buffer model (HRD), no limit on the bit rate of short stretches. Streaming needs those.
- Vertical motion of more than 124 samples between a picture and the one it refers to is not found.
- QPs below 12 are not used, so rates that need them are not reached (`wikipedia` with 3 Mbit/s and more).
- Where nearly nothing can be predicted, as in the running water of `riverbed`, pictures look like new scenes, and every 12th becomes a key picture. The files are 9 to 11 % smaller than those of x264 there all the same.
- Weights for fades are used in P pictures only, and one for the whole picture.
- With `--bitrate` or `--max-size` at most 8 pictures are in work, so more than about 6 threads hardly help.

## Not known

- How files look to people. Nearly all decisions were made by VMAF and SSIM.
- Hardware players, phones and browsers: none was tried. The files keep to the levels, to 4 kept pictures and to profiles that x264 uses, too.
- How it does with more than four processors, on other processors, and on long films. The clips have 120 pictures.

## Faults and traps found in Blood 0.0.25

1. **Whether a small function is put into its caller depends on where the caller lies.** The compiler splits a program into parts and copies small functions from one part to another only up to some number. The rest are called, also with `@inline(always)`, and there is no message. An edit in another file made the comparison of 16x16 samples three times as slow and the whole encoder 40 % slower. The way out: hot functions that contain their helpers written out, and a look at the symbols of the finished program for helpers that should not be there.
2. `blood check` accepts a function that passes a callback parameter on from inside of `scope { try .. }`; `blood build` then refuses it with "BIR ownership rule UseUninit".
3. Shuffles written with lanes of 16 bits are built from two or three instructions where one exists. Written with lanes of 32 and 64 bits (`f32x8`, `f64x4`) the right one is found.

## Clips and tools

Clips from the Xiph collection (media.xiph.org), the first 120 pictures. None is in the repository.

| Clips | Source and terms |
|---|---|
| pedestrian, tractor, riverbed, station2, blue_sky, sunflower, rush_hour | derf collection, from TU Munich: "Restrictions of use: No restrictions" |
| glasshalf | AOM test set, Blender, CC BY 4.0 |
| wikipedia; spreadsheet | AOM test set: Thomas Daede, CC0; Netflix, CC BY 4.0 |
| worldcup; walking; trees | AOM test set: James Leslie Skinner; Victor Cherepanov; Hangyu Kuang, all CC BY-SA 4.0 |
| bike, motorcycle; sniper | AOM test set: Neil Birkbeck; [bass]-The Black Knight, CC BY-SA 4.0 |
| dota2, minecraft | AOM test set, public domain, may show protected works |

The four film scenes come from https://download.blender.org/demo/movies/: `bbb_sunflower_1080p_30fps_normal.mp4` and `tears_of_steel_1080p.mov`, both (CC) Blender Foundation, CC BY 3.0. Only the pictures were used; the soundtrack of Tears of Steel has other terms.

```
ffmpeg -ss 60 -t 8 -i bbb_sunflower_1080p_30fps_normal.mp4 -an -vf format=yuv420p,setsar=1 -strict -1 bbb60.y4m
ffmpeg -ss 40 -t 8 -i tears_of_steel_1080p.mov -an -vf format=yuv420p,setsar=1 -strict -1 tos40.y4m      # and 415, 520
```

**Left out because of their terms:** the SVT clips (crowd_run, old_town, park_joy, in_to_tree and others: "only .. for the purpose of developing, testing and presenting technology standards"), the NTIA clips (touchdown, rush_field_cuts and others: research only, "upon your acceptance of these terms"), and `Life` ("for benchmarking, research, and testing only"). Some of them were used in earlier reports.

OpenH264 2.7.0 was built from source (BSD, two clauses; its text was read first). ffmpeg 8.1.4: BtbN/FFmpeg-Builds, GPL 3.

## Doing it again

```
python3 libs/h264enc/tools/check_final.py bbh264enc openh264 bbh264 out.jsonl CLIPS      # small versions of the clips are enough
python3 libs/h264enc/tools/curves.py run final-curves.json FFMPEG bb "bbh264enc {clip} --final --quality {q} -o {out}" 20,24,28,33 CLIPS
python3 libs/h264enc/tools/curves.py run final-curves.json FFMPEG medium "FFMPEG -v error -i {clip} -c:v libx264 -preset medium -crf {q} -f h264 {out}" 20,24,28,33 CLIPS
python3 libs/h264enc/tools/curves.py show final-curves.json medium bb
python3 libs/h264enc/tools/bench_final.py bbh264enc FFMPEG final-speed.json CLIPS --cases medium,bb --curves final-curves.json --name bb
python3 libs/h264enc/tools/rate_final.py bbh264enc final-rate.json CLIPS
python3 libs/h264enc/tools/hostile.py bbh264enc 60 --final
python3 libs/h264enc/tools/bench_fast.py OLD_BBH264ENC bbh264enc final-fast-way.json CLIPS
python3 libs/h264enc/tools/prices.py > libs/h264enc/final/prices.blood
```

Raw results are in `libs/h264enc/results/`, in the files that begin with `final`.
