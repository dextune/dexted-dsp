#!/usr/bin/env python3
"""Locked synthetic scalar deployment corpus with independent analytical/witness labels."""
from __future__ import annotations

import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, verify_cmsis_deployment
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.runtime.fixed_point import replay_scalar_df1

PER_COHORT = 125
MIN_DECISION_RATE = Fraction(99, 100)
MAX_UNKNOWN_RATE = Fraction(1, 100)
COHORTS = ('bounded_fir', 'bounded_recursive', 'transfer_rejected', 'register_witness')
FIXTURE_SHA256 = '369f7ebdf2c1c70bec5194282e02d61e12de2dce07cf3d079104ed0e6935f4bf'


def cases():
    for fmt, bits in [('q15', 15), ('q31', 31)]:
        for i in range(PER_COHORT):
            for cohort in COHORTS:
                if cohort == 'bounded_fir':
                    row = ((80 + i) / 1024, (i - 61) / 1024, -i / 2048, 0., 0.)
                    cascade = (row,) if i % 2 else (row, (.375, -.125, .03125, 0., 0.))
                elif cohort == 'bounded_recursive':
                    cascade = (((32 + i) / 512, -.03125, 0., -(i + 11) / 512, .125),)
                elif cohort == 'transfer_rejected':
                    cascade = (((640 + i) / 512, 0., 0., 0., 0.),)
                else:
                    gain = (450 + i % 48) / 512
                    radius = (275 + i) / 512
                    cascade = ((-gain * radius, gain, 0., -radius, 0.),)
                shift = 1 if cohort == 'transfer_rejected' else 0
                yield cohort, fmt, bits, i, cascade, shift


def represented(cascade, bits, shift):
    """Independently encode the pinned binary coefficient image."""
    scale = 1 << (bits - shift)
    rows = []
    for b0, b1, b2, a1, a2 in cascade:
        row = tuple(round(Fraction(x) * scale) for x in (b0, b1, b2, -a1, -a2))
        if bits == 15:
            row = (row[0], 0, *row[1:])
        rows.append(row)
    return tuple(rows)


def reference(cohort, rows, bits, shift, policy):
    scale = 1 << (bits - shift)
    full = 1 << bits
    if cohort == 'transfer_rejected':
        return 'fail' if abs(rows[0][0]) > scale else 'unresolved'
    if cohort == 'register_witness':
        # For these first-order all-pass-like filters, older positive inputs
        # add constructively, then a negative latest input flips the direct tap.
        trace = replay_scalar_df1(rows, shift, [full - 1] * 24 + [-full], policy)
        if trace.fault is None:
            return 'unresolved'
        position = trace.fault.position
        return 'fail' if position in ('output_register', 'int32_narrowing') or position.startswith('mac_') else 'unresolved'
    input_bound = Fraction(1)
    transfer_bound = Fraction(1)
    for stored in rows:
        b0, b1, b2, f1, f2 = stored if bits == 31 else (stored[0], *stored[2:])
        feed, feedback = abs(b0) + abs(b1) + abs(b2), abs(f1) + abs(f2)
        if feedback >= scale:
            return 'unresolved'
        transfer_bound *= Fraction(feed, scale - feedback)
        next_bound = (feed * input_bound + Fraction(scale, full)) / (scale - feedback)
        # Absolute partial sums are also bounded by the sum of all terms.
        if next_bound >= 1 or feed * input_bound + feedback * next_bound >= Fraction(1 << 63, full):
            return 'unresolved'
        input_bound = next_bound
    return 'pass' if transfer_bound < 1 else 'unresolved'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--expected-input-sha256', default=FIXTURE_SHA256)
    args = parser.parse_args(argv)
    fixtures = list(cases())
    digest = hashlib.sha256(canonical_json_bytes(fixtures)).hexdigest()
    if args.expected_input_sha256 and args.expected_input_sha256 != digest:
        raise SystemExit('locked CMSIS corpus digest mismatch')
    stats = defaultdict(lambda: dict(pass_count=0, fail_count=0, unknown=0,
                                     false_approvals=0, false_rejections=0, oracle_unresolved=0))
    for cohort, fmt, bits, _, cascade, shift in fixtures:
        policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', post_shift=shift)
        rows = represented(cascade, bits, shift)
        expected = reference(cohort, rows, bits, shift, policy)
        result = export_cmsis_c_header(cascade, fmt=fmt, deployment_policy=policy, optimize_stages=False)
        if result.raw_coefficients != rows:
            raise RuntimeError('exported coefficients differ from independent raw encoding')
        group = stats[f'{fmt}/{cohort}']
        if expected == 'unresolved':
            group['oracle_unresolved'] += 1
        if result.deployment_approved:
            group['pass_count'] += 1
            if expected == 'fail':
                group['false_approvals'] += 1
            if not verify_cmsis_deployment(result.deployment_bundle, policy).deployment_approved:
                raise RuntimeError('consumer did not reverify an approved fixture')
        elif result.verification_status in ('unknown', 'resource_limited'):
            group['unknown'] += 1
        else:
            group['fail_count'] += 1
            if expected == 'pass':
                group['false_rejections'] += 1
    verified = all(
        g['false_approvals'] == g['false_rejections'] == g['oracle_unresolved'] == 0
        and (g['pass_count'] + g['fail_count']) >= MIN_DECISION_RATE * PER_COHORT
        and g['unknown'] <= MAX_UNKNOWN_RATE * PER_COHORT for g in stats.values()
    )
    summary = {'status': 'passed' if verified else 'failed', 'fixtures': len(fixtures),
               'fixture_sha256': digest, 'per_cohort': PER_COHORT, 'minimum_decision_rate': '99/100',
               'maximum_unknown_rate': '1/100', 'cohorts': dict(stats)}
    report = json.dumps(summary, indent=2, sort_keys=True) + '\n'
    if args.output:
        args.output.write_text(report, encoding='ascii')
    print(report, end='')
    return 0 if verified else 1


if __name__ == '__main__':
    raise SystemExit(main())
