#!/usr/bin/env python3
"""F04 finite multi-section exact-oracle and transport mutation campaign.

Analytic cohorts have simultaneous exact peak locations or unity all-pass
factors. The mixed cohort uses an independent SymPy exact root-count oracle
on its <=4-section non-all-pass core. Unstable cancellation remains invalid
for the original section-stability contract. No grid is used as an oracle.
"""
from __future__ import annotations
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import random
import subprocess
import sys
import time

import sympy
from sympy_oracle_audit import oracle_verdict
from dexted_dsp import (Biquad,certify_hybrid_cascade,verify_hybrid_cascade,
    verify_hybrid_rejection,verify_cascade,verify_serialized_certificate)
from dexted_dsp.native import NativeCascade,NativeCascadeVerifier
from dexted_dsp.compact import encode_compact_certificate,verify_compact_certificate
from dexted_dsp.envelope import parse_certificate_json

ROOT=Path(__file__).resolve().parents[3]
SEED=20261130
FAMILIES=('allpass','dc','nyquist','resonant','unstable-cancel','mixed')
SIZES=(1,2,4,8,16,32)
PRECISIONS=('float32','float64')
MAX_DEPTH=12
MAX_NODES=255
MAX_STURM_STEPS=100_000


def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def gain(rng):
    return 2.**rng.randrange(-2,3)


def allpass(rng,precision,g=1.):
    # Original stable denominator (a1,a2) with exact deployed dyadic values.
    # Reversed coefficients yield unit magnitude, times the exact scalar g.
    k=16 if precision=='float32' else 40
    a1=math.ldexp(rng.randrange(-(1<<(k-1)),1<<(k-1)),-k)
    a2=math.ldexp(rng.randrange(0,1<<(k-2)),-k)
    return [g*a2,g*a1,g,a1,a2]


def generator(precision,n,family,index,rng):
    peak=F(1)
    values=[]
    if family=='mixed':
        for _ in range(min(n,4)):
            values.append([rng.randint(-24,24)/32 for _ in range(3)]+
                          [rng.randint(-16,16)/32,rng.randint(-8,8)/32])
        core=len(values)
        values.extend(allpass(rng,precision) for _ in range(n-core))
        rows=tuple(Biquad.from_coefficients(v,precision=precision) for v in values)
        gamma=2.**rng.randrange(-3,4)
        sos=[list(r.b)+list(r.a) for r in rows[:core]]
        verdict=oracle_verdict(sos,gamma)
        return rows,gamma,verdict,'sympy-exact-core-times-stable-unit-allpass'
    if family=='unstable-cancel':
        values=[allpass(rng,precision) for _ in range(n)]
        pos=rng.randrange(n)
        # H cancels algebraically but original denominator is marginal.
        a1=math.ldexp(rng.randrange(-32768,32768),-16)
        values[pos]=[1.,a1,1.,a1,1.]
        return tuple(Biquad.from_coefficients(v,precision=precision) for v in values),2.,'denominator_not_schur','original-section-jury'
    for _ in range(n):
        g=gain(rng);peak*=F(g)
        if family=='allpass':
            v=allpass(rng,precision,g)
        elif family in ('dc','nyquist'):
            k=16 if precision=='float32' else 40
            a=math.ldexp(rng.randrange(0,1<<k),-k)
            v=[g*(1-a),0.,0.,-a if family=='dc' else a,0.]
        elif family=='resonant':
            e=rng.randint(3,20 if precision=='float32' else 50)
            r=1.-2.**-e
            b=g*(1-r)/2.
            v=[b,0.,-b,0.,r]
        else:raise AssertionError(family)
        values.append(v)
    rows=tuple(Biquad.from_coefficients(v,precision=precision) for v in values)
    if any(tuple(v)!=row.coefficients for v,row in zip(values,rows)):
        raise AssertionError('analytic coefficients not exactly represented')
    # All individual maxima coincide: allpass everywhere, DC, Nyquist, or c=0.
    # peak is exactly a binary64 power of two for this frozen cohort.
    center=float(peak)
    gamma=(math.nextafter(center,0.),center,math.nextafter(center,math.inf))[index%3]
    return rows,gamma,'certified' if F(gamma)>peak else 'gain_limit_not_met','exact-aligned-peak'


