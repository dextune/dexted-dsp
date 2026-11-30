#!/bin/bash
set -euo pipefail
cd /home/dextune/project/dexted-dsp-r34-1323
mkdir -p _build/deps
cd _build/deps
apt-get download libboost1.83-dev=1.83.0-2.1ubuntu3.2
sha256sum libboost*.deb
dpkg-deb -x libboost*.deb .
cd ../..
/home/dextune/.local/bin/uv venv --python /usr/bin/python3 _build/qa-venv
/home/dextune/.local/bin/uv pip install --python _build/qa-venv/bin/python cmake==3.31.6 sympy==1.13.3
_build/qa-venv/bin/cmake -S . -B _build/native -DCMAKE_BUILD_TYPE=Release -DBoost_INCLUDE_DIR="$PWD/_build/deps/usr/include"
_build/qa-venv/bin/cmake --build _build/native -j2
_build/qa-venv/bin/ctest --test-dir _build/native --output-on-failure
