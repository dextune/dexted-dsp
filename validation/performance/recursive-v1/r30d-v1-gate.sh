#!/bin/bash
set -eu
guard=/home/dextune/project/dexted-dsp-continue-20261130
candidate=/home/dextune/project/dexted-dsp-r30d-20261130
git clone --no-hardlinks "$guard" "$candidate"
cd "$candidate"
git remote set-url origin https://github.com/dextune/dexted-dsp.git
git fetch origin main
git checkout --detach fd6c3a249a2c7892b69b2c9b91cbe67c0815960f
git apply "$guard/validation/performance/recursive-v1/r32-module-guard-20261130.patch"
python3 - <<'PY'
import hashlib,json,pathlib
guard=pathlib.Path('/home/dextune/project/dexted-dsp-continue-20261130')
data=json.loads((guard/'_build/r30d-frozen-source.json').read_text())
expected={'src/dexted_dsp/experimental/matrix_quotient.py':'11af66ce8ae56934cffb449d50b45e2d0b4e22c04661c6fdfd6fa37bbdfc335d','src/dexted_dsp/experimental/matrix_quotient_verify.py':'1ccba132ee7306afced430b591bf3e638866b40b32ce2fb2fccf1e155ec127ec','tests/test_matrix_quotient_global_dyadic.py':'234930d7e9de244c2be227aebeaa38c636f2aff485b0ef31bb3e065d98de6163'}
assert set(data['files'])==set(expected)
for name,value in data['files'].items():
 b=value.encode();assert hashlib.sha256(b).hexdigest()==expected[name]
 pathlib.Path(name).write_bytes(b)
e=pathlib.Path('validation/performance/recursive-v1')
e.joinpath('r30d-v1-before-gates.json').write_text(json.dumps({'schema':'dexted-dsp/candidate-correctness-predeclaration/v1','base_commit':'fd6c3a249a2c7892b69b2c9b91cbe67c0815960f','guard_source_sha256':'da0ed302ce6dfffe4edc5029dc2cb909f7ddaf0857c48a1068bcf98ef54a426a','source_sha256':expected,'scope':'Correctness qualification of fixed R30d; performance starts only after R32 guard acceptance and latest baseline pin. No new native implementation; shared native library is the previously CTest-qualified build.','native_library':str(guard/'_build/native/libdexted_dsp.so'),'native_sha256':hashlib.sha256((guard/'_build/native/libdexted_dsp.so').read_bytes()).hexdigest(),'timing_plan':'Exactly two original18 and two supplement36, fixed driver/cadence and existing >=5% repeat median / repeated adverse p95 gate. No timings in this gate script.'},indent=2)+'\n')
PY
e=validation/performance/recursive-v1
python3 "$guard/$e/r32-module-guard-source-map.py" "$e/r30d-v1-sources-before.json"
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-focused.launcher.json" --log "$e/r30d-v1-focused.log" -- env PYTHONPATH=src "$guard/_build/qa-venv/bin/python" -m unittest discover -s tests -p test_matrix_quotient_global_dyadic.py -v
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-native-suite.launcher.json" --log "$e/r30d-v1-native-suite.log" -- env PYTHONPATH=src DEXTED_DSP_NATIVE_LIBRARY="$guard/_build/native/libdexted_dsp.so" "$guard/_build/qa-venv/bin/python" -m unittest discover -s tests -v
python3 "$guard/$e/r32-module-guard-source-map.py" "$e/r30d-v1-sources-after.json"
