set -euo pipefail
O=/home/dextune/tmp/dsp-opt-20261130
W=/home/dextune/project/dexted-dsp-primitive-0624-a829
S=DOTS-20261201-062400-DSP-Primitive-a829
D=validation/competitive-exact/primitive-20261201-a829
V=/home/dextune/project/dexted-dsp-competitive-2224-7fa2/_build/external-venv/bin/python
P=/home/dextune/project/dexted-dsp-ground-0422-c613
export O W S
exec 9<>/home/dextune/tmp/papercraft-redesign/run.lock
flock -n 9 || { echo HOST_BUSY; exit 73; }
exec 8<>"$O/active-owner.lock"; flock -n 8 || exit 74
python3 - <<'PY'
import os,json,datetime,pathlib
p=pathlib.Path(os.environ['O'])/'active-owner.json'
assert json.loads(p.read_text())['status']=='released'
now=datetime.datetime.now(datetime.timezone.utc)
r=dict(owner='dots-20261201-0624-a829',repository='dextune/dexted-dsp',status='active',updated_at=now.isoformat(),expires_at=(now+datetime.timedelta(minutes=12)).isoformat(),phase='primitive exact SOS comparison',worktree=os.environ['W'],tmux=os.environ['S'])
q=p.with_name('owner-a829.tmp');q.write_text(json.dumps(r,indent=2)+'\n');q.replace(p)
PY
flock -u 8
release() {
 rc=$?
 flock 8
 RC="$rc" python3 - <<'PY'
import os,json,datetime,pathlib
p=pathlib.Path(os.environ['O'])/'active-owner.json'; x=json.loads(p.read_text())
if x.get('owner')=='dots-20261201-0624-a829':
 x.update(status='released',updated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),phase='primitive comparison exit '+os.environ['RC'])
 q=p.with_name('owner-a829.tmp');q.write_text(json.dumps(x,indent=2)+'\n');q.replace(p)
PY
 echo "ROUND_EXIT=$rc"
}
trap release EXIT
git clone --no-hardlinks "$P" "$W"
cd "$W"; git remote set-url origin "$(git -C "$P" remote get-url origin)"
test "$(git rev-parse HEAD)" = f552b61b9a37ece4d6dc6edd61b146c854129761
test "$(git ls-remote origin refs/heads/main | cut -f1)" = "$(git rev-parse HEAD)"
git config --local user.name DEXTUNE; git config --local user.email dextune@users.noreply.github.com
mkdir "$D"
cat > benchmarks/competitive/primitive_compare.py <<'DRIVER'
"""Primitive integer pseudo-remainder SOS comparator; fixed separate cohort."""
import math, sys
import exact_compare as base
base.DRIVER = base.ROOT / "benchmarks/competitive/primitive_compare.py"
base.SCHEMA = "dexted-dsp/exact-primitive-competitive/v1"
base.METHODS = ("dexted_proof", "sympy_decision", "flint_decision", "flint_primitive")
old_preload, old_call, old_identity = base.preload, base.run_call, base.source_identity

