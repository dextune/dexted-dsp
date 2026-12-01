"""F06a: a producer PASS receipt alone must never approve a request."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dexted_dsp.worker import WorkerLimits,run_isolated


def payload(kind='biquad', unsafe=False, precision='float64'):
    row=[1.,0.,0.,0.,0.] if unsafe else [.25,-0.,0.,-.5,0.]
    result={'type':kind,'precision':precision,'max_gain':1.}
    result['coefficients' if kind=='biquad' else 'sections']=row if kind=='biquad' else [row,row]
    return json.dumps(result).encode()


def limits(**kw):
    kw.setdefault('address_space_bytes',None)
    return WorkerLimits(**kw)


def inject(code, second=False):
    name='_verification_command' if second else '_command'
    def command(*paths):return [sys.executable,'-c',code,*map(str,paths)]
    return patch('dexted_dsp.worker.'+name,side_effect=command)


def mutate_result(code):
    return ('import sys,json,pathlib\n'
            'from dexted_dsp.worker import _child_main\n'
            'assert _child_main(sys.argv[1:])==0\n'
            'p=pathlib.Path(sys.argv[2]);m=json.loads(p.read_text())\n'
            +code+'\np.write_text(json.dumps(m))\n')


class SecondVerifierTests(unittest.TestCase):
    def test_valid_schemas_and_precisions(self):
        for engine in ('legacy','hybrid'):
            for kind in ('biquad','cascade'):
                for precision in ('float32','float64'):
                    r=run_isolated(payload(kind,precision=precision),limits(engine=engine))
                    self.assertTrue(r.verified,r.as_dict())
                    self.assertFalse(r.deployment_allowed)
                    self.assertFalse(run_isolated(payload(kind,True,precision),limits(engine=engine)).verified)

    def test_swapped_request_with_matching_raw_digest(self):
        code=('import sys,json,pathlib,hashlib\n'
              'from dexted_dsp.worker import _child_main\n'
              'q=pathlib.Path(sys.argv[1]);original=q.read_bytes()\n'
              'obj=json.loads(original);obj["coefficients"]=[.25,0,0,0,0]\n'
              'q.write_text(json.dumps(obj));assert _child_main(sys.argv[1:])==0\n'
              'p=pathlib.Path(sys.argv[2]);m=json.loads(p.read_text())\n'
              'm["request_digest"]=hashlib.sha256(original).hexdigest()\n'
              'p.write_text(json.dumps(m))')
        with inject(code):
            r=run_isolated(payload(unsafe=True),limits())
        self.assertFalse(r.verified)
        self.assertEqual(r.execution_status,'internal_error')
        self.assertTrue(run_isolated(payload(),limits()).verified)

    def test_forged_claim_metadata_and_witness(self):
        for alteration in (
            'm["decision"]["input_digest"]="0"*64',
            'm["decision"]["proof"]["witness"]["endpoints_minus_plus"]=["1","1"]',
            'm["decision"]["proof"]["coefficients_hex"][1]="0x0.0p+0"',
            'm["decision"]["proof"]["max_gain_hex"]="0x1.0p+1"',
            'm["decision"]["proof"]["schema"]="dexted-dsp/cascade/v1"',
        ):
            with self.subTest(alteration=alteration),inject(mutate_result(alteration)):
                r=run_isolated(payload(),limits())
                self.assertEqual(r.execution_status,'internal_error',r.as_dict())
                self.assertFalse(r.verified)
        # Matching proof math but wrong declared precision cannot be substituted.
        with inject(mutate_result('m["decision"]["proof"]["precision"]="float64"')):
            r=run_isolated(payload('cascade',precision='float32'),limits(engine='hybrid'))
        self.assertFalse(r.verified)

    def test_proof_cap_enforced_on_claimed_pass(self):
        code=('import sys,json,pathlib\nfrom dexted_dsp.worker import _child_main\n'
              'p=pathlib.Path(sys.argv[3]);o=json.loads(p.read_text());o["max_proof_bytes"]=4194304\n'
              'p.write_text(json.dumps(o));raise SystemExit(_child_main(sys.argv[1:]))')
        with inject(code):
            r=run_isolated(payload(),limits(max_proof_bytes=16))
        self.assertEqual(r.execution_status,'resource_limited')
        self.assertFalse(r.verified)

    def test_second_process_failure_receipt_and_recovery(self):
        for code in ('import os;os._exit(7)','pass',
                     'import sys,pathlib;pathlib.Path(sys.argv[3]).write_text("{}")',
                     'import sys,pathlib;pathlib.Path(sys.argv[3]).write_bytes(b"x"*4097)'):
            with inject(code,second=True):
                r=run_isolated(payload(),limits())
            self.assertFalse(r.verified)
            self.assertEqual(r.execution_status,'internal_error')
        self.assertTrue(run_isolated(payload(),limits()).verified)

    def test_second_process_cannot_extend_deadline(self):
        children=[]
        original=subprocess.Popen
        def launch(*args,**kw):
            p=original(*args,**kw);children.append(p);return p
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'started'
            code=f'import time,pathlib;pathlib.Path({str(marker)!r}).write_text("yes");time.sleep(60)'
            with inject(code,second=True),patch('dexted_dsp.worker.subprocess.Popen',side_effect=launch):
                r=run_isolated(payload(),limits(wall_seconds=3.))
            self.assertTrue(marker.exists(),'second process must have been launched')
        self.assertEqual(r.execution_status,'timeout',r.as_dict())
        self.assertFalse(r.verified)
        self.assertEqual(len(children),2)
        self.assertTrue(all(p.poll() is not None for p in children))
        self.assertLess(r.elapsed_seconds,5.)
        self.assertTrue(run_isolated(payload(),limits()).verified)

    @unittest.skipUnless(sys.platform.startswith('linux'),'Linux AS receipt')
    def test_second_process_install_failure_is_blocked(self):
        code=('import sys\nimport dexted_dsp._worker_verify_process as v\n'
              'def fail(*args):raise OSError("injected")\n'
              'v._install_address_limit=fail\n'
              'raise SystemExit(v._verification_main(sys.argv[1:]))')
        with inject(code,second=True):
            r=run_isolated(payload(),WorkerLimits(address_space_bytes=64*1024*1024))
        self.assertFalse(r.verified)
        self.assertEqual(r.execution_status,'internal_error')
        self.assertTrue(run_isolated(payload(),WorkerLimits(address_space_bytes=64*1024*1024)).verified)
