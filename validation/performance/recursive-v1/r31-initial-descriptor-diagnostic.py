from pathlib import Path
import hashlib,json
from unittest.mock import patch
from fractions import Fraction as F
from dexted_dsp.experimental import matrix_tail as tail
from dexted_dsp.experimental._matrix_exact import Q
assert hashlib.sha256(Path(tail.__file__).read_bytes()).hexdigest() == 'f5e24a8542395079d9d549b5920d98964376d70ddcd9bfd019f2a0e20da0dc52'
original=F.__dict__['numerator']
matrix=tuple(tuple(Q(F(i+j+1,16),F(i-j,32)) for j in range(3)) for i in range(3))
class Descriptor:
    def __get__(self,value,owner=None):
        if value is None:raise ValueError('class descriptor hook')
        return original.__get__(value,owner)
def observe(literal):
    try:
        with patch.object(F,'numerator',Descriptor()):
            if literal:
                with patch.object(tail,'_native_norm_parts',return_value=None):value=tail._norm_upper(matrix)
            else:value=tail._norm_upper(matrix)
        return ['value',str(value)]
    except Exception as error:return ['error',type(error).__name__,str(error)]
a,b=observe(True),observe(False)
print(json.dumps({'source_sha256':'f5e24a8542395079d9d549b5920d98964376d70ddcd9bfd019f2a0e20da0dc52','literal':a,'candidate':b,'equal':a==b},indent=2))
raise SystemExit(0 if a==b else 1)
