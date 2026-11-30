#!/bin/bash
set -euo pipefail
B=/home/dextune/project/dexted-dsp-r34-1323
C=/home/dextune/project/dexted-dsp-r34-1323-candidate
g++ -std=c++20 -O3 -DNDEBUG -I"$C/cpp/include" -I"$B/_build/deps/usr/include" "$B/validation/performance/recursive-v1/r34-1323-fault.cpp" -L"$C/_build/native" -Wl,-rpath,"$C/_build/native" -ldexted_dsp -o "$B/_build/r34-fault"
"$B/_build/r34-fault"
