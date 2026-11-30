#!/bin/bash
set -euo pipefail
old=/home/dextune/project/dexted-dsp-r34-1323/_build
base=/home/dextune/project/dexted-dsp-r37-1735-f82a
cand="${base}-candidate"
"$old/qa-venv/bin/cmake" -S "$cand" -B "$cand/_build/native" -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$old/deps/usr/include"
"$old/qa-venv/bin/cmake" --build "$cand/_build/native" -j2
"$old/qa-venv/bin/ctest" --test-dir "$cand/_build/native" --output-on-failure
g++ -O3 -DNDEBUG -std=c++20 -I"$cand/cpp/include" -I"$old/deps/usr/include" "$base/validation/performance/recursive-v1/r37-1735-exact.cpp" -o "$cand/_build/r37-exact"