def primitive(p):
    from flint import fmpz_poly
    coeff = [int(v) for v in p.coeffs()]
    g = math.gcd(*coeff)
    return fmpz_poly([v//g for v in coeff]) if g else p

def negative_remainder(a,b):
    from flint import fmpz_poly
    r=a
    lc=int(b[b.degree()])
    # Each step is a positive scaling of the rational remainder modulo b.
    # Positive content removal preserves signs, including negative lc.
    while not r.is_zero() and r.degree() >= b.degree():
        k=r.degree()-b.degree()
        leading=r[r.degree()]
        r=primitive(abs(lc)*r - (1 if lc>0 else -1)*leading*b*fmpz_poly([0]*k+[1]))
    return -r

def root_count(p):
    if p.is_zero() or p(-1)==0 or p(1)==0:
        raise ValueError("nonzero endpoints required")
    def changes(v):
        s=[(x>0)-(x<0) for x in v if x]
        return sum(a!=b for a,b in zip(s,s[1:]))
    a,b=primitive(p),primitive(p.derivative())
    left,right=[a(-1)],[a(1)]
    while not b.is_zero():
        left.append(b(-1)); right.append(b(1))
        a,b=b,negative_remainder(a,b)
    n=changes(left)-changes(right)
    if not 0<=n<=p.degree(): raise ArithmeticError("invalid root count")
    return n

def decision(raw):
    from flint import fmpq, fmpq_poly, fmpz_poly
    sos,gamma,_=base.decode(raw)
    def q(x): return fmpq(*float(x).as_integer_ratio())
    def power(r):
        u,v,w=r
        return fmpq_poly([(u-w)**2+v*v,2*v*(u+w),4*u*w])
    n,d=fmpq_poly([1]),fmpq_poly([1])
    for row in sos:
        r=[q(x) for x in row]
        if abs(r[5])>=1 or 1+r[4]+r[5]<=0 or 1-r[4]+r[5]<=0:
            return "denominator_not_schur"
        n*=power(r[:3]); d*=power(r[3:])
    p=q(gamma)**2*d-n
    if p.is_zero() or p(-1)<=0 or p(1)<=0: return "condition_failed"
    c=p.coeffs()
    den=math.lcm(*(int(v.denominator) for v in c))
    z=fmpz_poly([int(v.numerator)*(den//int(v.denominator)) for v in c])
    return "certified" if root_count(z)==0 else "condition_failed"

def preload(m):
    if m=="flint_primitive": old_preload("flint_decision")
    else: old_preload(m)

def call(m,raw):
    return dict(status=decision(raw)) if m=="flint_primitive" else old_call(m,raw)

def identity():
    r=old_identity()
    for name in ("primitive_compare.py","primitive-protocol-v1.md","audit_primitive.py"):
        p="benchmarks/competitive/"+name
        r[p]=base.file_sha(base.ROOT/p)
    return r

def screen():
    import random,json
    from flint import fmpz_poly
    from sympy import Poly,Symbol
    x=Symbol("x"); rng=random.Random(20261201)
    coeffs=[[1], [0,0,1], [1,0,4], [-1,0,4], [0,0,-1], [1,-4,4], [-1,4,-4]]
    coeffs += [[rng.randint(-8,8) for _ in range(n+1)] for n in range(1,13) for _ in range(12)]
    count=0; errors=[]
    for c in coeffs:
        p=fmpz_poly(c)
        if p.is_zero() or p(-1)==0 or p(1)==0: continue
        expected=int(Poly(sum(v*x**i for i,v in enumerate(c)),x).count_roots(-1,1))
        actual=root_count(p)
        print(json.dumps(dict(coefficients=c,expected=expected,actual=actual)),flush=True)
        count+=1
        if expected!=actual: errors.append(c)
    print(json.dumps(dict(count=count,errors=errors)),flush=True)
    return int(bool(errors))

base.preload,base.run_call,base.source_identity=preload,call,identity
if __name__=="__main__":
    sys.exit(screen() if sys.argv[1:]==["--screen"] else base.main() or 0)

DRIVER
cat > benchmarks/competitive/primitive-protocol-v1.md <<'PROTOCOL'
# Separate primitive integer Sturm SOS comparison

Starting main f552b61b9a37ece4d6dc6edd61b146c854129761; production unchanged. Fixed original 33 SOS cases, 4 lanes, 2 rotated/reversed blocks of 15 calls, CPU0, same external limits and dependency pins as exact-protocol-v1.md. Compare Dexted proof, SymPy Python-ground decision, FLINT rational Sturm decision, FLINT integer primitive pseudo-remainder decision. Each step uses positive abs(lc) scaling and removes only positive content; the final negative pseudo-remainder preserves the signs of the rational Sturm sequence. Positive common denominator clearing preserves signs. This is our adapter, not an upstream SOS API or equivalent portable witness. FLINT integer polynomial documentation: https://flintlib.org/doc/fmpz_poly.html ; python-flint https://python-flint.readthedocs.io/en/latest/fmpz_poly.html ; primitive sequence documentation https://flintlib.org/doc/fmpz_poly/_fmpz_poly_num_real_roots_sturm_bounded.html (algorithm reference only, not invoked). Versions/commits/licenses and wheel records as exact-protocol-v1.md. Fixed analytic and seeded integer-polynomial screen versus SymPy exact distinct roots on [-1,1], nonzero endpoints only; retain every screen observation. Screen must pass before timing. Same original eligibility gate, independent exact agreement and verified Dexted proof, >=5% faster both block medians and no >5% worse aggregate p95. Archive all results including failures, no favorable reruns. No equivalent external portable proof, Crouzeix or audio performance claim. Regression after timing, CI separate. Next strict matrix targets.
PROTOCOL
sed -e 's/exact-ground-competitive/exact-primitive-competitive/g' -e 's/exact-ground-summary/exact-primitive-summary/g' -e 's/ground_compare.py/primitive_compare.py/g' -e 's/sympy_flint_ground/flint_primitive/g' -e '/if m in ("sympy_decision", "flint_primitive"):/,+1d' benchmarks/competitive/audit_ground.py > benchmarks/competitive/audit_primitive.py
git add benchmarks/competitive/{primitive_compare.py,primitive-protocol-v1.md,audit_primitive.py}
git commit -m 'Preregister primitive integer Sturm exact SOS comparator'
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
cp "$O/primitive-0624.sh" "$D/run.sh"
ps -eo pid,ppid,etime,comm > "$D/host-before.log"
python3 tools/launch_recursive_benchmark.py --receipt "$D/screen.launcher.json" --log "$D/screen.log" -- taskset -c 0 "$V" benchmarks/competitive/primitive_compare.py --screen
python3 tools/launch_recursive_benchmark.py --receipt "$D/timing.launcher.json" --log "$D/timing.log" -- taskset -c 0 "$V" benchmarks/competitive/primitive_compare.py --out "$D/timing.raw.jsonl" || echo "$?" > "$D/timing-failure.exit"
ps -eo pid,ppid,etime,comm > "$D/host-after.log"
export DEXTED_DSP_NATIVE_LIBRARY=/home/dextune/project/dexted-dsp-competitive-2224-7fa2/_build/external-native/libdexted_dsp.so
git diff --exit-code f552b61 HEAD -- src cpp CMakeLists.txt tests
sha256sum "$DEXTED_DSP_NATIVE_LIBRARY" > "$D/native-reused.sha256"
python3 tools/launch_recursive_benchmark.py --receipt "$D/regression.launcher.json" --log "$D/regression.log" -- "$V" -m unittest discover -s tests -v || echo "$?" > "$D/regression-failure.exit"
python3 tools/launch_recursive_benchmark.py --receipt "$D/audit.launcher.json" --log "$D/audit.log" -- "$V" benchmarks/competitive/audit_primitive.py "$D" || echo "$?" > "$D/audit-failure.exit"
test -f "$D/summary.json"
"$V" - "$D" <<'PY'
import json,sys,statistics
from pathlib import Path
d=Path(sys.argv[1]);s=json.loads((d/'summary.json').read_text()); rows=s['rows']
lines=['# Primitive integer Sturm SOS comparison','','Separate exact decision cohort; production unchanged. See [protocol](../../../benchmarks/competitive/primitive-protocol-v1.md).',f"Measured {s['measured']} calls; {s['observed_children']}/{s['expected_children']} children; exits {s['actual_exits']}; source integrity {s['source_ok']}; {len(s['failures'])} evidence/lane failures, {len(s['disagreements'])} disagreements.",'','| Comparator | Eligible | Gate wins | Median comparator/Dexted speed |','|---|---:|---:|---:|']
for m in ('sympy_decision','flint_decision','flint_primitive'):
 c=[r['comparisons'][m] for r in rows if m in r['comparisons']]
 lines.append(f"| {m} | {len(c)} | {sum(x['win'] for x in c)} | {statistics.median(x['speed'] for x in c):.3f}x |" if c else f'| {m} | 0 | 0 | N/A |')
lines+=['','| Case | Dexted p50 ms | SymPy Python | FLINT rational | FLINT primitive |','|---|---:|---:|---:|---:|']
for r in rows:
 vals=[r['lanes'][m].get('wall_ns',{}).get('p50') for m in ('dexted_proof','sympy_decision','flint_decision','flint_primitive')]
 lines.append('| '+r['id']+' | '+' | '.join('N/A' if v is None else f'{v/1e6:.3f}' for v in vals)+' |')
lines+=['','See [screen](screen.log), [regression](regression.log), [summary](summary.json), [raw archive](timing.raw.jsonl.gz). External decisions are not portable proof equivalents. Two sampled blocks, no population tail inference. No audio or matrix performance claim. Next strict Crouzeix targets. New CI not yet qualified.']
(d/'decision.md').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines[:12]))
PY
printf '\n### Primitive integer Sturm comparator\n\n[Separate exact SOS evidence](../../%s/decision.md) compares a locally composed FLINT primitive pseudo-remainder decision, rational FLINT, SymPy, and Dexted portable proof. All outcomes retained; not a portable witness equivalence claim.\n' "$D" >> benchmarks/competitive/README.md
printf '\n### 2026-12-01 primitive comparator checkpoint\n\n[Decision and evidence](../../%s/decision.md). Production unchanged; next strict Crouzeix targets. No favorable reruns.\n' "$D" >> docs/plan/RECURSIVE_OPTIMIZATION_NEXT.md
git add "$D" benchmarks/competitive/README.md docs/plan/RECURSIVE_OPTIMIZATION_NEXT.md
git reset -- "$D/timing.raw.jsonl" >/dev/null
git commit -m 'Record primitive integer Sturm comparison with raw evidence'
test "$(git ls-remote origin refs/heads/main | cut -f1)" = f552b61b9a37ece4d6dc6edd61b146c854129761
git push origin HEAD:main
git rev-parse HEAD
