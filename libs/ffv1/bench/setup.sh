#!/bin/bash
# Prepares a fresh Linux machine: ffmpeg from the system and Blood 0.0.25 in ~/blood.
set -eu
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ffmpeg python3 time mediainfo mkvtoolnix > /dev/null
if [ ! -x ~/blood/blood ]; then
  mkdir -p ~/blood
  curl -fsSL https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz | tar xz -C ~/blood
fi
~/blood/blood --version
ffmpeg -hide_banner -version | head -1
lscpu | grep -E 'Model name|^CPU\(s\)|MHz|L2|L3'
