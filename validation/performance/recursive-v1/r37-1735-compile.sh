#!/bin/bash
set -euo pipefail
g++ --version
g++ -O3 -DNDEBUG -std=c++20 -Icpp/include -I/home/dextune/project/dexted-dsp-r34-1323/_build/deps/usr/include validation/performance/recursive-v1/r37-1735-probe.cpp -o _build/r37-probe
