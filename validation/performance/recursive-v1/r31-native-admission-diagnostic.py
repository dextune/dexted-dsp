"""Observe call/return admission on frozen workloads, without timing or patches."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/784914aa7981/dexted-dsp-r31-restored')
SOURCE_SHA = '0a81047cb509ceec88d1474ac4e737cfb04766114133548a828f832559090cb8'
TEST_SHA = 'e0ff6532e3b89878fc31d4bd1101b3e42f9b72711fd6366429101870895cd7ad'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def child(cohort):
    source = SOURCE/'src/dexted_dsp/experimental/matrix_tail.py'
    test = SOURCE/'tests/test_matrix_norm_bulk_squares.py'
    assert sha(source) == SOURCE_SHA and sha(test) == TEST_SHA
    report_name = 'r31-bulk-norm' if cohort == 'original' else 'r31-distinct-supplement'
    retained = json.loads((HERE/(report_name+'.json')).read_text())
    assert retained['passed'] and retained['inputs_unchanged']
    assert retained['sources_before']['candidate']['source_sha256'][
        'src/dexted_dsp/experimental/matrix_tail.py'] == SOURCE_SHA
    cpu = retained['cpu']
    if cpu is not None and hasattr(os, 'sched_setaffinity'):
        os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
    filename = 'benchmark_recursive_optimization.py' if cohort == 'original' else 'benchmark_recursive_supplement.py'
    driver_path = SOURCE/'tools'/filename
    assert sha(driver_path) == retained['driver_sha256']
    spec = importlib.util.spec_from_file_location('_r31_unchanged_driver', driver_path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    bench = driver if cohort == 'original' else driver.bench
    sys.path.insert(0, str(SOURCE/'src'))
    # Preserve the frozen worker's package import order. No numeric dependency
    # or candidate binding is replaced to observe admission.
    from dexted_dsp import Biquad
    from dexted_dsp.experimental import (bound_quotient_matrix_polynomial,
        verify_quotient_matrix_certificate, prepare_quotient_matrix, prepare_quotient_verifier)
    from dexted_dsp.hybrid import certify_hybrid_cascade
    from dexted_dsp.verify_hybrid import verify_hybrid_cascade, verify_hybrid_rejection
    import dexted_dsp.experimental.matrix_tail as tail
    matrices = bench.corpus()
    cases = ('dense3', 'zero', 'dense4') if cohort == 'original' else ('distinct-m4-d8',)
    functions = {'norm': tail._norm_upper, 'parts': tail._native_norm_parts,
                 'bulk': tail._native_norm_squares, 'gram': tail._integer_gram_2x2}
    codes = {function.__code__: name for name,function in functions.items()}
    observations = []
    assert sys.getprofile() is None
    initial_native = tail._NORM_INITIAL_DEPENDENCIES_NATIVE
    for case in cases:
        target_id = f'matrix/{case}/one-shot/8'
        matching = next(entry for entry in retained['records'] if entry['spec']['id'] == target_id)
        assert matching['spec']['mode'] == 'one-shot' and matching['spec']['batch_size'] == 8
        a, polynomials, degree = matrices[case]
        counts = {'norm_dimensions': {}, 'parts_attempted': 0, 'parts_accepted': 0,
                  'parts_returned_none': 0, 'bulk_called': 0, 'bulk_returned_pair': 0,
                  'bulk_returned_none': 0, 'bulk_other_return': 0, 'gram_called': 0}

        def observe(frame, event, arg):
            if event not in ('call', 'return'):
                return
            name = codes.get(frame.f_code)
            if name == 'norm' and event == 'call':
                dimension = str(len(frame.f_locals['matrix']))
                counts['norm_dimensions'][dimension] = counts['norm_dimensions'].get(dimension, 0) + 1
            elif name == 'gram' and event == 'call':
                counts['gram_called'] += 1
            elif name == 'parts':
                if event == 'call':
                    counts['parts_attempted'] += 1
                elif arg is None:
                    counts['parts_returned_none'] += 1
                else:
                    assert type(arg) is tuple
                    counts['parts_accepted'] += 1
            elif name == 'bulk':
                if event == 'call':
                    counts['bulk_called'] += 1
                elif arg is None:
                    counts['bulk_returned_none'] += 1
                elif type(arg) is tuple and len(arg) == 2:
                    counts['bulk_returned_pair'] += 1
                else:
                    counts['bulk_other_return'] += 1

        wires = []
        sys.setprofile(observe)
        try:
            # The same one-shot/8 input and canonical producer/consumer sequence
            # as the frozen batch body. No timer, warmup or repeated trial runs.
            for coefficients in polynomials[:8]:
                report = bound_quotient_matrix_polynomial(a, coefficients)
                wire = bench.canonical(report)
                report = json.loads(wire)
                assert verify_quotient_matrix_certificate(report, a, coefficients)
                wires.append(wire)
        finally:
            sys.setprofile(None)
        digests = [hashlib.sha256(wire.encode()).hexdigest() for wire in wires]
        original_first = next(item for item in matching['candidate'] if item['phase'] == 'first')
        assert digests == original_first['proof_sha256'], target_id
        assert counts['parts_attempted'] == counts['parts_accepted'] + counts['parts_returned_none']
        if cohort == 'original':
            assert len(polynomials[0][0]) == 2
            assert counts['parts_attempted'] == counts['bulk_called'] == 0
            assert counts['norm_dimensions'] == {'2': counts['gram_called']}
        else:
            assert len(polynomials[0][0]) == 4
            assert counts['norm_dimensions'] == {'4': 16}
            assert counts['parts_attempted'] == counts['parts_accepted'] == counts['bulk_called'] == counts['bulk_returned_pair'] == 16
            assert counts['parts_returned_none'] == counts['bulk_returned_none'] == counts['bulk_other_return'] == 0
        observations.append({'id': target_id, 'base_dimension': len(a),
            'coefficient_dimension': len(polynomials[0][0]), 'degree': degree,
            'counts': counts, 'proof_sha256': digests, 'matches_retained_first_proofs': True})
    assert initial_native is True and tail._NORM_INITIAL_DEPENDENCIES_NATIVE is True
    assert functions == {'norm': tail._norm_upper, 'parts': tail._native_norm_parts,
                         'bulk': tail._native_norm_squares, 'gram': tail._integer_gram_2x2}
    assert sha(source) == SOURCE_SHA and sha(test) == TEST_SHA
    print(json.dumps({'cohort': cohort, 'initial_dependencies_native': initial_native,
        'candidate_source_sha256': SOURCE_SHA, 'candidate_test_sha256': TEST_SHA,
        'driver_sha256': sha(driver_path), 'retained_report': report_name+'.json',
        'retained_report_sha256': sha(HERE/(report_name+'.json')), 'cpu': cpu,
        'observations': observations, 'timers_used': False,
        'production_bindings_replaced': False, 'source_unchanged': True}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--child', choices=('original', 'supplement'))
    args = parser.parse_args()
    if args.child:
        child(args.child)
        return
    children = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1',
               OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
    for cohort in ('original', 'supplement'):
        command = [sys.executable, str(Path(__file__).resolve()), '--child', cohort]
        result = subprocess.run(command, cwd=SOURCE, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        children.append({'argv': command, 'cwd': str(SOURCE), 'observed_exit_status': result.returncode,
                         'stdout': result.stdout, 'stderr': result.stderr,
                         'result': json.loads(result.stdout) if result.returncode == 0 else None})
    record = {'schema': 'dexted-dsp/r31-untimed-native-admission/v1',
              'recorded_at': datetime.now(timezone.utc).isoformat(),
              'script_sha256': sha(Path(__file__)), 'children': children,
              'new_performance_comparisons': 0, 'timers_used': False,
              'status': 'passed' if all(c['observed_exit_status'] == 0 for c in children) else 'failed'}
    path = HERE/'r31-native-admission-diagnostic.json'
    with path.open('x') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'output': str(path), 'status': record['status'], 'sha256': sha(path),
                      'observed_child_exit_statuses': [c['observed_exit_status'] for c in children]}, sort_keys=True))
    if record['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
