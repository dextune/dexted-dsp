#!/bin/bash
set -euo pipefail
B=/home/dextune/project/dexted-dsp-r34-1323
C=/home/dextune/project/dexted-dsp-r34-1323-candidate
cd "$C"
export PYTHONPATH="$C/src"
export DEXTED_DSP_NATIVE_LIBRARY="$C/_build/native/libdexted_dsp.so"
"$B/_build/qa-venv/bin/python" -m unittest discover -s tests -v
