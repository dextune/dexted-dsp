"""Compare two v1 proof consumer revisions on the pinned adoption workloads."""
from __future__ import annotations

import argparse
import cProfile
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import pstats
import random
import subprocess
import sys
import tempfile
from time import perf_counter_ns

from dexted_dsp import Biquad, __version__, check_sos, verify_cascade

ROOT = Path(__file__).resolve().parents[3]
ORACLE = ROOT/'validation/runs/adoption/20261203-024323-portable-proof/trials.json'
REPEATS = 3
BLOCKS = 4


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def fixture_cases(autoeq):
    import numpy as np
    from adoption_gate import analytic_cases
    from deployment_replacement import public_cases

    frozen = {row['id']: row for row in json.loads(ORACLE.read_text())['cases']}
    scenarios = []
    for group, items in (('analytic', analytic_cases()), ('public', public_cases(autoeq))):
        for item, sections in items:
            old = frozen[item['id']]
            coefficients = np.array([(*s.b, *s.a) for s in sections], dtype='<f8')
            assert sha256(coefficients.tobytes()).hexdigest() == old['coefficient_sha256'], item['id']
            scenarios.append(dict(id=item['id'], group=group, cap=item['cap'], split=old['split'],
                                  expected=old['expected'], frozen_decision=old['methods']['legacy']['decision'],
                                  coefficients=[s.coefficients for s in sections]))
    assert len(scenarios) == len(frozen) == 136
    return scenarios


def receipt(result):
    return dict(verified=result.verified, math=result.math_status, proof=result.proof_status,
                execution=result.execution_status, input_sha256=result.input_digest,
                certificate_sha256=sha256(encode(result.proof)).hexdigest())


def worker(fixtures, output, seed, profile):
    cases = json.loads(fixtures.read_bytes())
    workloads = [
        (case, tuple(Biquad.from_coefficients(row) for row in case['coefficients']))
        for case in cases
    ]
    warm = [check_sos(rows, case['cap']) for case, rows in workloads]
    results = [dict(id=c['id'], group=c['group'], split=c['split'], expected=c['expected'],
                    frozen_decision=c['frozen_decision'], cap=c['cap'], outcome=receipt(result),
                    gate_ns=[], verifier_ns=[]) for (c, _), result in zip(workloads, warm)]
    rng = random.Random(seed)
    for _ in range(REPEATS):
        for i in rng.sample(range(len(workloads)), len(workloads)):
            case, rows = workloads[i]
            began = perf_counter_ns()
            result = check_sos(rows, case['cap'])
            results[i]['gate_ns'].append(perf_counter_ns()-began)
            assert receipt(result) == results[i]['outcome'], case['id']
            if warm[i].verified:
                began = perf_counter_ns()
                accepted = verify_cascade(warm[i].proof, rows, case['cap'])
                results[i]['verifier_ns'].append(perf_counter_ns()-began)
                assert accepted, case['id']
    if profile:
        approved = [(result.proof, rows, case['cap']) for (case, rows), result in zip(workloads, warm)
                    if result.verified and case['group'] == 'public']
        profiler = cProfile.Profile()
        with profiler:
            for _ in range(20):
                for proof, rows, cap in approved:
                    assert verify_cascade(proof, rows, cap)
        pstats.Stats(profiler).strip_dirs().sort_stats('cumulative').print_stats(18)
    output.write_bytes(encode(dict(version=__version__, cases=results))+b'\n')


def percentiles(ns):
    ordered = sorted(ns)
    result = {}
    for label, q in (('p50_ms', .5), ('p95_ms', .95)):
        i = (len(ordered)-1)*q
        j = int(i)
        right = ordered[min(j+1,len(ordered)-1)]
        result[label] = round((ordered[j]+(right-ordered[j])*(i-j))/1e6,6)
    return result


def comparison(blocks):
    reference = blocks['baseline'][0]['cases']
    for series in blocks.values():
        for attempt in series:
            for frozen, row in zip(reference, attempt['cases'], strict=True):
                assert (row['id'], row['outcome']) == (frozen['id'], frozen['outcome']), row['id']
                assert row['outcome']['verified'] == (row['frozen_decision']=='approve'), row['id']
    print('Matched all 136 decisions, proof states and canonical certificate hashes', flush=True)
    summary = {}
    for name, series in blocks.items():
        rows = [row for block in series for row in block['cases']]
        groups = {}
        for group in ('public','analytic','holdout'):
            accepted = [row for row in rows if row['outcome']['verified']
                        and (row['group']==group or (group=='holdout' and row['split']=='holdout'))]
            groups[group] = {phase:percentiles([ns for row in accepted for ns in row[phase]])
                             for phase in ('gate_ns','verifier_ns')}
        groups['full_sweep_ms'] = round(sum(sum(r['gate_ns']) for r in rows)/len(series)/REPEATS/1e6,6)
        summary[name] = groups
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--candidate', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--worker-fixtures', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--seed', type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument('--profile', action='store_true', help='profile a separate untimed verification pass')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output must not exist')
    if args.worker_fixtures:
        worker(args.worker_fixtures, args.output, args.seed, args.profile)
        return
    if not args.baseline or not args.autoeq:
        parser.error('provide baseline checkout and pinned AutoEq checkout')
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    data = encode(fixture_cases(args.autoeq))
    blocks = dict(baseline=[], candidate=[])
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        fixtures = temp/'fixture.json'
        fixtures.write_bytes(data)
        for block in range(BLOCKS):
            for name in (('baseline','candidate') if block%2==0 else ('candidate','baseline')):
                checkout = args.baseline if name=='baseline' else args.candidate
                out = temp/f'{name}-{block}.json'
                command = [sys.executable,str(Path(__file__).resolve()),'--worker-fixtures',str(fixtures),
                           '--seed',str(6205+block),'--output',str(out)]
                if args.profile and block == 0:
                    command.append('--profile')
                env = {**os.environ,'PYTHONPATH':str(checkout.resolve()/'src/python'),
                       'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
                subprocess.run(command, check=True, env=env, timeout=90)
                trial = json.loads(out.read_bytes())
                blocks[name].append(trial)
                print(f'{name} block {block+1}/{BLOCKS} {trial["version"]}',flush=True)
    summary = comparison(blocks)
    evidence = dict(environment=dict(python=platform.python_version(),platform=platform.platform(), cpu=cpu,
                                     repeats=REPEATS,paired_blocks=BLOCKS,fixture_sha256=sha256(data).hexdigest()),
                    summary=summary,blocks=blocks)
    args.output.write_bytes(encode(evidence)+b'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
