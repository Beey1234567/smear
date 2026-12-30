#!/bin/bash
# The conformance streams of ISO/IEC 11172-4 and some of MPEG-2: fetch.sh DIR
# They are test data of FFmpeg and of minimp3; only the streams and samples are fetched, no program.
mkdir -p "$1" && cd "$1" || exit 1
fate=https://fate-suite.ffmpeg.org/mp3-conformance mini=https://raw.githubusercontent.com/lieff/minimp3/master/vectors
for f in compl he_32khz he_44khz he_48khz he_mode hecommon si si_block si_huff sin1k0db; do for e in bit pcm; do printf 'url=%s\noutput=%s\n' "$fate/$f.$e" "$f.$e"; done; done > list
for f in M2L3_bitrate_16_all M2L3_bitrate_22_all M2L3_bitrate_24_all M2L3_compl24 M2L3_noise l3-test45 l3-test46; do for e in bit pcm; do printf 'url=%s\noutput=%s\n' "$mini/$f.$e" "$f.$e"; done; done >> list
curl -s -f -Z --retry 2 -K list; rm list; sha256sum ./*
