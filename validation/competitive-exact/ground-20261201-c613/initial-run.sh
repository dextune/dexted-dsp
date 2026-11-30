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
git clone --no-local https://github.com/dextune/dexted-dsp.git "$W"
cd "$W"
git checkout main
test "$(git rev-parse HEAD)" = d0bb627aa2d69ace952a486a2378c7ae4e12efdd
mkdir -p "$D"
cat > benchmarks/competitive/ground-protocol-v1.md <<'EOF'
# Separate exact SOS stronger ground backend comparison

Predeclared at main d0bb627aa2d69ace952a486a2378c7ae4e12efdd; no production changes. Original exact SOS protocol, raw records and decisions remain unchanged. This is a new scope with the same 33 fixtures, CPU0, 1 GiB address space, 20 CPU seconds and 25 wall seconds per child, two rotated/reversed blocks of 15 measured calls and one warmup. Replace the checked decision lane with SymPy 1.14.0 explicitly using python-flint 0.9.0 ground types, compare against fresh Dexted portable proof, SymPy Python ground and FLINT rational Sturm decisions. Same oracle algorithm and input bytes; assert active backend in each SymPy child before timing. SymPy FLINT ground is a stronger comparator, not an independent arithmetic implementation from FLINT; Python-ground oracle remains separate. Backend imports excluded from warm timings, cold process wall and RSS recorded. Same pinned versions/revisions and license as exact-protocol-v1.md; https://github.com/sympy/sympy/blob/sympy-1.14.0/sympy/external/gmpy.py and https://docs.sympy.org/latest/modules/polys/reference.html describe backend selection and exact root counting. Record actual backend and representation in worker receipts, all raw child streams, errors and exits. Use existing lossless archive and audit adapted only to new schema/lane. Gate identical to original: exact agreement and valid independent Dexted verification; both block medians >=5% faster, aggregate sampled p95 no >5% worse; no speed claim on invalid/incomplete. No inference of equivalent portable witness, Crouzeix matrix bounds, or audio speed. No favorable reruns. Regression after timing; new CI separately checked. Next: fraction-free FLINT and strict matrix targets.
EOF
cat > benchmarks/competitive/ground_compare.py <<'PY'
"""Separate, stronger SymPy FLINT ground baseline; see ground-protocol-v1.md."""
import os
import sys
import exact_compare as base

base.DRIVER = base.ROOT / "benchmarks/competitive/ground_compare.py"
base.SCHEMA = "dexted-dsp/exact-ground-competitive/v1"
base.METHODS = ("dexted_proof", "sympy_decision", "flint_decision", "sympy_flint_ground")
original_preload = base.preload
original_run = base.run_call
original_identity = base.source_identity
original_emit = base.emit
active_backend = None

def preload(method):
    global active_backend
    if method == "sympy_flint_ground":
        import sympy, flint
        from sympy.external.gmpy import GROUND_TYPES
        from sympy.polys.domains import QQ
        if (sympy.__version__ != base.PINS["sympy"] or flint.__version__ != base.PINS["python-flint"]
                or GROUND_TYPES != "flint" or not isinstance(QQ(1), flint.fmpq)):
            raise RuntimeError("FLINT ground backend not active")
        flint.ctx.threads = 1
        active_backend = {"ground": GROUND_TYPES, "qq": str(type(QQ(1))), "flint": flint.__FLINT_VERSION__}
    else:
        original_preload(method)
        if method == "sympy_decision":
            from sympy.external.gmpy import GROUND_TYPES
            from sympy.polys.domains import QQ
            active_backend = {"ground": GROUND_TYPES, "qq": str(type(QQ(1)))}

def run_call(method, raw):
    if method == "sympy_flint_ground":
        return dict(status=base.sympy_decision(raw))
    return original_run(method, raw)

def identity():
    result = original_identity()
    for name in ("ground_compare.py", "ground-protocol-v1.md", "audit_ground.py"):
        path = "benchmarks/competitive/" + name
        result[path] = base.file_sha(base.ROOT / path)
    return result

def emit(obj):
    if obj["event"] == "begin":
        obj["backend"] = active_backend
    original_emit(obj)

base.preload, base.run_call, base.source_identity, base.emit = preload, run_call, identity, emit
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--worker" and sys.argv[2] == "sympy_flint_ground":
        os.environ["SYMPY_GROUND_TYPES"] = "flint"
    sys.exit(base.main() or 0)
PY
python3 - <<'PY'
from pathlib import Path
p=Path('benchmarks/competitive')
s=(p/'audit_exact_sos.py').read_text().replace('dexted-dsp/exact-competitive/v1','dexted-dsp/exact-ground-competitive/v1').replace('dexted-dsp/exact-sos-summary/v1','dexted-dsp/exact-ground-summary/v1').replace('benchmarks/competitive/exact_compare.py','benchmarks/competitive/ground_compare.py').replace('("dexted_proof","sympy_flint_checked")','("dexted_proof",)').replace('("sympy_decision","flint_decision","sympy_flint_checked")','("sympy_decision","flint_decision","sympy_flint_ground")')
s=s.replace('            assert events[-1]["event"]=="end"','            if m in ("sympy_decision", "sympy_flint_ground"):\n                assert events[0]["backend"]["ground"] == ("flint" if m == "sympy_flint_ground" else "python")\n            assert events[-1]["event"]=="end"')
(p/'audit_ground.py').write_text(s)
PY
git add benchmarks/competitive/{ground-protocol-v1.md,ground_compare.py,audit_ground.py}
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
echo RESULTS_READY

