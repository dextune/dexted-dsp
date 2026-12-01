#!/usr/bin/env python3
"""Review the frozen ac11e6 transport archive without collecting new timings.

This is a separate internal saved-data audit, not an external reproduction.
All mutation archives are temporary copies; the original evidence is read only.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import copy
from datetime import datetime, timezone
from fractions import Fraction
import gzip
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[3]
SOURCE = 'ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1'
FIXTURE = 'benchmarks/suites/fixtures/hybrid_pilot_v1.json'
FIXTURE_SHA = '500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3'
METHODS = ('json', 'compact-zlib-6')
MAX_ARCHIVE_BYTES = 50_000_000

def load_pinned_verifiers(source_root):
    package = source_root / 'src/dexted_dsp'
    if not package.is_dir():
        raise ValueError('use --source-root with the original pre-migration source checkout')
    sys.path.insert(0, str(source_root/'src'))

    import dexted_dsp
    from dexted_dsp import compact, verify_hybrid
    for module in (dexted_dsp, compact, verify_hybrid):
        require(Path(module.__file__).resolve().is_relative_to(package.resolve()),
                'pinned verifier imported from outside the requested source checkout')

    # Keep this review bound to the separately imported original checkers.
    return (dexted_dsp.Biquad, dexted_dsp.verify_serialized_certificate,
            compact.encode_compact_certificate, compact.decode_compact_certificate,
            verify_hybrid.verify_hybrid_rejection)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_archive(path):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rb') as stream:
        raw = stream.read(MAX_ARCHIVE_BYTES+1)
    require(len(raw) <= MAX_ARCHIVE_BYTES, 'saved archive exceeds review size bound')
    return json.loads(raw), raw


def quantile_ns(values, q):
    """Independent exact rank interpolation; conversion to ms is for display."""
    values = sorted(values)
    position = (len(values)-1)*q
    lower = position.numerator//position.denominator
    fraction = position-lower
    return values[lower]+fraction*(values[min(lower+1, len(values)-1)]-values[lower])


def groups(records):
    result = {}
    for status in sorted({record['status'] for record in records}):
        subset = [record for record in records if record['status'] == status]
        totals = {method: sum(record['summary'][method]['wire_bytes'] for record in subset)
                  for method in METHODS}
        result[status] = {'cases': len(subset), 'byte_coverage_complete': True,
                          'aggregate_wire_bytes': totals,
                          'byte_reduction': 1-totals[METHODS[1]]/totals[METHODS[0]]}
    return result


def independent_frame(wire, original):
    """Check the retained frame independently from the public decoder."""
    header = struct.Struct('>8sBBHII32s')
    require(header.size < len(wire) <= 4_194_304+65_536, 'frame size')
    magic, version, codec, flags, raw_size, body_size, checksum = header.unpack_from(wire)
    require((magic, version, codec, flags) == (b'DXTCERT\x00', 1, 1, 0), 'frame header')
    require(raw_size == len(original) and 1 <= raw_size <= 4_194_304, 'raw byte count')
    require(body_size == len(wire)-header.size, 'compressed byte count')
    decoder = zlib.decompressobj()
    decoded = decoder.decompress(wire[header.size:], raw_size+1)
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            'compressed stream completeness')
    require(decoded == original and checksum == sha256(original).digest(), 'frame payload identity')
    require(decode_compact_certificate(wire) == decoded, 'public decoder agreement')


def review(archive, summary_path, source_root):
    global Biquad, verify_serialized_certificate, encode_compact_certificate
    global decode_compact_certificate, verify_hybrid_rejection
    (Biquad, verify_serialized_certificate, encode_compact_certificate,
     decode_compact_certificate, verify_hybrid_rejection) = load_pinned_verifiers(source_root)
    before = {'archive': digest(archive), 'summary': digest(summary_path)}
    report, raw = load_archive(archive)
    fixture_raw = (ROOT/FIXTURE).read_bytes()
    require(sha256(fixture_raw).hexdigest() == FIXTURE_SHA, 'frozen fixture hash')
    fixture = json.loads(fixture_raw)['cases']
    require(report['source_sha'] == SOURCE and report['working_tree_dirty'] is False,
            'measured source identity/clean state')
    require(report['schema'] == 'dexted-dsp/proof-transport-pilot/v1'
            and report['status'] == 'passed' and report['errors'] == [], 'archive outcome')
    require(report['fixture_sha256'] == FIXTURE_SHA and report['trials'] == 30, 'frozen protocol')
    require(len(fixture) == len(report['results']) == 37, 'complete population')
    tree = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', SOURCE,
                                    '--', 'src/dexted_dsp'], cwd=ROOT, text=True).splitlines()
    source_paths = {path for path in tree if path.endswith('.py')} | {
        'benchmarks/suites/run_proof_transport_v1.py', 'benchmarks/suites/run_hybrid_v1.py',
        'benchmarks/mathematics/PROOF_TRANSPORT_PROTOCOL.md'}
    require(set(report['source_sha256']) == source_paths, 'complete source manifest')
    for path in sorted(source_paths):
        blob = subprocess.check_output(['git', 'show', SOURCE+':'+path], cwd=ROOT)
        require(sha256(blob).hexdigest() == report['source_sha256'][path] == digest(source_root/path),
                'Git/blob/local source mismatch: '+path)
    counts, sample_count, first_count, warmup_count = Counter(), 0, 0, 0
    totals = dict.fromkeys(METHODS, 0)
    per_case = []
    for frozen, record in zip(fixture, report['results']):
        require(record['id'] == frozen['id'], 'case membership/order')
        precision = frozen['precision']
        gamma = float.fromhex(frozen['max_gain_hex'])
        rows = tuple(Biquad.from_coefficients([float.fromhex(v) for v in row], precision=precision)
                     for row in frozen['sections_hex'])
        expected = record['status'] == 'certified'
        require(record['status'] == frozen['expected'], 'frozen oracle outcome')
        for key in ('precision', 'family', 'split'):
            require(record[key] == frozen[key], 'case metadata: '+key)
        require(record['sections'] == len(rows) and record['oracle'] == frozen['expected'], 'case claim')
        proof = record['proof']
        identity = {'precision': precision, 'sections_hex': frozen['sections_hex'],
                    'model': 'fixed-real-lti-sos'}
        require(proof['sections_hex'] == frozen['sections_hex']
                and proof['max_gain_hex'] == gamma.hex() and proof['precision'] == precision
                and proof['input_digest'] == sha256(canonical(identity)).hexdigest()
                and proof['certified'] is expected and proof['status'] == record['status'], 'proof binding')
        original = canonical(proof)
        compact = base64.b64decode(record['compact_wire_base64'], validate=True)
        independent_frame(compact, original)
        require(verify_serialized_certificate(original, rows, gamma, precision=precision) is expected,
                'strict PASS consumer')
        if not expected:
            require(verify_hybrid_rejection(proof, rows, gamma, precision=precision), 'negative witness')
        counts[record['status']] += 1
        for field in ('first', 'warmups', 'samples', 'summary'):
            require(set(record[field]) == set(METHODS), 'method coverage: '+field)
        for method in METHODS:
            wire = original if method == 'json' else compact
            timed = record['samples'][method]
            require(len(timed) == 30 and [sample['trial'] for sample in timed] == list(range(30)),
                    'raw trial coverage')
            require(all(type(sample['trial']) is int for sample in timed), 'trial ID type')
            require(len(record['warmups'][method]) == 5, 'warmup count')
            observations = [record['first'][method], *record['warmups'][method], *timed]
            for sample in observations:
                require(sample['execution'] == 'completed' and sample['approved'] is expected,
                        'observation result')
                require(type(sample['elapsed_ns']) is int and sample['elapsed_ns'] > 0, 'elapsed value')
                require(sample['wire_bytes'] == len(wire) and sample['json_bytes'] == len(original)
                        and sample['wire_sha256'] == sha256(wire).hexdigest()
                        and sample['json_sha256'] == sha256(original).hexdigest(), 'observation bytes/hash')
            saved = record['summary'][method]
            require(saved['completed'] == 30 and saved['errors'] == 0
                    and saved['wire_bytes'] == len(wire), 'method summary counts')
            for name, q in (('p50_ms', Fraction(1, 2)), ('p95_ms', Fraction(19, 20)),
                            ('p99_ms', Fraction(99, 100))):
                exact = float(quantile_ns([sample['elapsed_ns'] for sample in timed], q)/1_000_000)
                # The producer first converts each ns observation to float ms.
                # This tolerance is only for that display arithmetic, not proof validity.
                require(math.isclose(saved[name], exact, rel_tol=2e-15, abs_tol=1e-12),
                        'quantile differs from exact interpolation: '+name)
            totals[method] += len(wire)
            sample_count += 30
            first_count += 1
            warmup_count += 5
        require(record['byte_reduction'] == 1-len(compact)/len(original), 'case byte reduction')
        plain, packed = (record['summary'][method] for method in METHODS)
        per_case.append({'id': record['id'], 'status': record['status'],
                         'json_bytes': len(original), 'compact_bytes': len(compact),
                         'byte_reduction': record['byte_reduction'],
                         'json_p50_ms': plain['p50_ms'], 'compact_p50_ms': packed['p50_ms'],
                         'compact_over_json_p50': packed['p50_ms']/plain['p50_ms'],
                         'compact_slower_p50': packed['p50_ms'] > plain['p50_ms'],
                         'compact_slower_p95': packed['p95_ms'] > plain['p95_ms'],
                         'compact_slower_p99': packed['p99_ms'] > plain['p99_ms']})
    require(sample_count == report['timed_observations'] == report['requested_timed_observations'] == 2220,
            'aggregate observation count')
    require(report['case_count'] == 37 and report['method_count'] == 2, 'aggregate membership')
    expected_counts = {status: counts[status] for status in
                       ('certified', 'condition_failed', 'denominator_not_schur', 'unknown', 'error')}
    require(report['status_counts'] == expected_counts and report['status_byte_groups'] == groups(report['results']),
            'status population/byte groups')
    require(report['aggregate_wire_bytes'] == totals and report['byte_coverage_complete'] is True,
            'aggregate byte coverage')
    reduction = 1-totals[METHODS[1]]/totals[METHODS[0]]
    require(report['aggregate_byte_reduction'] == reduction, 'aggregate byte metric')
    projected = {key: value for key, value in report.items() if key != 'results'}
    projected['results'] = [{key: value for key, value in record.items()
                             if key not in ('proof', 'first', 'warmups', 'samples', 'compact_wire_base64')}
                            for record in report['results']]
    require(json.loads(summary_path.read_bytes()) == projected, 'standalone summary differs')
    sys.path.insert(0, str(source_root/'benchmarks/suites'))
    spec = importlib.util.spec_from_file_location('frozen_transport_auditor', source_root/'benchmarks/suites/run_proof_transport_v1.py')
    auditor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(auditor)
    built_in = auditor.audit(archive)
    require(built_in['status'] == 'passed' and built_in['source_drift'] == [], 'project saved-data audit')
    mutations = mutation_checks(report, auditor)
    after = {'archive': digest(archive), 'summary': digest(summary_path)}
    require(before == after, 'original evidence changed during review')
    ratios = [item['compact_over_json_p50'] for item in per_case]
    return {'schema': 'dexted-dsp/proof-transport-crossreview/v1', 'status': 'passed',
            'review_kind': 'separate internal saved-data audit, not external or timing reproduction',
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'source_sha': SOURCE, 'source_files_checked_against_git_and_local': len(source_paths),
            'review_script_sha256': digest(Path(__file__)),
            'review_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'review_checkout_dirty_before_output': bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)),
            'argv': sys.argv, 'python': sys.version, 'platform': platform.platform(),
            'input_sha256_before': before, 'input_sha256_after': after,
            'raw_json_sha256': sha256(raw).hexdigest(), 'fixture_sha256': FIXTURE_SHA,
            'cases': 37, 'timed_observations_checked': sample_count, 'first_calls_checked': first_count,
            'warmups_checked': warmup_count, 'new_timing_observations': 0,
            'status_counts': expected_counts, 'aggregate_wire_bytes': totals,
            'aggregate_byte_reduction': reduction, 'seventy_percent_target_met': reduction >= .70,
            'status_byte_groups': groups(report['results']),
            'all_cases_compact_smaller': all(item['compact_bytes'] < item['json_bytes'] for item in per_case),
            'cases_meeting_seventy_percent_byte_reduction': sum(item['byte_reduction'] >= .70 for item in per_case),
            'compact_slower_case_counts': {q: sum(item['compact_slower_'+q] for item in per_case)
                                           for q in ('p50', 'p95', 'p99')},
            'p50_compact_over_json_range': [min(ratios), max(ratios)],
            'quantile_recomputation_tolerance_ms': {'relative': 2e-15, 'absolute': 1e-12},
            'project_auditor_result': built_in, 'mutation_results': mutations, 'cases_checked': per_case,
            'limitations': ['No timing rerun or independent hardware measurement.',
                           'No UNKNOWN case occurs in this measured corpus.',
                           'Timed rejection rows check nonapproval; witness revalidation is outside their measured boundary.',
                           'Metadata/hash checks and these finite mutations are not external attestation.',
                           'No mathematical score or release gate is awarded by this internal review.']}


def reseal(report, index):
    """Preserve transport/summary consistency so a forged proof reaches its checker."""
    record = report['results'][index]
    raw = canonical(record['proof'])
    compact = encode_compact_certificate(raw, compression_level=6)
    record['compact_wire_base64'] = base64.b64encode(compact).decode('ascii')
    for method in METHODS:
        wire = raw if method == 'json' else compact
        for sample in [record['first'][method], *record['warmups'][method], *record['samples'][method]]:
            sample.update(wire_bytes=len(wire), json_bytes=len(raw), wire_sha256=sha256(wire).hexdigest(),
                          json_sha256=sha256(raw).hexdigest())
        record['summary'][method]['wire_bytes'] = len(wire)
    record['byte_reduction'] = 1-len(compact)/len(raw)
    totals = {method: sum(r['summary'][method]['wire_bytes'] for r in report['results']) for method in METHODS}
    report['aggregate_wire_bytes'] = totals
    report['aggregate_byte_reduction'] = 1-totals[METHODS[1]]/totals[METHODS[0]]
    report['status_byte_groups'] = groups(report['results'])


def mutation_checks(report, auditor):
    checks = []
    positive = next(i for i, r in enumerate(report['results'])
                    if r['status'] == 'certified' and r['proof']['proof']['kind'] == 'quadratic')
    negative = next(i for i, r in enumerate(report['results']) if r['id'] == 'tangent-equality')
    names = ('empty_source_hashes', 'false_source_hash', 'false_source_revision', 'dropped_sample',
             'dropped_warmup', 'resealed_forged_pass_witness', 'resealed_forged_rejection_witness',
             'resealed_wrong_input_digest', 'false_approval', 'zero_elapsed', 'corrupt_quantile',
             'corrupt_aggregate')
    with tempfile.TemporaryDirectory(prefix='dexted-transport-review-') as temporary:
        for name in names:
            changed = copy.deepcopy(report)
            if name == 'empty_source_hashes':
                changed['source_sha256'] = {}
            elif name == 'false_source_hash':
                changed['source_sha256']['src/dexted_dsp/compact.py'] = '0'*64
            elif name == 'false_source_revision':
                changed['source_sha'] = '712ec90dbb44acfda116c9c209e784963b21adbc'
            elif name == 'dropped_sample':
                changed['results'][0]['samples']['json'].pop()
            elif name == 'dropped_warmup':
                changed['results'][0]['warmups']['json'].pop()
            elif name == 'resealed_forged_pass_witness':
                changed['results'][positive]['proof']['proof']['endpoint_signs'][0] = -1
                reseal(changed, positive)
            elif name == 'resealed_forged_rejection_witness':
                changed['results'][negative]['proof']['proof']['roots_open_interval'] += 1
                reseal(changed, negative)
            elif name == 'resealed_wrong_input_digest':
                changed['results'][positive]['proof']['input_digest'] = '0'*64
                reseal(changed, positive)
            elif name == 'false_approval':
                changed['results'][negative]['samples']['compact-zlib-6'][0]['approved'] = True
            elif name == 'zero_elapsed':
                changed['results'][0]['samples']['json'][0]['elapsed_ns'] = 0
            elif name == 'corrupt_quantile':
                changed['results'][0]['summary']['json']['p50_ms'] += .1
            elif name == 'corrupt_aggregate':
                changed['aggregate_wire_bytes']['compact-zlib-6'] += 1
            path = Path(temporary)/(name+'.json')
            path.write_bytes(canonical(changed))
            try:
                auditor.audit(path)
            except ValueError as exc:
                checks.append({'mutation': name, 'rejected': True, 'reason': str(exc)})
            else:
                raise ValueError('mutated archive accepted: '+name)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True,
                        help='separate checkout of the original measured ac11e6 revision')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('review output must be new; existing evidence is immutable')
    result = review(args.archive.resolve(), args.summary.resolve(), args.source_root.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({key: result[key] for key in ('status', 'cases', 'timed_observations_checked',
        'aggregate_wire_bytes', 'aggregate_byte_reduction', 'seventy_percent_target_met',
        'compact_slower_case_counts', 'p50_compact_over_json_range')}, indent=2))


if __name__ == '__main__':
    main()
