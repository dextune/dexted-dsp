#!/bin/bash
set -euo pipefail
cd /home/dextune/project/dexted-dsp-r39-1919-6f2a
old=/home/dextune/project/dexted-dsp-r34-1323/_build
C="$PWD-candidate"
D=validation/performance/recursive-v1
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
run() { local n="$1"; shift; python3 tools/launch_recursive_benchmark.py --receipt "$D/r39-1919-$n.launcher.json" --log "$D/r39-1919-$n.log" -- "$@"; }
run configure "$old/qa-venv/bin/cmake" -S "$C" -B "$C/_build/native" -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$old/deps/usr/include"
run build "$old/qa-venv/bin/cmake" --build "$C/_build/native" -j2
run ctest "$old/qa-venv/bin/ctest" --test-dir "$C/_build/native" --output-on-failure
run screen taskset -c 0 python3 "$D/r39-1919-screen.py" /home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so "$C/_build/native/libdexted_dsp.so" "$D/r39-1919-screen.json"
