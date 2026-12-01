"""Primitive integer pseudo-remainder SOS comparator; fixed separate cohort."""
import math, sys
import exact_compare as base
base.DRIVER = base.ROOT / "benchmarks/competitive/runners/primitive_compare.py"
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
        p=("benchmarks/competitive/audits/" if name.startswith("audit_") else "benchmarks/competitive/runners/" if name.endswith(".py") else "benchmarks/competitive/") + name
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

