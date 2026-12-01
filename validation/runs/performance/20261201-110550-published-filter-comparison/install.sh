#!/usr/bin/env bash
set -euo pipefail
repo=$PWD; evidence=$(realpath "$1")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/dist" "$work/wheel"
(
cd src/python
PYTHONPATH=packaging python3 -c 'import sys,_dexted_build_backend as b; print(b.build_sdist(sys.argv[1]))' "$work/dist"
) >&2
python3 -m pip --disable-pip-version-check --no-cache-dir wheel --no-index --no-deps --no-build-isolation --wheel-dir "$work/wheel" "$work"/dist/*.tar.gz >&2
python3 -m venv "$work/clean"
"$work/clean/bin/python" -m pip --disable-pip-version-check --no-cache-dir install --no-index --no-deps "$work"/wheel/*.whl >&2
"$work/clean/bin/python" -m pip check >&2
(cd "$work"; sha256sum dist/*.tar.gz wheel/*.whl >&2)
(cd "$work"; env -u PYTHONPATH "$work/clean/bin/python" "$evidence/installed.txt" "$repo" "$evidence" "$work" "$work/clean/bin/dexted-dsp")
