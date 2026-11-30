#!/bin/bash
set -euo pipefail
g++ -std=c++20 -O3 -DNDEBUG -fPIC -shared -Icpp/include -I_build/deps/usr/include validation/performance/recursive-v1/r34-1323-native-paths.cpp -o _build/r34-paths.so
sha256sum _build/r34-paths.so _build/native/libdexted_dsp.so
