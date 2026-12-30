#!/bin/sh
# For a machine with an NVIDIA card but only CUDA and OpenCL: checks the kernels, then races the filters alone against ffmpeg's.
#
#   sh compute.sh [MINUTES]      default 14; the script ends by itself before that, with what it has
#   sh compute.sh check          only the checks, no times: all kernels in all cases, a fault on purpose, and each command of the race once.
#                                Seconds to about a minute
#
# It sends nothing anywhere, installs nothing, and everything lies in its own folder. The one exception: if the driver's OpenCL library
# has no entry in /etc/OpenCL/vendors, that file of one line is written. Results: results.json, results.txt, and the same between the lines
# BEGIN RESULTS and END RESULTS. Exit status: 0 done, 2 wrong use, 3 the machine cannot do it, 4 the kernels give wrong pictures.
set -u
cd "$(dirname "$0")" || exit 2
only=
minutes=${1:-14}
if [ "$minutes" = check ]; then only=--check-only minutes=6; fi
case $minutes in ''|*[!0-9]*) echo "usage: sh compute.sh [MINUTES | check]" >&2; exit 2 ;; esac
end=$(($(date +%s) + minutes * 60))
stop() {
  echo "STOPPED: $1" > results.txt
  printf '{"stopped": "%s"}\n' "$1" > results.json
  echo "BEGIN RESULTS"; cat results.txt results.json; echo "END RESULTS"
  exit 3
}
[ "$(uname -s) $(uname -m)" = "Linux x86_64" ] || stop "this kit is for Linux on x86_64"
for f in bbnvidia kernels.ptx compute.py ffmpeg.tar.xz clips/SHA256SUMS; do [ -s "$f" ] || stop "the kit is incomplete: $f is missing"; done
grep -q avx2 /proc/cpuinfo || stop "the processor has no AVX2, which programs built with Blood need"
command -v python3 >/dev/null || stop "python3 is missing"
(cd clips && sha256sum -c --quiet SHA256SUMS) || stop "the clips are damaged; copy the kit again"
chmod +x bbnvidia
./bbnvidia >/dev/null 2>&1
[ $? = 2 ] || stop "bbnvidia does not start on this system; it needs glibc 2.34 or later"

if [ -z "${BBN_DRY:-}" ] && ! grep -qs nvidia /etc/OpenCL/vendors/*.icd; then
  if ldconfig -p 2>/dev/null | grep -q libnvidia-opencl.so.1 || ls /usr/lib*/libnvidia-opencl.so.1 /usr/lib/*/libnvidia-opencl.so.1 >/dev/null 2>&1; then
    mkdir -p /etc/OpenCL/vendors 2>/dev/null
    echo libnvidia-opencl.so.1 > /etc/OpenCL/vendors/nvidia.icd 2>/dev/null || echo "the entry for OpenCL cannot be written; its commands will be missing"
  fi
fi
exec python3 -I compute.py --deadline "$end" $only ${BBN_DRY:+--dry-run}
