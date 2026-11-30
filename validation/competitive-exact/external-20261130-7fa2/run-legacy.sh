#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-competitive-2224-7fa2
D=validation/competitive-exact/external-20261130-7fa2
exec 9>/home/dextune/tmp/papercraft-redesign/run.lock
if ! flock -n 9; then echo "Host exclusion busy; no experiments"; exit 3; fi
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
date -Is > "$D/legacy.host-before.log"
ps -eo pid,ppid,etime,comm,args | awk '$4 ~ /^(python3|python|node|npm|cmake|ctest|pytest|g\+\+|c\+\+|cc1plus|MainThread)$/ && $0 ~ /papercraft-redesign-r6\.|pytest|ctest|cmake --build|npm run (test|build)|benchmark_recursive|browser-render-perf.py/ && $0 !~ /launch_recursive_benchmark.py/ {print substr($0,1,400)}' >> "$D/legacy.host-before.log"
if [ "$(wc -l < "$D/legacy.host-before.log")" -gt 1 ]; then echo "Competing workload; not launched"; exit 3; fi
python3 tools/launch_recursive_benchmark.py --receipt "$D/setup.launcher.json" --log "$D/setup.log" -- bash -c 'set -eu; /home/dextune/.local/bin/uv venv --python /usr/bin/python3 --seed _build/external-venv; mkdir _build/external-wheels; _build/external-venv/bin/python -m pip download --only-binary=:all: --dest _build/external-wheels python-flint==0.9.0 sympy==1.14.0 mpmath==1.3.0; sha256sum _build/external-wheels/*; _build/external-venv/bin/python -m pip install --no-index --find-links _build/external-wheels python-flint==0.9.0 sympy==1.14.0 mpmath==1.3.0; _build/external-venv/bin/python -c "import flint,sympy; print(flint.__version__,flint.__FLINT_VERSION__,sympy.__version__)"; _build/external-venv/bin/python -m pip freeze'
sha256sum _build/external-wheels/* > "$D/wheel-sha256.txt"
date -Is >> "$D/legacy.host-before.log"
python3 tools/launch_recursive_benchmark.py --receipt "$D/legacy.launcher.json" --log "$D/legacy.log" -- taskset -c 0 _build/external-venv/bin/python tools/benchmark_matrix_quotient.py --output "$D/legacy.raw.json"
date -Is > "$D/legacy.host-after.log"
ps -eo pid,ppid,etime,comm,args | awk '$4 ~ /^(python3|python|node|npm|cmake|ctest|pytest|g\+\+|c\+\+|cc1plus|MainThread)$/ && $0 ~ /papercraft-redesign-r6\.|pytest|ctest|cmake --build|npm run (test|build)|benchmark_recursive|browser-render-perf.py/ && $0 !~ /launch_recursive_benchmark.py/ {print substr($0,1,400)}' >> "$D/legacy.host-after.log"
[ "$(wc -l < "$D/legacy.host-after.log")" -eq 1 ]
echo "LEGACY DONE"
