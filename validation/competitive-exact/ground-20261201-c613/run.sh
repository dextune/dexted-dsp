set -euo pipefail
O=/home/dextune/tmp/dsp-opt-20261130
W=/home/dextune/project/dexted-dsp-ground-0422-c613
S=DOTS-20261201-042200-DSP-Ground-c613
D=validation/competitive-exact/ground-20261201-c613
V=/home/dextune/project/dexted-dsp-competitive-2224-7fa2/_build/external-venv/bin/python
export W S O
exec 9<>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9 || { echo HOST_BUSY; exit 73; }
exec 8<>"$O/active-owner.lock"
flock -n 8 || exit 74
python3 - <<'PY'
import os,json,datetime,pathlib
p=pathlib.Path(os.environ['O'])/'active-owner.json'
x=json.loads(p.read_text())
assert x['status']=='released',x
now=datetime.datetime.now(datetime.timezone.utc)
r=dict(owner='dots-20261201-0422-ground-c613',repository='dextune/dexted-dsp',status='active',updated_at=now.isoformat(),expires_at=(now+datetime.timedelta(minutes=12)).isoformat(),phase='exact SOS stronger SymPy FLINT ground benchmark',worktree=os.environ['W'],tmux=os.environ['S'])
q=p.with_name('owner-c613.tmp');q.write_text(json.dumps(r,indent=2)+'\n');q.replace(p)
PY
flock -u 8
release() {
 rc=$?
 flock 8
 RC="$rc" python3 - <<'PY'
import os,json,datetime,pathlib
p=pathlib.Path(os.environ['O'])/'active-owner.json'; x=json.loads(p.read_text())
if x.get('owner')=='dots-20261201-0422-ground-c613':
 x.update(status='released',updated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),phase='ground comparison exit '+os.environ['RC'])
 q=p.with_name('owner-c613.tmp');q.write_text(json.dumps(x,indent=2)+'\n');q.replace(p)
PY
 echo "ROUND_EXIT=$rc"
}
trap release EXIT
cd "$W"
test "$(git rev-parse HEAD)" = d0bb627aa2d69ace952a486a2378c7ae4e12efdd
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$(git rev-parse HEAD)"
git config --local user.name DEXTUNE
git config --local user.email dextune@users.noreply.github.com
cp "$O/ground-c613.log" "$D/preparation-failure.log"
cp "$O/ground-c613.sh" "$D/initial-run.sh"
git commit -m 'Preregister separate stronger SymPy FLINT ground comparison'
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
ps -eo pid,ppid,etime,comm > "$D/host-before.log"
python3 tools/launch_recursive_benchmark.py --receipt "$D/timing.launcher.json" --log "$D/timing.log" -- taskset -c 0 "$V" benchmarks/competitive/ground_compare.py --out "$D/timing.raw.jsonl" || echo "$?" > "$D/timing-failure.exit"
ps -eo pid,ppid,etime,comm > "$D/host-after.log"
export DEXTED_DSP_NATIVE_LIBRARY=/home/dextune/project/dexted-dsp-competitive-2224-7fa2/_build/external-native/libdexted_dsp.so
git diff --exit-code d0bb627 HEAD -- src cpp CMakeLists.txt tests
sha256sum "$DEXTED_DSP_NATIVE_LIBRARY" > "$D/native-reused.sha256"
python3 tools/launch_recursive_benchmark.py --receipt "$D/regression.launcher.json" --log "$D/regression.log" -- "$V" -m unittest discover -s tests -v || echo "$?" > "$D/regression-failure.exit"
python3 tools/launch_recursive_benchmark.py --receipt "$D/audit.launcher.json" --log "$D/audit.log" -- "$V" benchmarks/competitive/audit_ground.py "$D" || echo "$?" > "$D/audit-failure.exit"
test -f "$D/summary.json"
"$V" - "$D" <<'PY'
import json,sys,statistics
from pathlib import Path
d=Path(sys.argv[1]); s=json.loads((d/'summary.json').read_text())
rows=s["rows"]
lines=["# Exact SOS stronger SymPy ground comparison", "", "Separate scope, Intel N100 CPU0, Python 3.12.3, fixed 33 cases and 15 calls in each of two blocks. See [protocol](../../../benchmarks/competitive/ground-protocol-v1.md). Production unchanged. Prior preparation failed before timing because the new clone lacked a local git author; original log and script retained, local author configured from previous repository commit. No timing rerun.", "", f"Measured {s['measured']} calls; {s['observed_children']}/{s['expected_children']} children; exits {s['actual_exits']}; source integrity {s['source_ok']}; {len(s['failures'])} evidence/lane failures, {len(s['disagreements'])} disagreements.", "", "| Comparator | Eligible cases | Gate wins | Median comparator/Dexted speed ratio |", "|---|---:|---:|---:|"]
for m in ["sympy_decision","flint_decision","sympy_flint_ground"]:
 c=[r["comparisons"][m] for r in rows if m in r["comparisons"]]
 lines.append(f"| {m} | {len(c)} | {sum(x['win'] for x in c)} | {statistics.median(x['speed'] for x in c):.3f}x |" if c else f"| {m} | 0 | 0 | N/A |")
