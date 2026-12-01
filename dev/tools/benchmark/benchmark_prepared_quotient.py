#!/usr/bin/env python3
"""Prepared quotient pilot v1: run isolated lanes, retain raw trials and receipts."""
import argparse
import hashlib
import json
import platform
import random
import resource
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

from dexted_dsp.experimental import (bound_quotient_matrix_polynomial,
                                    verify_quotient_matrix_certificate)

ROOT=Path(__file__).resolve().parents[3]
CONFIG=((1,1,8),(2,2,8),(3,2,6))
SEED=20261129

def corpus():
    rng=random.Random(SEED)
    def matrix(n):
        return [[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                 for _ in range(n)] for _ in range(n)]
    return [(matrix(n),[[matrix(m) for _ in range(d+1)] for _ in range(8)])
            for n,m,d in CONFIG]

def encode(p):
    return json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def summarize(xs):
    if not xs:return None
    s=sorted(xs)
    def q(p):
        i=(len(s)-1)*p;k=int(i)
        return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
    return {'p50_ms':q(.5),'p95_ms':q(.95),'p99_ms':q(.99)}

def lane(cohort,method):
    a,polys=corpus()[cohort]
    n,m,d=CONFIG[cohort]
    if method=='prepared':
        from dexted_dsp.experimental import prepare_quotient_matrix,prepare_quotient_verifier
    def batch():
        wires=[]
        if method=='prepared':
            producer=prepare_quotient_matrix(a,d)
            verifier=None
            for b in polys:
                wire=encode(producer.bound(b))
                report=json.loads(wire)
                if verifier is None:
                    verifier=prepare_quotient_verifier(a,report,d)
                if not verifier.verify(report,b):raise RuntimeError('prepared rejected')
                wires.append(wire)
        else:
            for b in polys:
                wire=encode(bound_quotient_matrix_polynomial(a,b))
                if not verify_quotient_matrix_certificate(json.loads(wire),a,b):
                    raise RuntimeError('one-shot rejected')
                wires.append(wire)
        return wires
    samples=[];failures=[];digests=None;bytes_total=None;first=None;warmups=[]
    for trial in range(34):
        start=perf_counter_ns()
        try:
            wires=batch()
            elapsed=perf_counter_ns()-start
            observed=[hashlib.sha256(w).hexdigest() for w in wires]
            if digests is None:digests=observed;bytes_total=sum(map(len,wires))
            if observed!=digests:raise RuntimeError('nondeterministic proof')
            # Cross-check outside the timing boundary, including every prepared report.
            if not all(verify_quotient_matrix_certificate(json.loads(w),a,b)
                       for w,b in zip(wires,polys)):
                raise RuntimeError('independent one-shot verification failed')
            if trial==0:first=elapsed
            elif trial<=3:warmups.append(elapsed)
            else:samples.append(elapsed)
        except Exception as error:
            failures.append({'trial':trial,'error':repr(error),'elapsed_ns':perf_counter_ns()-start})
    return {'cohort':cohort,'base_dimension':n,'coefficient_dimension':m,'degree':d,
            'method':method,'first_ns':first,'warmup_ns':warmups,'samples_ns':samples,
            'summary':summarize(samples),'failure_count':len(failures),'failures':failures,
            'proof_bytes_per_batch':bytes_total,'proof_sha256':digests,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'peak_rss_scope':'Linux process maximum RSS including interpreter and untimed crosschecks'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--lane',choices=('one-shot','prepared'));p.add_argument('--cohort',type=int,choices=range(3))
    p.add_argument('--baseline',type=Path);p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.lane:
        print(json.dumps(lane(args.cohort,args.lane),sort_keys=True));return
    if not args.baseline or not args.output or not sys.platform.startswith('linux'):
        p.error('Linux, --baseline and --output required')
    import os
    records=[]
    for cohort in range(3):
        for method in ('one-shot','prepared'):
            root=args.baseline.resolve() if method=='one-shot' else ROOT
            src=root/'src/python' if (root/'src/python/dexted_dsp').is_dir() else root/'src'
            env={**os.environ,'PYTHONPATH':str(src)}
            result=subprocess.run([sys.executable,__file__,'--lane',method,'--cohort',str(cohort)],
                                  env=env,capture_output=True,text=True)
            if result.returncode:
                records.append({'cohort':cohort,'method':method,'process_error':result.stderr})
            else:records.append(json.loads(result.stdout))
    same=all(records[i].get('proof_sha256')==records[i+1].get('proof_sha256') and
             records[i].get('proof_sha256') is not None for i in range(0,6,2))
    ok=same and all(r.get('failure_count')==0 and len(r.get('samples_ns',[]))==30 for r in records)
    def rev(root):
        return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    paths=['src/python/dexted_dsp/experimental/matrix/matrix_quotient.py',
           'src/python/dexted_dsp/experimental/matrix/matrix_quotient_verify.py',
           'src/python/dexted_dsp/experimental/__init__.py','dev/tools/benchmark/benchmark_prepared_quotient.py',
           'dev/tests/computation/test_matrix_prepared_quotient.py']
    report={'schema':'dexted-dsp/prepared-quotient-pilot/v1','seed':SEED,
            'baseline_sha':rev(args.baseline),'candidate_parent_sha':rev(ROOT),
            'candidate_source_hashes':{path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest() for path in paths},
            'host':platform.platform(),'processor':platform.processor(),'python':sys.version,
            'batch_size':8,'trials':30,'warmups':3,'all_proof_bytes_identical':same,
            'passed':ok,'results':records,'scope':'internal ablation; no public comparator qualification'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    if not ok:raise SystemExit(1)

if __name__=='__main__':main()

