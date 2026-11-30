#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-sos-0224-b73c
D=validation/competitive-exact/sos-20261201-b73c
OLD=/home/dextune/project/dexted-dsp-competitive-2224-7fa2
V="$OLD/_build/external-venv/bin/python"
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
exec 9>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9
ps -eo pid,ppid,etime,comm > "$D/host-before.log"
python3 tools/launch_recursive_benchmark.py --receipt "$D/timing.launcher.json" --log "$D/timing.log" -- taskset -c 0 "$V" benchmarks/competitive/exact_compare.py --out "$D/timing.raw.jsonl" || echo "$?" > "$D/timing-failure.exit"
ps -eo pid,ppid,etime,comm > "$D/host-after.log"
export DEXTED_DSP_NATIVE_LIBRARY="$OLD/_build/external-native/libdexted_dsp.so"
git diff --exit-code 8d4a1ac HEAD -- src cpp CMakeLists.txt tests
sha256sum "$DEXTED_DSP_NATIVE_LIBRARY" > "$D/native-reused.sha256"
python3 tools/launch_recursive_benchmark.py --receipt "$D/regression.launcher.json" --log "$D/regression.log" -- "$V" -m unittest discover -s tests -v || echo "$?" > "$D/regression-failure.exit"
