#!/usr/bin/env python3
"""F02: fixed factorized proof batch, separate preparation and warm timing."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

from dexted_dsp import Biquad, prepare_factor_verifier
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.verify_hybrid import verify_hybrid_cascade

ROOT=Path(__file__).resolve().parents[3]
FIXTURE=ROOT/'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
FIXTURE_SHA='500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
GAMMAS=(1.,1.125,1.25,1.5)


def timed(fn):
    t=perf_counter_ns()
    result=fn()
    return result,perf_counter_ns()-t


def summary(samples):
    s=sorted(samples)
    def q(p):
        i=(len(s)-1)*p
        k=int(i)
        return (s[k]+(i-k)*(s[min(k+1,len(s)-1)]-s[k]))/1e6
    return {'p50_ms':statistics.median(s)/1e6,'p95_ms':q(.95),'p99_ms':q(.99)}


def run():
    raw=FIXTURE.read_bytes()
    if sha256(raw).hexdigest()!=FIXTURE_SHA:
        raise ValueError('frozen fixture changed')
    selected={f'attenuation-{n:02d}' for n in (2,4,8,16,32)}
    cases=[c for c in json.loads(raw)['cases'] if c['id'] in selected]
    if {c['id'] for c in cases}!=selected:
        raise ValueError('missing frozen case')
    for precision in ('float32','float64'):
        for n in (2,4,8,16,32):
            cases.append({'id':f'factorized-control/{precision}/{n}',
                          'precision':precision,'sections_hex':[[x.hex() for x in (.25,.0625,-.125,.125,.25)]]*n})
    records=[]
    for case in cases:
        precision=case['precision']
        rows=tuple(Biquad.from_coefficients([float.fromhex(x) for x in row],precision=precision)
                   for row in case['sections_hex'])
        proof_batch=[certify_hybrid_cascade(rows,gamma,precision=precision) for gamma in GAMMAS]
        if any(p['status']!='certified' or p['proof']['kind']!='factorized' for p in proof_batch):
            raise ValueError('unexpected producer proof: '+case['id'])
        prepare=lambda:prepare_factor_verifier(rows,precision=precision)
        prep_samples=[]
        for i in range(35):
            prepared,elapsed=timed(prepare)
            if i>=5: prep_samples.append(elapsed)
        samples={'unprepared':[],'prepared':[]}
        for trial in range(35):
            order=('unprepared','prepared') if trial%2==0 else ('prepared','unprepared')
            for lane in order:
                for gamma,proof in zip(GAMMAS,proof_batch):
                    fn=(lambda:verify_hybrid_cascade(proof,rows,gamma,precision=precision)) if lane=='unprepared' else (lambda:prepared.verify(proof,gamma))
                    valid,elapsed=timed(fn)
                    if not valid: raise ValueError('verification mismatch: '+case['id'])
                    if trial>=5: samples[lane].append(elapsed)
        stats={k:summary(v) for k,v in samples.items()}
        prep=summary(prep_samples)
        records.append({'id':case['id'],'precision':precision,'sections':len(rows),
                        'thresholds_hex':[g.hex() for g in GAMMAS],
                        'proof_sha256':[sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest() for p in proof_batch],
                        'prepare_samples_ns':prep_samples,'samples_ns':samples,'prepare_summary':prep,
                        'summary':stats,'warm_p50_speedup':stats['unprepared']['p50_ms']/stats['prepared']['p50_ms']})
    return {'schema':'dexted-dsp/prepared-factor-checker-pilot/v1',
            'source_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'baseline':'same-revision unprepared independent checker',
            'fixture_sha256':FIXTURE_SHA,'driver_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'candidate_source_sha256':sha256((ROOT/'src/python/dexted_dsp/certification/verify_hybrid.py').read_bytes()).hexdigest(),
            'host':platform.platform(),'python':sys.version,'processor':platform.processor(),
            'cases':len(records),'thresholds_per_case':len(GAMMAS),'trials':30,'warmups':5,
            'timed_verifications':len(records)*len(GAMMAS)*60,'timed_preparations':len(records)*30,
            'results':records,'scope':'Identical in-memory factorized PASS proof and caller threshold; shared CI runner. Separate preparation; excludes producer, parser, serialization, I/O and RSS. No timing pass criterion or external reproduction.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    result=run()
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print('F02_EVIDENCE_JSON='+json.dumps(result,separators=(',',':')))
