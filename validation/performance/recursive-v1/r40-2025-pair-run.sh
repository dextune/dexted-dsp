#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-r40-2025-8c1e
D=validation/performance/recursive-v1
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
snapshot(){ date -Is; ps -eo pid,ppid,comm,args | awk '$3 ~ /^(node|cmake|ctest|pytest|python3|g\+\+|c\+\+|cc1plus)$/ && $0 ~ /node --test|cmake --build|pytest|ctest|npm run (test|build)|benchmark_recursive/ && $0 !~ /launch_recursive_benchmark.py|r40-2025-pair-run.sh/ {print substr($0,1,300)}'; }
for tag in pair-a pair-b; do
  snapshot > "$D/r40-2025-$tag.host-before.log"
  if [ "$(wc -l < "$D/r40-2025-$tag.host-before.log")" -gt 1 ]; then echo "Competing test/build before $tag; no timing"; exit 3; fi
  status=0
  python3 tools/launch_recursive_benchmark.py --receipt "$D/r40-2025-$tag.launcher.json" --log "$D/r40-2025-$tag.log" -- taskset -c 0 python3 "$D/r40-2025-paired.py" "$tag" || status=$?
  snapshot > "$D/r40-2025-$tag.host-after.log"
  if [ "$status" != 0 ]; then exit "$status"; fi
done
