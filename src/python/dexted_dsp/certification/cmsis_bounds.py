"""Construct candidate scalar DF1 witnesses for the independent checker."""
from fractions import Fraction

from dexted_dsp.certification.headroom import _pole_radius_upper
from dexted_dsp.certification.verify_cmsis_bounds import (
    SCHEMA, _PREFIX_LENGTHS, CmsisBoundsBudgetError, check_cmsis_bounds,
)


def prove_cmsis_bounds(rows, shift, policy):
    profile = policy.profile
    divisor = 1 << (profile.fractional_bits - shift)
    disks = []
    for row in rows:
        _, _, _, f1, f2 = profile.taps(row)
        raw = _pole_radius_upper(Fraction(-f1, divisor), Fraction(-f2, divisor))
        # A small outward rational expansion ensures strict scaled Jury and
        # stays inside the independently checked unit disk.
        radius = (1 + raw) / 2
        disks.append(f'{radius.numerator}/{radius.denominator}')

    status, bounds = 'resource_limited', ()
    for count in _PREFIX_LENGTHS:
        proof = {'schema': SCHEMA, 'prefix_samples': count, 'pole_radii': disks}
        try:
            status, bounds = check_cmsis_bounds(proof, rows, shift, policy)
        except CmsisBoundsBudgetError:
            return 'resource_limited', None, ()
        if status == 'certified':
            return status, proof, bounds
    return status, None, bounds
