# Inspect media with smear-probe

The [Homebrew and archive installs](../README.md#install) include
`smear-probe`. It is the smear executable running under a different name.
For a local source build, run `ln -s smear build/smear-probe` once.

```sh
smear-probe -v error -show_streams -of json film.mp4
smear-probe -v error -show_entries format=duration -of csv=p=0 film.mp4
smear-probe -v error -select_streams a -show_entries stream=index,codec_name -of json film.mp4
```

Probe mode can inspect streams, format, chapters, packets and metadata.
Frame inspection and other unsupported queries go to ffprobe. Native output
targets the ffprobe 6.1 layout. If another version is installed, the default
policy can delegate to it to preserve the output format.

Use `SMEAR_SAY=1` to see which program answered. Set `SMEAR_FFPROBE` to
point to a specific ffprobe executable. [Routing options](dropin.md#check-the-route)
also apply to probing.
