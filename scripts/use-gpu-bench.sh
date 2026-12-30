#!/bin/zsh
# Installs blood-use-gpu 0.3.0 under ~/smear/tools and measures it, see docs/benchmark-mac.md.
set -e
HERE=${0:A:h}
T=${TOOLS:-$HOME/smear/tools}/use-gpu
mkdir -p $T && cd $T
[ -d node_modules/blood-use-gpu ] || npm install --ignore-scripts --no-audit --no-fund --cache $T/cache --prefix $T blood-use-gpu@0.3.0
N=node_modules/blood-use-gpu/blood/use_gpu/native
names=(available json_count_objects bjq_select_add bawk_tsv_sum_cents bgrep_count float_parse_xor blake3_hash64 dma_load_file_bytes promote_pcore_qos soa_filter_count)
rename=(); for n in $names; do rename+=(-Dblood_gpu_$n=cpu_gpu_$n); done
# strtod takes a global locale lock on macOS, which makes threads slower than one: use
# the variant with an explicit C locale, otherwise the CPU rival would be a straw man
print '#include <stdlib.h>\n#include <xlocale.h>\n#define strtod(s, e) strtod_l(s, e, NULL)' > shim.h
clang -O3 -include shim.h $rename -c $N/blood_gpu_cpu.c -o cpu.o
clang -O3 -fobjc-arc -c $N/blood_gpu_metal.m -o metal.o
clang -O2 -Wall $HERE/use-gpu-bench.c cpu.o metal.o -framework Foundation -framework Metal -o use-gpu-bench
echo "== its own benchmarks"
node node_modules/blood-use-gpu/bin/blood-use-gpu.mjs bench --scale 10
node node_modules/blood-use-gpu/bin/blood-use-gpu.mjs v2
echo "== GPU functions against its own CPU code"
for i in 1 2 3; do ./use-gpu-bench start; done
BENCH_DIR=$T ./use-gpu-bench
