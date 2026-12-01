#!/usr/bin/env python3
"""Same-contract F03b tail comparison; no benchmark timing pass threshold."""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

from dexted_dsp.experimental import certify_decay_tail,verify_decay_tail
from dexted_dsp.experimental._matrix_exact import matrix_input

ROOT=Path(__file__).resolve().parents[3]
FIXTURE=ROOT/'benchmarks/mathematics/matrix_decay_tail_cases_v1.json'
OLD=ROOT/'benchmarks/mathematics/matrix_transient_cases.json'
METHODS=('numerical-range','block-contraction')


def canonical(p):
    return json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def summary(samples):
    s=sorted(samples)
    def q(p):
        i=(len(s)-1)*p;k=int(i)
        return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
    return {'p50_ms':statistics.median(s)/1e6,'p95_ms':q(.95),'p99_ms':q(.99)}


def run():
    raw=FIXTURE.read_bytes()
    f=json.loads(raw)
    old=OLD.read_bytes()
    if sha256(old).hexdigest()!=f['historical_fixture_sha256']:
        raise ValueError('historical fixture changed')
    if (f['refinements'],f['power_bits'],f['max_block'],f['trials'],f['warmups'])!=(12,128,32,30,5):
        raise ValueError('protocol changed')
    historical={c['id']:[[float.fromhex(x) for x in row] for row in c['matrix_hex']]
                for c in json.loads(old)['cases']}
    cases=[(c,historical[c['matrix']]) for c in f['historical_requests']]
    cases.extend((c,[[complex(*v) for v in row] for row in c['matrix']]) for c in f['controls'])
    records=[]
    for case,a in cases:
        start,gamma=case['start'],float(case['limit'])
        samples={m:[] for m in METHODS}
        first,wire_seen,proofs={},{},{}
        for i in range(36):
            order=METHODS if i%2==0 else METHODS[::-1]
            for method in order:
                t=perf_counter_ns()
                p=certify_decay_tail(a,start,gamma,method=method,
                     refinement_steps=f['refinements'],power_bits=f['power_bits'],max_block=f['max_block'])
                wire=canonical(p)
                valid=verify_decay_tail(json.loads(wire),a,start,gamma)
                elapsed=perf_counter_ns()-t
                if p['status'] not in ('certified','unknown') or valid!=(p['status']=='certified'):
                    raise ValueError('producer/consumer mismatch: '+case['id']+'/'+method)
                if p['status']!=case['expected'][METHODS.index(method)]:
                    raise ValueError('predeclared control outcome changed: '+case['id']+'/'+method)
                if method not in wire_seen:wire_seen[method]=wire;proofs[method]=p
                if wire!=wire_seen[method]:raise ValueError('nondeterministic proof')
                if i==0:first[method]=elapsed
                elif i>5:samples[method].append(elapsed)
        stats={m:summary(samples[m]) for m in METHODS}
        outputs={}
        for method in METHODS:
            p=proofs[method]
            outputs[method]={'status':p['status'],'wire_bytes':len(wire_seen[method]),
                'wire_sha256':sha256(wire_seen[method]).hexdigest(),
                'bound_upper':p.get('bound_upper'),'candidate_upper':p.get('candidate_upper'),
                'reason':p.get('reason'),
                'block_length':p.get('witness',{}).get('block_length'),
                'radius_upper':p.get('witness',{}).get('range',{}).get('radius_upper')}
        records.append({'id':case['id'],'matrix_hex':matrix_input(a)[1],
                        'start':start,'limit_hex':gamma.hex(),'expected':case['expected'],
                        'outputs':outputs,'first_ns':first,'samples_ns':samples,'summary':stats})
    return {'schema':'dexted-dsp/matrix-decay-tail-pilot/v1',
            'source_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'fixture_sha256':sha256(raw).hexdigest(),'old_fixture_sha256':sha256(old).hexdigest(),
            'driver_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'source_hashes':{name:sha256((ROOT/'src/python/dexted_dsp/experimental/matrix'/name).read_bytes()).hexdigest()
                for name in ('matrix_tail.py','matrix_tail_verify.py','matrix.py','matrix_verify.py','_matrix_exact.py')},
            'host':platform.platform(),'python':sys.version,'processor':platform.processor(),
            'cases':len(records),'trials':30,'warmups':5,'timed_observations':len(records)*60,
            'results':records,
            'scope':'Same strict all-future fixed-matrix norm assertion. Producer+canonical serialize/parse+independent verify. UNKNOWN is not a successful proof. Shared CI host, no RSS/external hardware or Lyapunov baseline.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result=run()
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print('F03B_EVIDENCE_JSON='+json.dumps(result,separators=(',',':')))