def fixtures(per_cell):
    rng=random.Random(SEED);seen=set()
    for precision in PRECISIONS:
        for n in SIZES:
            for family in FAMILIES:
                for i in range(per_cell):
                    for attempt in range(100):
                        rows,gamma,oracle,source=generator(precision,n,family,i,rng)
                        request={'precision':precision,'rows':[r.hex_coefficients() for r in rows],
                                 'gamma':gamma.hex()}
                        digest=sha256(canonical(request)).hexdigest()
                        if digest not in seen:break
                    else:raise RuntimeError('unable to generate distinct fixture')
                    seen.add(digest)
                    yield f'{precision}/{n}/{family}/{i}',precision,n,family,rows,gamma,oracle,source,digest,i
        # Opposed binary scales; maximum order and representation boundaries.
        exponent=100 if precision=='float32' else 1000
        for index in range(3):
            values=[[2.**(-exponent),0.,0.,0.,0.],[2.**exponent,0.,0.,0.,0.]]
            values.extend(allpass(rng,precision) for _ in range(30))
            rows=tuple(Biquad.from_coefficients(v,precision=precision) for v in values)
            gamma=(math.nextafter(1.,0.),1.,math.nextafter(1.,2.))[index]
            request={'precision':precision,'rows':[r.hex_coefficients() for r in rows],'gamma':gamma.hex()}
            digest=sha256(canonical(request)).hexdigest()
            if digest in seen:raise RuntimeError('duplicate extreme fixture')
            seen.add(digest)
            yield f'{precision}/32/extreme-scale/{index}',precision,32,'extreme-scale',rows,gamma,('certified' if index==2 else 'gain_limit_not_met'),'exact-scale-product',digest,index


