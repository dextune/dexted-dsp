#!/bin/bash
set -euo pipefail
B=/home/dextune/project/dexted-dsp-r34-1323
C=/home/dextune/project/dexted-dsp-r34-1323-candidate
cd "$C"
"$B/_build/qa-venv/bin/cmake" -S . -B _build/native -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$B/_build/deps/usr/include"
"$B/_build/qa-venv/bin/cmake" --build _build/native -j2
"$B/_build/qa-venv/bin/ctest" --test-dir _build/native --output-on-failure
sha256sum _build/native/libdexted_dsp.so
