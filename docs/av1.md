# AV1 decoder in Blood: `bbav1`

## Usage

```
bbav1 decode FILE [--frames N] [--threads N] -o OUT
```

`FILE` is an MP4, an IVF file, or a plain stream of units, either with sizes in the units (section 5 of the specification) or around them (Annex B). `OUT` gets the pictures as planar 4:2:0 in the order in which they are shown; `-` is the standard output. With 10 bits a sample takes two bytes, the lower one first. Video without colour gets grey chroma planes. `--threads` says how many threads decode; without it there are twice as many as processors, and with 1 everything happens in one thread. The exit status is 0, 1 for a video that is refused or damaged or a file error, and 2 for wrong use.

A movie's edit list is followed: pictures that it hides are not written. ffmpeg with dav1d writes them in some cases; the clips for timing have none.

**From other packages.** `av1.Video.next` gives one picture after the other. The caller starts the threads, or none:

```blood
let crew = av1.Crew.new(processors)
let v = av1.Video.new(move units, av1.Options { threads: 8 })     // units from av1.Units.open
scope {
    // fork { crew.work(data) }, eight times
    while v.next(crew, data)? is .Some(f) {
        // f.width, f.height, f.depth, f.grey, f.time, f.write(mut out)
        crew.give_back(move f)
    }
    crew.stop()
}
```

`libs/av1/cli/main.blood` has it in full. WebM is not read yet; a caller that takes the packets from `libs/mkv/` would need another form in `libs/av1/units.blood`.

## Limitations

| Form | When |
|---|---|
| High profile (4:4:4), professional profile (4:2:2, 12 bits), undefined profiles, RGB | at the sequence header |
| Lists of tiles (large scale tile coding) | where they occur |
| Pictures above level 6.2: 35,651,584 samples, 16384 wide, 8704 high | at the frame header, before memory is taken |
| A frame that refers to a picture that is not there, for example when a stream begins in the middle | at the frame header |

Of a stream with layers the first operating point is decoded and the last picture of each temporal unit is shown.
