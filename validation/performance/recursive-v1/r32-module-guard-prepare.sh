#!/usr/bin/env bash
set -euo pipefail
cd '/home/dextune/project/dexted-dsp-continue-20261130'
mkdir -p _build/deps
/home/dextune/.local/bin/uv venv --system-site-packages --python /usr/bin/python3 _build/qa-venv
/home/dextune/.local/bin/uv pip install --python _build/qa-venv/bin/python 'cmake==3.31.6' 'sympy==1.13.3'
(cd _build && apt-get download libboost1.83-dev)
for package in _build/libboost1.83-dev_*.deb; do dpkg-deb -x "$package" _build/deps; done
_build/qa-venv/bin/cmake -S . -B _build/native -DCMAKE_BUILD_TYPE=Release -DBoost_NO_BOOST_CMAKE=ON -DBOOST_ROOT='/home/dextune/project/dexted-dsp-continue-20261130/_build/deps/usr'
_build/qa-venv/bin/cmake --build _build/native --parallel 2
_build/qa-venv/bin/ctest --test-dir _build/native --output-on-failure
