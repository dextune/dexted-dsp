#!/bin/bash
set -eu
cd "$(git rev-parse --show-toplevel)"
D=validation/competitive-exact/external-20261130-7fa2
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
exec 9>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9
CM=/home/dextune/project/dexted-dsp-r34-1323/_build/qa-venv/lib/python3.12/site-packages/cmake/data/bin
python3 tools/launch_recursive_benchmark.py --receipt "$D/native-build-fixed.launcher.json" --log "$D/native-build-fixed.log" -- bash -c 'set -e; "$1/cmake" --version; c++ --version; "$1/cmake" -S . -B _build/external-native -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DBoost_INCLUDE_DIR=/home/dextune/project/dexted-dsp-r34-1323/_build/deps/usr/include; "$1/cmake" --build _build/external-native --parallel 2; "$1/ctest" --test-dir _build/external-native --output-on-failure' _ "$CM"
export DEXTED_DSP_NATIVE_LIBRARY="$PWD/_build/external-native/libdexted_dsp.so"
python3 tools/launch_recursive_benchmark.py --receipt "$D/regression.launcher.json" --log "$D/regression.log" -- _build/external-venv/bin/python -m unittest discover -s tests -v
