#!/usr/bin/env python3
"""F03a: byte-identical numerical-range proof and full pipeline timing."""
from __future__ import annotations
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns
from unittest.mock import patch

from dexted_dsp.experimental import matrix as engine
from dexted_dsp.experimental.matrix_verify import verify_numerical_range

ROOT=Path(__file__).resolve().parents[3]
OLD=ROOT/'benchmarks/mathematics/matrix_transient_cases.json'
FIXTURE=ROOT/'benchmarks/mathematics/matrix_support_controls_v1.json'
BASELINE='862861c69d162a95d74dec0f747cab88f6c76f98'
def baseline_support_certificate(matrix, direction, refinements):
    h = engine._support_matrix(matrix, *direction)
    lower = max(h[i][i].real for i in range(len(h)))
    upper = max(h[i][i].real + sum((abs(h[i][j].real) + abs(h[i][j].imag)
                    for j in range(len(h)) if j != i), F(0)) for i in range(len(h)))
    factor = engine._ldl_psd(engine._shift(h, upper))
    if factor is None:
        raise ArithmeticError('Gershgorin upper bound failed exact PSD check')
    for _ in range(refinements):
        middle = (lower + upper) / 2
        trial = engine._ldl_psd(engine._shift(h, middle))
        if trial is None:
            lower = middle
        else:
            upper, factor = middle, trial
    l, d = factor
    return {'normal': list(direction), 'upper': engine.pack(upper),
            'lower_factor': [[engine.pack_q(x) for x in row] for row in l],
            'diagonal': [engine.pack(x) for x in d]}



def canonical(proof):
    return json.dumps(proof,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def summary(samples):
    s=sorted(samples)
    def q(p):
        i=(len(s)-1)*p
        k=int(i)
        return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
    return {'p50_ms':statistics.median(s)/1e6,'p95_ms':q(.95),'p99_ms':q(.99)}


def pipeline(a, steps):
    proof=engine.certify_numerical_range(a,refinement_steps=steps)
    wire=canonical(proof)
    if not verify_numerical_range(json.loads(wire),a):
        raise ValueError('numerical-range certificate did not verify')
    return wire


def run():
    raw=FIXTURE.read_bytes()
    fixture=json.loads(raw)
    old_raw=OLD.read_bytes()
    if sha256(old_raw).hexdigest()!=fixture['previous_fixture_sha256']:
        raise ValueError('historical fixture changed')
    if fixture['refinements']!=12 or fixture['trials']!=30 or fixture['warmups']!=5:
        raise ValueError('protocol changed')
    cases=[(c['id'],[[float.fromhex(v) for v in row] for row in c['matrix_hex']])
           for c in json.loads(old_raw)['cases']]
    cases.extend((c['id'],[[complex(*v) for v in row] for row in c['matrix']])
                 for c in fixture['controls'])
    results=[]
    optimized=engine._support_certificate
    for name,a in cases:
        raw_samples={'baseline':[],'optimized':[]}
        first={}
        wires={}
        for i in range(36): # first, five warmups, 30 retained warm calls
            lanes=[('baseline',baseline_support_certificate),('optimized',optimized)]
            if i%2: lanes.reverse()
            for lane,fn in lanes:
                with patch.object(engine,'_support_certificate',fn):
                    t=perf_counter_ns()
                    wire=pipeline(a,fixture['refinements'])
                    elapsed=perf_counter_ns()-t
                if lane not in wires: wires[lane]=wire
                if wire!=wires[lane]: raise ValueError('nondeterministic proof')
                if i==0: first[lane]=elapsed
                elif i>5: raw_samples[lane].append(elapsed)
        if wires['baseline']!=wires['optimized']:
            raise ValueError('proof byte mismatch: '+name)
        stats={lane:summary(samples) for lane,samples in raw_samples.items()}
        results.append({'id':name,'dimension':len(a),'proof_bytes':len(wires['optimized']),
                        'proof_sha256':sha256(wires['optimized']).hexdigest(),
                        'first_ns':first,'samples_ns':raw_samples,'summary':stats,
                        'speedup_p50':stats['baseline']['p50_ms']/stats['optimized']['p50_ms']})
    return {'schema':'dexted-dsp/matrix-support-search-pilot/v1',
            'source_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'baseline_sha':BASELINE,'fixture_sha256':sha256(raw).hexdigest(),
            'old_fixture_sha256':sha256(old_raw).hexdigest(),
            'driver_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'producer_sha256':sha256((ROOT/'src/python/dexted_dsp/experimental/matrix/__init__.py').read_bytes()).hexdigest(),
            'consumer_sha256':sha256((ROOT/'src/python/dexted_dsp/experimental/matrix/matrix_verify.py').read_bytes()).hexdigest(),
            'python':sys.version,'host':platform.platform(),'processor':platform.processor(),
            'trials':30,'warmups':5,'case_count':len(results),'timed_observations':len(results)*60,
            'results':results,'scope':'Producer + canonical JSON serialize/parse + same independent verifier; proof bytes identical; shared CI host, no RSS or external comparison.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result=run()
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print('F03A_EVIDENCE_JSON='+json.dumps(result,separators=(',',':')))
