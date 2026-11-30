"""Independent literal-source vs candidate callback review; not a timing run."""
from fractions import Fraction as F
import fractions
import json
import numbers
import sys
from unittest.mock import patch
from dexted_dsp import verify_hybrid as c

p=[F(3),F(-1,2),F(1,3),F(1,7)]
cover=[[0,2],[1,2],[1,1]]
proof={'kind':'bernstein','cover':cover}
resources={'bernstein_nodes':5,'bernstein_max_depth':2}

def observe(trace):
    budget=c._Budget(262144,1000000)
    try:
        ok=c._verify_cover(proof,p,resources,budget,100000)
        return {'value':ok,'remaining':budget.remaining,'trace':trace[:]}
    except Exception as exc:
        return {'error':type(exc).__name__,'message':str(exc),
                'remaining':budget.remaining,'trace':trace[:]}

output={}
for raises in (False,True):
    trace=[]
    # A registered descendant's hook can participate in Rational ABC cache misses.
    def integral_hook(cls, sub):
        trace.append(sub.__name__)
        if raises:raise ArithmeticError('Integral ABC hook')
        return NotImplemented
    with patch.object(numbers.Integral,'__subclasshook__',classmethod(integral_hook)):
        numbers.Rational._abc_caches_clear()
        numbers.Integral._abc_caches_clear()
        output['integral-'+str(raises)]=observe(trace)
    numbers.Rational._abc_caches_clear()
    numbers.Integral._abc_caches_clear()

for raises in (False,True):
    trace=[]
    # Preserve the Fraction function identity but instrument its executable code.
    # Ordinary class attribute replacement is already covered by focused tests.
    original=F.__lt__
    code=original.__code__
    saved={k:fractions.__dict__.get(k) for k in ('_r33_trace','_r33_raises')}
    missing={k for k in saved if k not in fractions.__dict__}
    fractions._r33_trace=trace
    fractions._r33_raises=raises
    namespace={}
    exec("def hook(a,b):\n _r33_trace.append((str(a),str(b)))\n if _r33_raises: raise ArithmeticError('comparison code hook')\n return a._richcmp(b, operator.lt)\n",fractions.__dict__,namespace)
    try:
        original.__code__=namespace['hook'].__code__
        output['comparison-code-'+str(raises)]=observe(trace)
    finally:
        original.__code__=code
        for k,v in saved.items():
            if k in missing:del fractions.__dict__[k]
            else:fractions.__dict__[k]=v
print(json.dumps(output,sort_keys=True,indent=2))
