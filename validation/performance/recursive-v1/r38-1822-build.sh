#!/bin/bash
set -euo pipefail
old=/home/dextune/project/dexted-dsp-r34-1323/_build
C=/home/dextune/project/dexted-dsp-r38-1822-c91e-candidate
"$old/qa-venv/bin/cmake" -S "$C" -B "$C/_build/native" -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$old/deps/usr/include"
"$old/qa-venv/bin/cmake" --build "$C/_build/native" -j2
"$old/qa-venv/bin/ctest" --test-dir "$C/_build/native" --output-on-failure
g++ -std=c++20 -O3 -DNDEBUG -I"$C/cpp/include" -I"$old/deps/usr/include" validation/performance/recursive-v1/r38-1822-exact.cpp -o _build/r38-exact
