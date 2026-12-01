#!/usr/bin/env python3
"""Cross-check legacy Python/native proofs with native and Python rational consumers."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

from dexted_dsp import certify_cascade, parse_certificate_json, verify_cascade
from dexted_dsp.native import NativeCascade, NativeCascadeVerifier
from native_precision_audit import fixtures, symbolic_decision


def audit(library, count=128, seed=20261129, producer='python'):
    root = Path(__file__).resolve().parents[3]
    paths = ['src/cpp/include/dexted_dsp/verify.hpp', 'src/cpp/include/dexted_dsp/cascade.hpp',
             'src/cpp/include/dexted_dsp/biquad.hpp', 'src/cpp/include/dexted_dsp/c_api.h',
             'src/cpp/src/c_api.cpp', 'src/python/dexted_dsp/runtime/native.py',
             'src/python/dexted_dsp/filters/cascade.py', 'src/python/dexted_dsp/certification/verify.py',
             'dev/tools/validation/native_certificate_audit.py', 'dev/tools/validation/native_precision_audit.py']
    sources_before = {p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}
    library_before = hashlib.sha256(Path(library).read_bytes()).hexdigest()
    source_sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=root))
    results = []
    for precision in ('float32', 'float64'):
        verifier = NativeCascadeVerifier(library, precision=precision)
        native = NativeCascade(library, precision=precision) if producer == 'native' else None
        for case_id, rows, gamma in fixtures(precision, count, seed):
            oracle = symbolic_decision(rows, gamma)
            proof = (parse_certificate_json(native.certify_bytes(rows, gamma))
                     if native is not None else certify_cascade(rows, gamma))
            python_valid = verify_cascade(proof, rows, gamma)
            native_valid = verifier.verify(proof, rows, gamma)
            predicate = native.check(rows, gamma) if native is not None else None
            mismatch = (python_valid != proof['certified'] or native_valid != proof['certified']
                        or type(proof['certified']) is not bool
                        or proof['certified'] != (proof['status'] == 'certified')
                        or (native_valid and not oracle))
            if proof['status'] != 'unknown':
                mismatch |= (proof['certified'] != oracle)
            if proof['status'] not in ('certified', 'condition_failed', 'denominator_not_schur', 'unknown'):
                mismatch = True
            if predicate is not None:
                mismatch |= ((predicate == 'certified') != proof['certified']
                             or (predicate == 'unknown') != (proof['status'] == 'unknown'))
            mutations_checked = 0
            mutations_accepted = 0
            python_mutations_accepted = 0
            native_mutations_accepted = 0
            if proof['certified']:
                if not python_valid or not native_valid:
                    mismatch = True
                mutations = []
                missing = copy.deepcopy(proof)
                missing['cover'] = missing['cover'][:-1]
                mutations.append(missing)
                repeated = copy.deepcopy(proof)
                repeated['cover'] += repeated['cover'][:1]
                repeated['nodes'] = min(100000, max(repeated['nodes'], len(repeated['cover'])))
                mutations.append(repeated)
                wrong_degree = copy.deepcopy(proof)
                wrong_degree['degree'] = (wrong_degree['degree'] + 1) % 65
                mutations.append(wrong_degree)
                wrong_gamma = copy.deepcopy(proof)
                wrong_gamma['max_gain_hex'] = float(gamma*0.5).hex()
                mutations.append(wrong_gamma)
                wrong_scope = copy.deepcopy(proof)
                wrong_scope['scope'] = 'time-varying runtime-roundoff-safe'
                mutations.append(wrong_scope)
                for bad in mutations:
                    mutations_checked += 1
                    native_accepted = verifier.verify(bad, rows, gamma)
                    python_accepted = verify_cascade(bad, rows, gamma)
                    native_mutations_accepted += bool(native_accepted)
                    python_mutations_accepted += bool(python_accepted)
                    if native_accepted or python_accepted:
                        mutations_accepted += 1
                        mismatch = True
            results.append({'case_id': case_id, 'precision': precision,
                            'sections_hex': [r.hex_coefficients() for r in rows], 'gamma_hex': gamma.hex(),
                            'oracle_certified': oracle, 'producer_status': proof['status'], 'native_predicate': predicate,
                            'python_verifier': python_valid, 'native_verifier': native_valid,
                            'cover_leaves': len(proof.get('cover', [])),
                            'proof_sha256': hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest(),
                            'mutations_checked': mutations_checked, 'mutations_accepted': mutations_accepted,
                            'native_mutations_accepted': native_mutations_accepted,
                            'python_mutations_accepted': python_mutations_accepted,
                            'mismatch': bool(mismatch)})
    if sources_before != {p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}:
        raise RuntimeError('source files changed during the audit')
    if library_before != hashlib.sha256(Path(library).read_bytes()).hexdigest():
        raise RuntimeError('native library changed during the audit')
    return {'schema': 'dexted-dsp/native-certificate-audit/v2',
            'status': 'failed' if any(r['mismatch'] for r in results) else 'passed',
            'cases': len(results), 'mismatches': sum(r['mismatch'] for r in results),
            'proofs_verified_by_both': sum(r['native_verifier'] and r['python_verifier'] for r in results),
            'producer_unknown': sum(r['producer_status'] == 'unknown' for r in results),
            'mutations_checked': sum(r['mutations_checked'] for r in results),
            'mutations_accepted': sum(r['mutations_accepted'] for r in results),
            'native_mutations_accepted': sum(r['native_mutations_accepted'] for r in results),
            'python_mutations_accepted': sum(r['python_mutations_accepted'] for r in results),
            'mutation_consumer_executions': 2*sum(r['mutations_checked'] for r in results),
            'seed': seed, 'generated_cases_per_precision': count, 'producer': producer,
            'library_sha256': library_before,
            'source_sha256': sources_before,
            'source_sha': source_sha, 'working_tree_dirty': dirty,
            'python': sys.version, 'platform': platform.platform(),
            'scope': producer + ' producer; Python and native rational consumers; shared Boost trust base; finite synthetic corpus',
            'results': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--count', type=int, default=128)
    parser.add_argument('--seed', type=int, default=20261129)
    parser.add_argument('--producer', choices=('python', 'native'), default='python')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not 0 <= args.count <= 100000:
        parser.error('--count must be 0..100000')
    if args.output and args.output.exists():
        parser.error('--output must name a new file; prior validation evidence is immutable')
    report = audit(args.library.resolve(), args.count, args.seed, args.producer)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'results'}, indent=2))
    return int(report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
