from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, '/workspace/scratch/784914aa7981/dexted-dsp-r27/src')
from dexted_dsp import Biquad, verify_hybrid as checker
row=Biquad.from_coefficients([.5,0.,0.,0.,0.])
object.__delattr__(row,'a')
reads=[]
def accessor(self,name):
    if name=='a':
        reads.append(name)
        return (1.,.25,.5)
    raise AttributeError(name)
with patch.object(Biquad,'__getattr__',accessor,create=True):
    checker._jury_fraction(row)
    expected=reads[:]
    reads.clear()
    checker._denominator_jury([row])
    actual=reads[:]
print({'scenario':'native Biquad missing a slot with added __getattr__','literal_reads':expected,'candidate_reads':actual},flush=True)
assert actual==expected,'candidate changed the original accessor-call count'
