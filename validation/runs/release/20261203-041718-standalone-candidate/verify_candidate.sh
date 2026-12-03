#!/usr/bin/env bash
set -euo pipefail
bundle=$1
export PYTHONNOUSERSITE=1
unset PYTHONPATH
run=$(mktemp -d /tmp/dexted-05-no-checkout.XXXXXX)
cd "$run"
set -x
python -m zipfile -e "$bundle" .
test ! -e .git
sha256sum -c SHA256SUMS
python -m venv .wheel
py="$run/.wheel/bin/python"
"$py" -m pip install --no-index --no-deps ./dexted_dsp-0.5-py3-none-any.whl
"$py" -m pip check
test "$("$py" -I -m dexted_dsp --version)" = '0.05'
"$py" -I -m dexted_dsp demo hidden-peak > demo.json
"$py" -I -c 'from pathlib import Path; import dexted_dsp, json, sys; assert Path(dexted_dsp.__file__).is_relative_to(sys.prefix); assert json.load(open("demo.json"))["contradiction"]; print(dexted_dsp.__file__); print("hidden-peak example detected a missed peak")'
"$py" -I -m dexted_dsp prepare sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output request.json
"$py" -I -m dexted_dsp check request.json --output proof.json
"$py" -I -m dexted_dsp verify request.json proof.json | tee verified.json
"$py" -I -c 'import json; assert json.load(open("verified.json")) == {"verified": True}'
"$py" -I -m dexted_dsp prepare sos.json --sample-rate 48000 --precision float32 --max-gain 0.1 --output rejected.json
code=0
"$py" -I -m dexted_dsp check rejected.json > rejection.json || code=$?
test "$code" -eq 1
cat rejection.json
code=0
"$py" -I -m dexted_dsp verify request.json proof.json --max-gain 0.9 || code=$?
test "$code" -eq 1
printf '%s\n' '[[0.5, 0, 0, 1, 0, 0]]' > readme-sos.json
"$py" -I -m dexted_dsp prepare readme-sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output readme-request.json
"$py" -I -m dexted_dsp check readme-request.json --output readme-proof.json
"$py" -I -m dexted_dsp verify readme-request.json readme-proof.json
"$py" -I -m dexted_dsp prepare readme-sos.json --sample-rate 48000 --precision float32 --max-gain 0.5 --output equality.json
code=0
"$py" -I -m dexted_dsp check equality.json > equality-rejection.json || code=$?
test "$code" -eq 1
cat equality-rejection.json
python -m venv .sdist
py="$run/.sdist/bin/python"
"$py" -m pip install --no-deps ./dexted_dsp-0.5.tar.gz
"$py" -m pip check
test "$("$py" -I -m dexted_dsp --version)" = '0.05'
"$py" -I -c 'from importlib.metadata import metadata; m = metadata("dexted-dsp"); assert m["License-Expression"] == "MIT"; assert set(m.get_all("License-File")) == {"packaging/LICENSE", "packaging/NOTICE"}; print(m["Version"], m["License-Expression"], m.get_all("License-File"))'
"$py" -I -m dexted_dsp verify request.json proof.json
