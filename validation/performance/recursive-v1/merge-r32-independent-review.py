"""Independent exact-hash integration review of the remote R32 module guard repair."""
import ast
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
from types import ModuleType

ROOT=Path(__file__).resolve().parent
REMOTE=Path('/workspace/scratch/784914aa7981/dexted-dsp-remote1969')
BEFORE=json.loads((ROOT/'merge-r32-source-before.json').read_text())
def digest(path):return sha256(path.read_bytes()).hexdigest()
current={name:digest(REMOTE/name) for name in BEFORE['source_map']}
assert current==BEFORE['source_map']
old_bytes=subprocess.check_output(['git','show','fd6c3a2:src/dexted_dsp/verify_hybrid.py'],cwd=REMOTE)
assert sha256(old_bytes).hexdigest()=='de78c1e7f558c539eb97c8dde90d45b778432253f4e8218a9f021fb3c1839c99'
assert current['src/dexted_dsp/verify_hybrid.py']=='da0ed302ce6dfffe4edc5029dc2cb909f7ddaf0857c48a1068bcf98ef54a426a'
def definitions(source):
    return {node.name:ast.dump(node,include_attributes=False) for node in ast.parse(source).body if isinstance(node,(ast.FunctionDef,ast.ClassDef))}
old_defs=definitions(old_bytes);new_defs=definitions((REMOTE/'src/dexted_dsp/verify_hybrid.py').read_bytes())
assert old_defs.keys()==new_defs.keys()
changed=[name for name in old_defs if old_defs[name]!=new_defs[name]]
assert changed==['_bernstein_initial_capability','_bernstein_native_protocol']
suite_path=ROOT/'merge-r32-native-suite.launcher.json';suite=json.loads(suite_path.read_text())
log=ROOT/'merge-r32-native-suite.log';text=log.read_text()
assert suite['status']=='finished' and suite['exit_status']==0 and suite['log_sha256']==digest(log)
assert suite['cwd']==str(REMOTE)
assert 'DEXTED_DSP_NATIVE_LIBRARY=/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so' in suite['argv']
assert re.search(r'Ran 460 tests',text) and re.search(r'OK \(skipped=3\)',text)
skips=[line for line in text.splitlines() if ') ... skipped ' in line]
assert len(skips)==3 and all('cgroup' in line for line in skips)
sys.path.insert(0,str(REMOTE/'src'))
from dexted_dsp import verify_hybrid as repaired
import fractions
import math
from fractions import Fraction as F
from unittest.mock import patch
old=ModuleType('dexted_dsp._merge_r32_old');old.__package__='dexted_dsp'
sys.modules[old.__name__]=old
exec(compile(old_bytes,'git:fd6c3a2/src/dexted_dsp/verify_hybrid.py','exec'),old.__dict__)
assert old._BERNSTEIN_NATIVE_CAPABILITY and repaired._BERNSTEIN_NATIVE_CAPABILITY
native_gcd=math.gcd
polynomial=[F(1),F(2),F(3),F(4)]

def observe(module,function,kind,mode):
    budget=module._Budget(262144,1000);events=[]
    def lookup():
        events.append(['gcd',budget.remaining])
        if mode=='raise':raise ValueError('foreign math lookup')
        return native_gcd
    class Proxy:
        gcd=property(lambda self:lookup())
    def missing(name):
        if name=='gcd':return lookup()
        raise AttributeError(name)
    def run():
        try:return ('value',function(polynomial,budget))
        except Exception as exc:return ('error',type(exc).__name__,str(exc))
    if kind=='foreign-proxy':
        with patch.object(fractions,'math',Proxy()):value=run()
    else:
        # Exercise an actual exact ModuleType whose missing gcd is supplied
        # by its public module-level __getattr__, not a foreign object.
        with patch.object(math,'gcd',native_gcd),patch.object(math,'__getattr__',missing,create=True):
            del math.gcd
            value=run()
    if value[0]=='value':value=('value',[[x.numerator,x.denominator] for x in value[1]])
    return {'value':value,'remaining':budget.remaining,'events':events}

cases=[]
for kind in ('foreign-proxy','native-module-missing-gcd'):
    for mode in ('observe','raise'):
        literal=observe(repaired,repaired._bernstein_fraction,kind,mode)
        previous=observe(old,old._bernstein,kind,mode)
        result=observe(repaired,repaired._bernstein,kind,mode)
        assert previous!=literal,(kind,mode,'old failure not reproduced')
        assert result==literal,(kind,mode,'remaining repair mismatch')
        cases.append({'kind':kind,'mode':mode,'literal':literal,'previous':previous,'repaired':result,
                      'previous_mismatch_reproduced':True,'repair_exact_observation_match':True})
record=dict(BEFORE)
record.update({'decision':'approve remote R32 module guard repair within reviewed scope',
    'all140_tracked_sources_tests_tools_native_files_unchanged':True,
    'local_native_suite':{'receipt':suite_path.name,'receipt_sha256':digest(suite_path),'log':log.name,'log_sha256':digest(log),
        'actual_exit_status':0,'run':460,'passed':457,'skipped':3,'skip_scope':'delegated cgroup only'},
    'independent_named_module_diagnostics':cases,
    'review_script_sha256':digest(Path(__file__)),
    'scope':['Only existing cold/hot admission functions changed; all arithmetic, original fallback, budgets, shape and public dispatch ASTs unchanged.',
             'Independent exact-hash old-source reproductions and repaired literal parity cover foreign fractions.math and actual math module-level missing-gcd lookup, both observing and raising.',
             'Remote focused22/native460/after-diagnostic actual receipts and published25c7592 CI record verified; CI record is historical, not a live query for1969d00.',
             'No performance measurements, production edits, staging or commits were performed by this review.']})
assert {name:digest(REMOTE/name) for name in current}==current
with (ROOT/'merge-r32-source-after.json').open('x') as out:json.dump(record,out,indent=2,sort_keys=True);out.write('\n')
print(json.dumps({'decision':record['decision'],'changed_definitions':changed,'native_suite':record['local_native_suite'],
    'diagnostics':[{'kind':case['kind'],'mode':case['mode'],'literal_calls':len(case['literal']['events']),
        'previous_calls':len(case['previous']['events']),'repaired_calls':len(case['repaired']['events']),
        'literal_remaining':case['literal']['remaining'],'previous_remaining':case['previous']['remaining'],
        'repaired_remaining':case['repaired']['remaining']} for case in cases]},indent=2))
