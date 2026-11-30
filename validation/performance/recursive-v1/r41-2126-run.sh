#!/bin/bash
set -eu
cd /home/dextune/project/dexted-dsp-r41-2126-53bd
D=validation/performance/recursive-v1
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for tag in screen pair-a pair-b; do
    date -Is > "$D/r41-2126-$tag.host-before.log"
    ps -eo pid,ppid,etime,comm,args | awk '$4 ~ /^(python3|python|node|npm|cmake|ctest|pytest|g\+\+|c\+\+|cc1plus|flock|MainThread)$/ && $0 ~ /papercraft-redesign\/run.lock|papercraft-redesign-r5\.|pytest|ctest|cmake --build|npm run (test|build)|benchmark_recursive|browser-render-perf.py/ && $0 !~ /r41-2126|launch_recursive_benchmark.py/ {print substr($0,1,400)}' >> "$D/r41-2126-$tag.host-before.log"
    if [ "$(wc -l < "$D/r41-2126-$tag.host-before.log")" -gt 1 ]; then echo "Competing work before $tag; not started"; exit 3; fi
    status=0
    python3 tools/launch_recursive_benchmark.py --receipt "$D/r41-2126-$tag.launcher.json" --log "$D/r41-2126-$tag.log" -- taskset -c 0,1 python3 "$D/r41-2126-batch.py" "$tag" || status=$?
    date -Is > "$D/r41-2126-$tag.host-after.log"
    ps -eo pid,ppid,etime,comm,args | awk '$4 ~ /^(python3|python|node|npm|cmake|ctest|pytest|g\+\+|c\+\+|cc1plus|flock|MainThread)$/ && $0 ~ /papercraft-redesign\/run.lock|papercraft-redesign-r5\.|pytest|ctest|cmake --build|npm run (test|build)|benchmark_recursive|browser-render-perf.py/ && $0 !~ /r41-2126|launch_recursive_benchmark.py/ {print substr($0,1,400)}' >> "$D/r41-2126-$tag.host-after.log"
    if [ "$status" != 0 ] || [ "$(wc -l < "$D/r41-2126-$tag.host-after.log")" -gt 1 ]; then exit 1; fi
done
