#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-r39-1919-6f2a
D=validation/performance/recursive-v1
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for tag in pair-a pair-b; do
  python3 tools/launch_recursive_benchmark.py --receipt "$D/r39-1919-$tag.launcher.json" --log "$D/r39-1919-$tag.log" -- taskset -c 0 python3 "$D/r39-1919-paired.py" "$tag" || exit $?
done
