#!/bin/sh
# The whole job, file to file: checks and times bbnvidia against ffmpeg on a Linux machine with an NVIDIA card and all driver libraries.
#
#   sh run.sh check           only the checks, no times: all kernels, and every command of both sides once. One to three minutes
#   sh run.sh [MINUTES]       checks and race; default 45. It ends by itself before that, with what it has
#
# It sends nothing anywhere. Results are in results.json and results.txt next to this script, written again after every job; every job is
# also printed at once between BEGIN PART and END PART, and everything at the end between BEGIN RESULTS and END RESULTS.
# Exit status: 0 done, 2 wrong use, 3 the machine cannot do it (the reason is printed), 4 the kernels give wrong pictures.
set -u
cd "$(dirname "$0")" || exit 2
here=$(pwd)
only=
minutes=${1:-45}
if [ "$minutes" = check ]; then only=--check-only minutes=${2:-10}; fi
case $minutes in ''|*[!0-9]*) echo "usage: sh run.sh [MINUTES | check]" >&2; exit 2 ;; esac
start=$(date +%s)
stop() {
  echo "STOPPED: $1" > results.txt
  printf '{"stopped": "%s"}\n' "$1" > results.json
  echo "BEGIN RESULTS"; cat results.txt results.json; echo "END RESULTS"
  exit 3
}
say() { echo "[$(($(date +%s) - start)) s] $*"; }

[ "$(uname -s) $(uname -m)" = "Linux x86_64" ] || stop "this kit is for Linux on x86_64"
for f in bbnvidia kernels.ptx kit.py ffmpeg.tar.xz media/SHA256SUMS; do [ -s "$f" ] || stop "the kit is incomplete: $f is missing"; done
grep -q avx2 /proc/cpuinfo || stop "the processor has no AVX2, which programs built with Blood need"
if [ ! -x bin/ffprobe ]; then
  mkdir -p bin
  tar xf ffmpeg.tar.xz -C bin --strip-components=2 --wildcards '*/bin/ffmpeg' '*/bin/ffprobe' || stop "ffmpeg.tar.xz cannot be unpacked"
fi
chmod +x bbnvidia
./bbnvidia >/dev/null 2>&1
[ $? = 2 ] || stop "bbnvidia does not start on this system; it needs glibc 2.34, that is Ubuntu 22.04 or later"
(cd media && sha256sum -c --quiet SHA256SUMS) || stop "the clips are damaged; copy the kit again"

# Some machines keep the driver's libraries in a folder of their own, which the system does not search (Google Colab: /usr/lib64-nvidia).
# Such a folder is put in front for this script and what it starts.
folder_of() {
  for d in $(echo "${LD_LIBRARY_PATH:-}" | tr ':' ' ') /usr/lib64-nvidia /usr/lib/nvidia /usr/lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu/nvidia/current /usr/lib64 /usr/local/nvidia/lib64; do
    [ -e "$d/$1" ] && { echo "$d"; return 0; }
  done
  return 1
}
listed() { ldconfig -p 2>/dev/null | grep -q "$1"; }
add_folders() {
  for l in libcuda.so.1 libnvcuvid.so.1 libnvidia-encode.so.1 libGLX_nvidia.so.0 libnvidia-opencl.so.1; do
    listed "$l" && continue
    d=$(folder_of "$l") || continue
    case ":${LD_LIBRARY_PATH:-}:" in *":$d:"*) ;; *) LD_LIBRARY_PATH="$d${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"; export LD_LIBRARY_PATH; say "the driver's libraries are in $d" ;; esac
  done
}
has() { listed "$1" || folder_of "$1" >/dev/null; }
add_folders

