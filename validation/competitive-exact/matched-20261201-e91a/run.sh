#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-target-0123-e91a
D=validation/competitive-exact/matched-20261201-e91a
V=/home/dextune/project/dexted-dsp-competitive-2224-7fa2/_build/external-venv/bin/python
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
exec 9>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9
python3 tools/launch_recursive_benchmark.py --receipt "$D/screen.launcher.json" --log "$D/screen.log" -- taskset -c 0 "$V" benchmarks/competitive/matched_target.py --screen
python3 tools/launch_recursive_benchmark.py --receipt "$D/timing.launcher.json" --log "$D/timing.log" -- taskset -c 0 "$V" benchmarks/competitive/matched_target.py --out "$D/timing.raw.jsonl"