def audit(library,per_cell):
    started=time.monotonic()
    native={p:(NativeCascade(library,precision=p),NativeCascadeVerifier(library,precision=p)) for p in PRECISIONS}
    records=[];issues=[];crosschecks=0;mutations=0
    for key,precision,n,family,rows,gamma,oracle,source,digest,index in fixtures(per_cell):
        expected=oracle=='certified'
        record={'id':key,'precision':precision,'sections':n,'family':family,'input_sha256':digest,
                'oracle':oracle,'oracle_method':source,'methods':{},'mutations':0,'mutation_accepts':0}
        errors=[]
        # Sample each analytic family and small order with an independent symbolic
        # calculation; not all 32-section analytic cases need polynomial expansion.
        if n<=4 and index==0:
            symbolic=oracle_verdict([list(r.b)+list(r.a) for r in rows],gamma)
            crosschecks+=1
            if symbolic!=oracle:errors.append('analytic/symbolic-oracle-mismatch')
        try:
            p=certify_hybrid_cascade(rows,gamma,precision=precision,max_depth=MAX_DEPTH,
                   max_nodes=MAX_NODES,max_sturm_steps=MAX_STURM_STEPS)
            raw=canonical(p);wire=encode_compact_certificate(raw)
            good=verify_hybrid_cascade(p,rows,gamma,precision=precision)
            rejected=verify_hybrid_rejection(p,rows,gamma,precision=precision)
            json_ok=verify_serialized_certificate(raw,rows,gamma,precision=precision)
            compact_ok=verify_compact_certificate(wire,rows,gamma,precision=precision)
            status=p['status'];pass_claim=status=='certified'
            if not (good==json_ok==compact_ok==pass_claim and p['certified'] is pass_claim):
                errors.append('hybrid-consumer-disagreement')
            if status not in ('certified','unknown','condition_failed','denominator_not_schur'):
                errors.append('invalid-hybrid-status')
            if status!='unknown' and (pass_claim!=expected or rejected!= (not expected)):
                errors.append('hybrid-oracle-or-rejection-disagreement')
            if oracle=='denominator_not_schur' and status not in ('unknown','denominator_not_schur'):
                errors.append('hybrid-original-stability-disagreement')
            record['methods']['hybrid']={'status':status,'verified':good,'rejection_verified':rejected,
                 'proof_kind':(p.get('proof') or {}).get('kind'),'proof_sha256':sha256(raw).hexdigest()}
            if pass_claim:
                # Valid checksums do not authenticate a mathematical certificate.
                for key2,val in [('strict',False),('input_digest','0'*64),
                                 ('max_gain_hex',math.nextafter(gamma,0.).hex()),
                                 ('precision','float64' if precision=='float32' else 'float32')]:
                    q=deepcopy(p);q[key2]=val;bad=canonical(q)
                    for accepted in (verify_serialized_certificate(bad,rows,gamma,precision=precision),
                         verify_compact_certificate(encode_compact_certificate(bad),rows,gamma,precision=precision)):
                        record['mutations']+=1;record['mutation_accepts']+=int(accepted)
                for packet in (wire[:-1],wire+b'\x00',wire[:8]+b'\xff'+wire[9:],
                               wire[:-1]+bytes([wire[-1]^1])):
                    accepted=verify_compact_certificate(packet,rows,gamma,precision=precision)
                    record['mutations']+=1;record['mutation_accepts']+=int(accepted)
        except Exception as exc:
            errors.append('hybrid:'+type(exc).__name__+':'+str(exc)[:120])
        try:
            producer,consumer=native[precision]
            raw=producer.certify_bytes(rows,gamma,max_depth=MAX_DEPTH,max_nodes=MAX_NODES)
            p=parse_certificate_json(raw)
            good=consumer.verify(p,rows,gamma)
            python_ok=verify_cascade(p,rows,gamma)
            status=p['status'];pass_claim=status=='certified'
            if good!=pass_claim or python_ok!=pass_claim or p['certified'] is not pass_claim:
                errors.append('native-consumer-disagreement')
            if status not in ('certified','unknown','condition_failed','denominator_not_schur'):
                errors.append('invalid-native-status')
            if status!='unknown' and pass_claim!=expected:errors.append('native-oracle-disagreement')
            if oracle=='denominator_not_schur' and status not in ('unknown','denominator_not_schur'):
                errors.append('native-original-stability-disagreement')
            record['methods']['native']={'status':status,'verified':good,'python_verified':python_ok,
                                         'proof_sha256':sha256(raw).hexdigest()}
            if pass_claim:
                for field,value in [('nodes',p['nodes']+1),('max_depth',p['max_depth']+1),
                                    ('degree',(p['degree']+1)%65)]:
                    q=deepcopy(p);q[field]=value
                    for accepted in (consumer.verify(q,rows,gamma),verify_cascade(q,rows,gamma)):
                        record['mutations']+=1;record['mutation_accepts']+=int(accepted)
        except Exception as exc:
            errors.append('native:'+type(exc).__name__+':'+str(exc)[:120])
        if record['mutation_accepts']:errors.append('altered-proof-approved')
        record['errors']=errors
        if errors:
            issues.append({'id':record['id'],'errors':errors,'rows':[r.hex_coefficients() for r in rows],
                           'gamma':gamma.hex(),'precision':precision})
        mutations+=record['mutations'];records.append(record)
    counts={m:dict(Counter(r['methods'].get(m,{}).get('status','error') for r in records))
            for m in ('hybrid','native')}
    summary={'schema':'dexted-dsp/extended-sos-transport-audit/v1','source_sha':subprocess.check_output(
             ['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
             'seed':SEED,'per_cell':per_cell,'cases':len(records),'unique_inputs':len({r['input_sha256'] for r in records}),
             'methods':counts,'oracle_counts':dict(Counter(r['oracle'] for r in records)),
             'symbolic_crosschecks':crosschecks,'mutations':mutations,
             'mutation_accepts':sum(r['mutation_accepts'] for r in records),'anomaly_count':len(issues),
             'cases_by_size':dict(Counter(str(r['sections']) for r in records)),
             'case_ledger_sha256':sha256(canonical(records)).hexdigest(),
             'driver_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
             'oracle_sha256':sha256((ROOT/'dev/tools/validation/sympy_oracle_audit.py').read_bytes()).hexdigest(),
             'native_library_sha256':sha256(Path(library).read_bytes()).hexdigest(),
             'host':platform.platform(),'python':sys.version,'sympy':sympy.__version__,
             'runtime_seconds':time.monotonic()-started,'anomalies':issues,
             'scope':'Synthetic analytic and mixed <=4 non-allpass core cases, 1..32 represented sections, distinct input digests. UNKNOWN is not correctness approval. No field, external audit, RSS or long soak claim.'}
    return summary,records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('library',type=Path)
    p.add_argument('--per-cell',type=int,default=8)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.per_cell<=128:p.error('--per-cell 1..128')
    if a.output.exists():p.error('output must be new')
    s,rows=audit(a.library.resolve(strict=True),a.per_cell)
    with a.output.open('x',encoding='utf-8') as f:
        json.dump({**s,'results':rows},f,indent=2);f.write('\n')
    for i in range(0,len(rows),16):
        print('F04_CASES_JSON='+json.dumps(rows[i:i+16],separators=(',',':')))
    print('F04_SUMMARY_JSON='+json.dumps(s,separators=(',',':')))
    raise SystemExit(int(bool(s['anomaly_count'] or s['mutation_accepts'])))