# A card at all? 10de is NVIDIA's number on the bus.
card=no
for d in /sys/bus/pci/devices/*; do
  [ "$(cat "$d/vendor" 2>/dev/null)" = 0x10de ] || continue
  case $(cat "$d/class" 2>/dev/null) in 0x03*) card=yes ;; esac
done
[ $card = yes ] || [ -e /dev/nvidiactl ] || [ -e /dev/dxg ] || nvidia-smi >/dev/null 2>&1 || [ -n "${BBN_ANY_MACHINE:-}" ] || stop "there is no NVIDIA card in this machine"

apt=no
export DEBIAN_FRONTEND=noninteractive
refresh() { [ $apt = no ] || [ -n "${fresh:-}" ] || { timeout 180 apt-get update -qq >/dev/null 2>&1; fresh=yes; }; }
if [ "$(id -u)" = 0 ] && command -v apt-get >/dev/null && [ -z "${BBN_ANY_MACHINE:-}" ]; then apt=yes; fi
install() {
  [ $apt = yes ] || return 1
  refresh
  say "installing $*"
  timeout 600 apt-get install -y -qq --no-install-recommends "$@" >apt.log 2>&1
}
command -v python3 >/dev/null || install python3 || stop "python3 is missing and cannot be installed"

if ! nvidia-smi >/dev/null 2>&1 && [ -z "${BBN_ANY_MACHINE:-}" ]; then
  # A bare image. The server driver of Ubuntu brings its kernel module ready made, so usually no restart is needed.
  install nvidia-headless-580-server nvidia-utils-580-server
  modprobe nvidia 2>/dev/null
  nvidia-smi >/dev/null 2>&1 || stop "there is a card but no working driver; take an image that has one, or restart the machine once and run this again"
fi
if [ -z "${BBN_ANY_MACHINE:-}" ]; then
  driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)
  major=${driver%%.*}
  # bbnvidia needs encoder interface 12.1 (driver 530), the ffmpeg of this kit 13.0 (driver 570).
  [ "$major" -ge 570 ] 2>/dev/null || stop "the driver $driver is too old: ffmpeg 9.1 needs 570 or later for the encoder"
  say "driver $driver, $(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"

  # Decoder, encoder and Vulkan are packages of their own on Ubuntu. They must have the version of the running driver, else they stay away.
  for pair in compute:libcuda.so.1 decode:libnvcuvid.so.1 encode:libnvidia-encode.so.1 gl:libGLX_nvidia.so.0; do
    has "${pair#*:}" && continue
    refresh
    for kind in "-server" ""; do
      version=$(apt-cache madison "libnvidia-${pair%%:*}-$major$kind" 2>/dev/null | awk -v d="$driver" '$3 ~ "^"d {print $3; exit}')
      [ -n "$version" ] && install "libnvidia-${pair%%:*}-$major$kind=$version" && break
    done
  done
  ldconfig 2>/dev/null
  add_folders
fi
has libcuda.so.1 || stop "the driver has no CUDA library (libcuda.so.1) and it cannot be installed"
has libnvcuvid.so.1 || stop "the driver has no decoder library (libnvcuvid.so.1) and it cannot be installed; in a container, NVIDIA_DRIVER_CAPABILITIES must contain video"
has libnvidia-encode.so.1 || stop "the driver has no encoder library (libnvidia-encode.so.1) and it cannot be installed; in a container, NVIDIA_DRIVER_CAPABILITIES must contain video"

# For the opponent: Vulkan and OpenCL find the driver through small text files. Where one is missing, one in this folder does.
vulkan_works() { bin/ffmpeg -hide_banner -v verbose -init_hw_device vulkan=vk -f lavfi -i nullsrc -frames:v 1 -f null - 2>&1 | grep "selected:" | grep -qiE "nvidia|tesla|geforce|quadro"; }
if [ -z "${BBN_ANY_MACHINE:-}" ]; then
  for f in /etc/vulkan/icd.d/nvidia_icd.json /usr/share/vulkan/icd.d/nvidia_icd.json; do [ -z "${VK_DRIVER_FILES:-}" ] && [ -s $f ] && export VK_DRIVER_FILES=$f; done
  # The driver offers Vulkan through two libraries; the second one needs nothing of X11.
  offer_vulkan() {
    for l in libGLX_nvidia.so.0 libEGL_nvidia.so.0; do
      has $l || continue
      d=$(folder_of $l) && l=$d/$l
      printf '{"file_format_version": "1.0.0", "ICD": {"library_path": "%s", "api_version": "1.3.277"}}\n' "$l" > nvidia_icd.json
      export VK_DRIVER_FILES="$here/nvidia_icd.json"
      if vulkan_works; then say "wrote an entry for Vulkan: $l"; return 0; fi
    done
    return 1
  }
  if ! vulkan_works && ! offer_vulkan; then
    install libx11-6 libxext6 libvulkan1
    vulkan_works || offer_vulkan || say "Vulkan does not work on the card here: ffmpeg's commands with nlmeans_vulkan and libplacebo will be missing"
  fi
fi
if [ -z "${BBN_ANY_MACHINE:-}" ] && ! grep -qs nvidia /etc/OpenCL/vendors/*.icd && has libnvidia-opencl.so.1; then
  mkdir -p opencl && echo libnvidia-opencl.so.1 > opencl/nvidia.icd
  export OCL_ICD_VENDORS="$here/opencl/"
  say "wrote an entry for OpenCL"
fi
exec python3 -I kit.py --deadline $((start + minutes * 60)) $only ${BBN_ANY_MACHINE:+--dry-run}