lines+=["","| Case | Dexted p50 ms | SymPy Python | FLINT rational | SymPy FLINT |","|---|---:|---:|---:|---:|"]
for r in rows:
 vals=[r["lanes"][m].get("wall_ns",{}).get("p50") for m in ["dexted_proof","sympy_decision","flint_decision","sympy_flint_ground"]]
 lines.append("| "+r["id"]+" | "+" | ".join("N/A" if v is None else f"{v/1e6:.3f}" for v in vals)+" |")
reg=json.loads((d/'regression.launcher.json').read_text())
lines+=["",f"Regression launcher receipt: {reg.get('child_exit_code',reg.get('exit_code','see receipt'))}; see [full log](regression.log). Reused prior native library with unchanged source/test/CMake; no new native build. New CI not yet qualified.","","[Summary](summary.json) and [raw archive](timing.raw.jsonl.gz) retain exact outcomes, wall/CPU/RSS p50/p95/p99, throughput, block variation, child exits, hashes, and failures. SymPy FLINT ground shares arithmetic with FLINT; external decision lanes are not portable proof equivalents. No audio acceleration or Crouzeix matrix claim. No independent hardware reproduction.","","Next: fraction-free FLINT comparator and six strict Crouzeix targets; keep original cohorts separate. No exhaustion."]
(d/'decision.md').write_text("\n".join(lines)+"\n")
print("\n".join(lines[:12]))
PY
cp "$O/ground-c613-resume.sh" "$D/run.sh"
cat >> benchmarks/competitive/README.md <<'EOF2'

### Stronger SymPy FLINT-ground comparator

[Separate exact SOS results](../../validation/competitive-exact/ground-20261201-c613/decision.md) compare Dexted's verified portable proof against both SymPy ground backends and a FLINT rational decision adapter. See complete outcome and latency distributions, including losses; no equivalent portable external witness or audio throughput claim.
EOF2
cat >> docs/plan/RECURSIVE_OPTIMIZATION_NEXT.md <<'EOF2'

### 2026-12-01 04:23 KST checkpoint: stronger SymPy FLINT ground

[Decision and evidence](../../validation/competitive-exact/ground-20261201-c613/decision.md) preserve a separate exact SOS comparator cohort and all adverse outcomes. Production unchanged. Previous documentation-fix CI 11/11 passed. Next: six strict Crouzeix matched targets and fraction-free FLINT SOS comparator. No exhaustion or favorable reruns.
EOF2
git add "$D" benchmarks/competitive/README.md docs/plan/RECURSIVE_OPTIMIZATION_NEXT.md
git reset -- "$D/timing.raw.jsonl" >/dev/null
git diff --cached --stat
git commit -m 'Record stronger SymPy ground comparison with raw evidence'
git fetch origin main
test "$(git rev-parse origin/main)" = d0bb627aa2d69ace952a486a2378c7ae4e12efdd
git push origin HEAD:main
git rev-parse HEAD
