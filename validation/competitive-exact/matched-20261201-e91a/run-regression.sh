#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-target-0123-e91a
D=validation/competitive-exact/matched-20261201-e91a
OLD=/home/dextune/project/dexted-dsp-competitive-2224-7fa2
exec 9>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
git diff --exit-code 8d4a1ac21f60cd369cdc48fea050fa2743d059b9 HEAD -- src cpp CMakeLists.txt tests
export DEXTED_DSP_NATIVE_LIBRARY="$OLD/_build/external-native/libdexted_dsp.so"
sha256sum "$DEXTED_DSP_NATIVE_LIBRARY" > "$D/native-reused.sha256"
python3 tools/launch_recursive_benchmark.py --receipt "$D/regression.launcher.json" --log "$D/regression.log" -- "$OLD/_build/external-venv/bin/python" -m unittest discover -s tests -v
