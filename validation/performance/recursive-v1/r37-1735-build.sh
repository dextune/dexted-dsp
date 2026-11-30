#!/bin/bash
set -euo pipefail
old=/home/dextune/project/dexted-dsp-r34-1323/_build
"$old/qa-venv/bin/cmake" -S . -B _build/native -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$old/deps/usr/include"
"$old/qa-venv/bin/cmake" --build _build/native -j2
"$old/qa-venv/bin/ctest" --test-dir _build/native --output-on-failure
