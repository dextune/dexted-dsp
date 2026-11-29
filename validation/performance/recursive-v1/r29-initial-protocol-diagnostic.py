import sys
from unittest.mock import patch
sys.path.insert(0, '/workspace/scratch/784914aa7981/dexted-dsp-r29/src')
from dexted_dsp import Biquad, model, prepared
row=Biquad.from_coefficients([.5,0.,0.,0.,0.])
def literal(rows,precision):
    for section in rows:
        rounded=Biquad.from_coefficients(section.coefficients,precision=precision)
        if rounded.hex_coefficients()!=section.hex_coefficients():
            raise ValueError('prepare_cascade requires already deployed float32 values')
def outcome(function):
    try:return ('value',function([row],'float32'))
    except Exception as exc:return ('error',type(exc).__name__,str(exc))
records=[]
with patch.object(Biquad,'__new__',None,create=True):
    expected=outcome(literal)
    actual=outcome(prepared._validate_precision)
    records.append({'scenario':'explicit None replaces previously absent Biquad.__new__','literal':expected,'candidate':actual,'equal':actual==expected})
def deny_native_float(cls,subclass):
    return False if subclass is float else NotImplemented
try:
    with patch.object(model.Real,'__subclasshook__',classmethod(deny_native_float)):
        model.Complex._abc_caches_clear()
        model.Real._abc_caches_clear()
        expected=outcome(literal)
        actual=outcome(prepared._validate_precision)
        records.append({'scenario':'Real.__subclasshook__ rejects native float','literal':expected,'candidate':actual,'equal':actual==expected})
finally:
    model.Complex._abc_caches_clear()
    model.Real._abc_caches_clear()
for record in records:print(record,flush=True)
assert all(record['equal'] for record in records),'candidate bypassed an original constructor or numeric-ABC hook'
