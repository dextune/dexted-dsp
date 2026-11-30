#!/bin/bash
set -eu
guard=/home/dextune/project/dexted-dsp-continue-20261130
gate=/home/dextune/project/dexted-dsp-r30d-20261130
candidate=/home/dextune/project/dexted-dsp-r30d-measure-20261130
git clone --no-hardlinks "$guard" "$candidate"
cd "$candidate"
git remote set-url origin https://github.com/dextune/dexted-dsp.git
git fetch origin main
git checkout --detach 25c759214edc89628bb991cc476f4d470d26f53d
mkdir -p _build
git worktree add --detach _build/r30d-baseline 25c759214edc89628bb991cc476f4d470d26f53d
python3 - <<'PY'
import pathlib,json,hashlib,shutil,datetime,subprocess
root=pathlib.Path.cwd();guard=pathlib.Path('/home/dextune/project/dexted-dsp-continue-20261130');gate=pathlib.Path('/home/dextune/project/dexted-dsp-r30d-20261130');e=pathlib.Path('validation/performance/recursive-v1')
data=json.loads((guard/'_build/r30d-frozen-source.json').read_text())
for name,value in data['files'].items():(root/name).write_text(value)
before=json.loads((gate/e/'r30d-v1-sources-before.json').read_text());after=json.loads((gate/e/'r30d-v1-sources-after.json').read_text())
assert before==after
for name,value in before['sha256'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==value,name
for stem in ('r30d-v1-focused','r30d-v1-native-suite'):
 r=json.loads((gate/e/(stem+'.launcher.json')).read_text());assert r['status']=='finished' and r['exit_status']==0
 assert hashlib.sha256((gate/e/(stem+'.log')).read_bytes()).hexdigest()==r['log_sha256']
for p in (gate/e).glob('r30d-v1-*'):shutil.copyfile(p,root/e/p.name)
runs=[('r30d-v1-matrix','tools/benchmark_recursive_optimization.py'),('r30d-v1-matrix-confirm','tools/benchmark_recursive_optimization.py'),('r30d-v1-supplement','tools/benchmark_recursive_supplement.py'),('r30d-v1-supplement-confirm','tools/benchmark_recursive_supplement.py')]
commands=[['python3',driver,'--baseline',str(root/'_build/r30d-baseline'),'--candidate',str(root),'--family','matrix','--output',str(e/(stem+'.json'))] for stem,driver in runs]
decl={'schema':'dexted-dsp/r30d-v1-fixed-comparison-plan/v1','declared_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'accepted_baseline':'25c759214edc89628bb991cc476f4d470d26f53d','baseline_source':str(root/'_build/r30d-baseline'),'candidate_source':str(root),'cwd':str(root),'same_139_gate_input_hashes':True,'gate_execution_cwd':str(gate),'gate_start_commit':before['revision'],'source_sha256':before['sha256'],'commands':commands,'fixed_protocol':'first1, warmup3, measured30 alternating AB/BA pairs, CPU0 same for both lanes, 2GiB worker address space, canonical proof bytes and independent consumer, unchanged timing drivers','adoption_gate':'At least5percent repeat paired-median reduction on a target; no unresolved repeated protected p95 increase above5percent. Preserve every adverse result. Exactlyfour comparisons, no extra identical trials or favorable stopping. No null/reversal predeclared.','source_scope':'Only R30d producer and consumer differ from accepted baseline; new test file outside runtime. R32 guard is identical in both lanes. R31 remains rejected.','interpretation':'Separate IntelN100/Python3.12.3 campaign; do not pool previousEPYC observations.'}
(root/e/'r30d-v1-measurement-predeclared.json').write_text(json.dumps(decl,indent=2,sort_keys=True)+'\n')
print('Pinned accepted baseline and matched139 correctness input hashes before timing',flush=True)
PY
e=validation/performance/recursive-v1
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-matrix.launcher.json" --log "$e/r30d-v1-matrix.log" -- python3 tools/benchmark_recursive_optimization.py --baseline "$candidate/_build/r30d-baseline" --candidate "$candidate" --family matrix --output "$e/r30d-v1-matrix.json"
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-matrix-confirm.launcher.json" --log "$e/r30d-v1-matrix-confirm.log" -- python3 tools/benchmark_recursive_optimization.py --baseline "$candidate/_build/r30d-baseline" --candidate "$candidate" --family matrix --output "$e/r30d-v1-matrix-confirm.json"
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-supplement.launcher.json" --log "$e/r30d-v1-supplement.log" -- python3 tools/benchmark_recursive_supplement.py --baseline "$candidate/_build/r30d-baseline" --candidate "$candidate" --family matrix --output "$e/r30d-v1-supplement.json"
python3 tools/launch_recursive_benchmark.py --receipt "$e/r30d-v1-supplement-confirm.launcher.json" --log "$e/r30d-v1-supplement-confirm.log" -- python3 tools/benchmark_recursive_supplement.py --baseline "$candidate/_build/r30d-baseline" --candidate "$candidate" --family matrix --output "$e/r30d-v1-supplement-confirm.json"
