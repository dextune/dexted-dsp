#!/bin/bash
set -euo pipefail
cd /home/dextune/project/dexted-dsp-r40-2025-6f2a
old=/home/dextune/project/dexted-dsp-r34-1323/_build
C="$PWD-candidate"
D=validation/performance/recursive-v1
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
run() { local n="$1"; shift; python3 tools/launch_recursive_benchmark.py --receipt "$D/r40-2025-$n.launcher.json" --log "$D/r40-2025-$n.log" -- "$@"; }
run configure "$old/qa-venv/bin/cmake" -S "$C" -B "$C/_build/native" -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$old/deps/usr/include"
run build "$old/qa-venv/bin/cmake" --build "$C/_build/native" -j2
run ctest "$old/qa-venv/bin/ctest" --test-dir "$C/_build/native" --output-on-failure
run exact-build g++ -std=c++20 -O2 -I"$C/cpp/include" -I"$old/deps/usr/include" "$D/r40-2025-exact.cpp" -o "$C/_build/r40-exact"
run exact taskset -c 0 "$C/_build/r40-exact"
run screen taskset -c 0 python3 "$D/r40-2025-screen.py" /home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so "$C/_build/native/libdexted_dsp.so" "$D/r40-2025-screen.json"
