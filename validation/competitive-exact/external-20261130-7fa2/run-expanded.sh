#!/bin/bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
D=validation/competitive-exact/external-20261130-7fa2
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
flock -n /home/dextune/tmp/papercraft-redesign/run.lock python3 tools/launch_recursive_benchmark.py --receipt "$D/expanded.launcher.json" --log "$D/expanded.log" -- taskset -c 0 _build/external-venv/bin/python benchmarks/competitive/matrix_external_compare.py --out "$D/expanded.raw.jsonl"
