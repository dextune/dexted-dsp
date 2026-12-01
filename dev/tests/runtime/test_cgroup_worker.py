"""Linux charged-memory and process-group quota tests.

Actual kernel cases run only when the test harness creates an explicitly
delegated private cgroup parent. Ordinary unit tests prove fail-closed behavior.
"""
import os
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from dexted_dsp import CgroupMemoryPolicy,CgroupReceipt,WorkerLimits,run_isolated


PAYLOAD=b'{"type":"biquad","coefficients":[0.25,0,0,-0.5,0]}'
PARENT=os.environ.get('DEXTED_CGROUP_TEST_PARENT')


def limits(**kw):
    kw.setdefault('address_space_bytes',None)
    return WorkerLimits(**kw)


def injected(code):
    def command(*paths):return [sys.executable,'-c',code,*map(str,paths)]
    return patch('dexted_dsp.worker._command',side_effect=command)


class CgroupPolicyTests(unittest.TestCase):
    def test_unavailable_policy_never_launches(self):
        with tempfile.TemporaryDirectory() as parent:
            policy=CgroupMemoryPolicy(parent,64*1024**2)
            with patch('dexted_dsp.worker.subprocess.Popen') as launch:
                result=run_isolated(PAYLOAD,limits(),cgroup_policy=policy)
                launch.assert_not_called()
            self.assertEqual(result.execution_status,'unsupported')
            self.assertFalse(result.verified)
            self.assertIsNone(result.cgroup_receipt)
            with patch('dexted_dsp.worker.subprocess.Popen') as launch:
                r=run_isolated(PAYLOAD,limits(max_rss_bytes=64*1024**2),cgroup_policy=policy)
                launch.assert_not_called()
            self.assertEqual(r.execution_status,'unsupported')
            self.assertFalse(r.verified)
            r=run_isolated(PAYLOAD,limits(max_input_bytes=1),cgroup_policy=policy)
            self.assertEqual(r.execution_status,'invalid_input')
            self.assertEqual(r.request_digest,'')
            self.assertEqual(list(Path(parent).iterdir()),[])

    def test_receipt_faults_block_actual_valid_worker_result(self):
        # The mock injects receipt faults only: real disposable workers
        # still produce and independently verify the safe proof.
        policy=CgroupMemoryPolicy(str(Path(tempfile.gettempdir()).resolve()/'mock-delegated'),64*1024**2,8)
        good=CgroupReceipt(64*1024**2,12*1024**2,0,0,0,0,8,0,True,False)
        cases=[
            (good,'completed'),
            (replace(good,memory_limit_events=1),'resource_limited'),
            (replace(good,oom_events=1),'resource_limited'),
            (replace(good,oom_kills=1),'resource_limited'),
            (replace(good,pids_limit_events=1),'resource_limited'),
            (replace(good,memory_peak_bytes=64*1024**2+1),'resource_limited'),
            (replace(good,memory_limit_bytes=32*1024**2),'internal_error'),
            (replace(good,pids_limit=7),'internal_error'),
            (replace(good,swap_limit_bytes=1),'internal_error'),
            (replace(good,policy_intact=False),'internal_error'),
            (replace(good,residual_processes=True),'internal_error'),
            (replace(good,memory_limit_events=-1),'internal_error'),
            (replace(good,oom_events=True),'internal_error'),
            (replace(good,policy_intact=1),'internal_error'),
            (None,'internal_error'),
        ]
        for receipt,expected in cases:
            with self.subTest(receipt=receipt):
                group=Mock()
                group.closed=True
                group.wrap.side_effect=lambda command: command
                group.finish.return_value=receipt
                with patch('dexted_dsp.worker._CgroupSession',return_value=group):
                    result=run_isolated(PAYLOAD,limits(),cgroup_policy=policy)
                group.finish.assert_called_once()
                self.assertEqual(result.execution_status,expected,result.as_dict())
                self.assertEqual(result.verified,expected=='completed')
                if expected!='completed':
                    self.assertIsNone(result.decision)

    def test_types_and_legacy_serialization(self):
        for p,mem,n in [('relative',64*1024**2,8),('/',True,8),
                        ('/',16*1024**2,8),('/',64*1024**2,1),('/',64*1024**2,True)]:
            with self.assertRaises(ValueError):
                CgroupMemoryPolicy(p,mem,n)
        self.assertNotIn('cgroup_receipt',run_isolated(PAYLOAD,limits()).as_dict())


@unittest.skipUnless(PARENT and sys.platform.startswith('linux'),
                     'requires explicit delegated Linux cgroup-v2 parent')
class CgroupKernelTests(unittest.TestCase):
    def setUp(self):
        self.policy=CgroupMemoryPolicy(PARENT,64*1024**2)
        self.before={p.name for p in Path(PARENT).iterdir() if p.is_dir()}

    def tearDown(self):
        self.assertEqual({p.name for p in Path(PARENT).iterdir() if p.is_dir()},self.before,
                         'per-request cgroup must be removed')

    def test_valid_both_workers_and_policy_receipt(self):
        r=run_isolated(PAYLOAD,limits(),cgroup_policy=self.policy)
        self.assertTrue(r.verified,r.as_dict())
        receipt=r.cgroup_receipt
        self.assertIsNotNone(receipt)
        self.assertTrue(receipt.policy_intact)
        self.assertEqual(receipt.memory_limit_bytes,self.policy.max_memory_bytes)
        self.assertEqual(receipt.swap_limit_bytes,0)
        self.assertGreater(receipt.memory_peak_bytes,0)
        self.assertLessEqual(receipt.memory_peak_bytes,self.policy.max_memory_bytes)
        self.assertEqual(receipt.oom_kills,0)
        self.assertFalse(receipt.residual_processes)
        print('CGROUP_VALID_RECEIPT='+str(r.as_dict()['cgroup_receipt']))

    def test_kernel_oom_blocks_and_recovers(self):
        # A dedicated 64 MiB leaf contains only this disposable job. Parent
        # and other runner tasks are outside it. Touch every page of allocation.
        code='x=bytearray(256*1024**2)\nfor i in range(0,len(x),4096):x[i]=1'
        with injected(code):
            r=run_isolated(PAYLOAD,limits(wall_seconds=10),cgroup_policy=self.policy)
        self.assertFalse(r.verified)
        self.assertEqual(r.execution_status,'resource_limited',r.as_dict())
        self.assertGreater(r.cgroup_receipt.oom_events,0)
        self.assertGreater(r.cgroup_receipt.oom_kills,0)
        print('CGROUP_OOM_RECEIPT='+str(r.as_dict()['cgroup_receipt']))
        self.assertTrue(run_isolated(PAYLOAD,limits(),cgroup_policy=self.policy).verified)

    def test_residual_descendant_is_killed_before_approval(self):
        code=('import sys,subprocess\n'
              'from dexted_dsp.worker import _child_main\n'
              'assert _child_main(sys.argv[1:])==0\n'
              'subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"],'
              'stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,'
              'start_new_session=True)\n')
        with injected(code):
            r=run_isolated(PAYLOAD,limits(),cgroup_policy=self.policy)
        self.assertFalse(r.verified)
        self.assertEqual(r.execution_status,'internal_error',r.as_dict())
        self.assertTrue(r.cgroup_receipt.residual_processes)
        self.assertTrue(run_isolated(PAYLOAD,limits(),cgroup_policy=self.policy).verified)
