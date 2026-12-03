"""Opt-in exact SOS engine: normalized Bernstein and primitive Sturm fallback.

Legacy cascade/v1 APIs and their budget behavior are unchanged. This module
produces cascade/v2 claims, including independently checkable rejections.
"""
from __future__ import annotations

from dexted_dsp.filters.cascade import (ResourceLimitError, to_bernstein_scaled, split_scaled,
                      validate_sections)
from dexted_dsp.filters.model import positive_gamma
from dexted_dsp.filters.biquad import integer_coefficients
from dexted_dsp.certification.prepared import (PreparedCascade, prepare_cascade, input_digest,
                       _validate_precision, _jury, factorized_upper, _square, _gap,
                       _factorized_upper_with_leaves, _gap_from_leaves)
from dexted_dsp.certification._exact_poly import (MAX_INTEGER_BITS, WorkBudget, primitive, sign,
                          evaluate, sturm_summary, joint_primitive)

SCHEMA = 'dexted-dsp/cascade/v2'
METHOD = 'prepared-integer-hybrid'
SCOPE = 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'


def _validate_limits(max_depth, max_nodes, max_sturm_steps, max_integer_bits):
    if type(max_depth) is not int or not 0 <= max_depth <= 128:
        raise ValueError('max_depth must be an integer in [0,128]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= 100_000:
        raise ValueError('max_nodes must be an integer in [1,100000]')
    WorkBudget(max_integer_bits, max_sturm_steps)


def _quadratic(p, budget):
    c, b, a = tuple(p)+(0,)*(3-len(p))
    minus = budget.add(budget.add(a, -b), c)
    plus = budget.add(budget.add(a, b), c)
    twice_a = budget.product(2, a)
    interior = a > 0 and -twice_a < b < twice_a
    vertex_sign = (sign(budget.add(budget.product(4, budget.product(a, c)),
                                   -budget.product(b, b))) if interior else None)
    proof = {'kind': 'quadratic', 'endpoint_signs': [sign(minus), sign(plus)],
             'interior_required': interior, 'vertex_gap_sign': vertex_sign}
    passed = minus > 0 and plus > 0 and (not interior or vertex_sign > 0)
    return ('certified' if passed else 'condition_failed'), proof


def _single_section(section, gamma, prepared, max_integer_bits):
    """Use the exact quadratic before factor bounds or product-tree construction."""
    budget = WorkBudget(max_integer_bits)
    if prepared is None:
        (b0, b1, b2, a1, a2), scale = integer_coefficients(section.coefficients)
        for value in (b0, b1, b2, a1, a2, scale):
            budget.check(value)
        numerator, denominator, _ = joint_primitive(
            _square(b0, b1, b2, budget), _square(scale, a1, a2, budget), budget)
    else:
        numerator, denominator = prepared.numerator, prepared.denominator
    p = _gap(numerator, denominator, gamma, budget)
    status, proof = _quadratic(p, budget)
    return {'status': status, 'proof': proof,
            'resources': {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                          'sturm_steps': 0, 'peak_integer_bits': budget.peak_bits},
            'reason': 'direct exact single-section quadratic'}, len(p)-1


def _bernstein(p, max_depth, max_nodes, budget, resources):
    stack = [(primitive(to_bernstein_scaled(list(p)), budget), 0, 0)]
    cover, nodes, seen_depth, incomplete = [], 0, 0, False
    while stack:
        if nodes >= max_nodes:
            incomplete = True
            break
        coeffs, index, depth = stack.pop()
        nodes += 1
        seen_depth = max(seen_depth, depth)
        resources.update(bernstein_nodes=nodes, bernstein_max_depth=seen_depth)
        if coeffs[0] <= 0 or coeffs[-1] <= 0:
            witness = index if coeffs[0] <= 0 else index+1
            return 'condition_failed', {'kind': 'dyadic_point', 'point_t': [witness, depth]}, nodes, seen_depth
        if min(coeffs) > 0:
            cover.append([index, depth])
            continue
        if depth >= max_depth:
            incomplete = True
            continue
        # Positive content removal prevents degree*depth scale accumulation.
        left, right = split_scaled(list(coeffs))
        stack.append((primitive(right, budget), 2*index+1, depth+1))
        stack.append((primitive(left, budget), 2*index, depth+1))
    if incomplete:
        return 'unknown', None, nodes, seen_depth
    return 'certified', {'kind': 'bernstein', 'cover': cover}, nodes, seen_depth


_MAX_POLYNOMIAL_DEGREE = 64


def prove_positive_hybrid(p, *, max_depth=12, max_nodes=255,
                          max_sturm_steps=100_000, max_integer_bits=MAX_INTEGER_BITS):
    """Prove strict positivity on [-1,1], or a point/root obstruction.

    A zero Sturm budget disables fallback. A zero depth still allows the
    initial Bernstein interval and exact quadratic path. Explicit v1 budgets
    are unaffected because callers opt into this new interface.
    """
    _validate_limits(max_depth, max_nodes, max_sturm_steps, max_integer_bits)
    if (not isinstance(p, (tuple, list)) or not 1 <= len(p) <= _MAX_POLYNOMIAL_DEGREE + 1
            or any(type(value) is not int for value in p)):
        raise ValueError('integer polynomial of degree at most 64 required')
    resources = {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                 'sturm_steps': 0, 'peak_integer_bits': 0}
    budget = WorkBudget(max_integer_bits)
    try:
        p = primitive(p, budget)
        if len(p) <= 3:
            status, proof = _quadratic(p, budget)
            resources['peak_integer_bits'] = budget.peak_bits
            return {'status': status, 'proof': proof, 'resources': resources,
                    'reason': 'exact quadratic positivity'}
        # Deal with endpoint zeros before root counts. Negative endpoints
        # also provide a smaller, cheaper rejection witness.
        for x, index in ((-1, 0), (1, 1)):
            if evaluate(p, x, budget) <= 0:
                resources['peak_integer_bits'] = budget.peak_bits
                return {'status': 'condition_failed',
                        'proof': {'kind': 'dyadic_point', 'point_t': [index, 0]},
                        'resources': resources, 'reason': 'nonpositive endpoint'}
        try:
            status, proof, nodes, depth = _bernstein(p, max_depth, max_nodes, budget, resources)
            resources.update(bernstein_nodes=nodes, bernstein_max_depth=depth)
        except ResourceLimitError:
            status, proof = 'unknown', None
        resources['peak_integer_bits'] = budget.peak_bits
        if status != 'unknown':
            return {'status': status, 'proof': proof, 'resources': resources,
                    'reason': 'normalized integer Bernstein subdivision'}
        if max_sturm_steps:
            sturm_budget = WorkBudget(max_integer_bits, max_sturm_steps)
            try:
                summary, _ = sturm_summary(p, _budget=sturm_budget)
            finally:
                resources['sturm_steps'] = sturm_budget.steps
                resources['peak_integer_bits'] = max(resources['peak_integer_bits'], sturm_budget.peak_bits)
            passed = summary['roots_open_interval'] == 0 and summary['sign_at_zero'] > 0
            return {'status': 'certified' if passed else 'condition_failed',
                    'proof': {'kind': 'sturm', **summary}, 'resources': resources,
                    'reason': 'exact distinct-root count and sign'}
    except (ResourceLimitError, MemoryError):
        resources['peak_integer_bits'] = max(resources['peak_integer_bits'], budget.peak_bits)
    return {'status': 'unknown', 'proof': None, 'resources': resources,
            'reason': 'depth/node/step/integer budget exhausted'}


def certify_hybrid_cascade(sections, max_gain=1.0, *, precision=None,
                            max_depth=12, max_nodes=255, max_sturm_steps=100_000,
                            max_integer_bits=MAX_INTEGER_BITS):
    """Create a v2 claim for caller-owned represented coefficients.

    Accepts a PreparedCascade for repeated thresholds. Verification remains
    mandatory: use verify_hybrid_cascade with separate expected inputs.
    This producer has arithmetic bounds but no hard wall-clock/RSS sandbox.
    """
    _validate_limits(max_depth, max_nodes, max_sturm_steps, max_integer_bits)
    gamma = positive_gamma(max_gain)
    prepared = sections if isinstance(sections, PreparedCascade) else None
    rows = prepared.sections if prepared is not None else validate_sections(sections)
    if precision is None:
        precision = prepared.precision if prepared is not None else 'float64'
    if prepared is None:
        _validate_precision(rows, precision)
    elif precision != prepared.precision:
        raise ValueError('precision does not match prepared input identity')
    jury = prepared.jury if prepared is not None else tuple(_jury(row) for row in rows)
    stable = all(value > 0 for row in jury for value in row)
    degree = None
    if not stable:
        i, j = next((i, j) for i, row in enumerate(jury) for j, value in enumerate(row) if value <= 0)
        result = {'status': 'denominator_not_schur',
                  'proof': {'kind': 'jury', 'section_index': i, 'condition_index': j,
                            'sign': sign(jury[i][j])},
                  'resources': {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                                'sturm_steps': 0, 'peak_integer_bits': 0},
                  'reason': 'an original denominator fails strict Jury stability'}
    else:
        try:
            if len(rows) == 1:
                result, degree = _single_section(rows[0], gamma, prepared, max_integer_bits)
            else:
                if prepared is None:
                    upper, factor_budget, leaves = _factorized_upper_with_leaves(
                        rows, max_integer_bits=max_integer_bits)
                else:
                    upper = prepared.squared_gain_upper
                    factor_budget = WorkBudget(max_integer_bits)
                gn, gd = gamma.as_integer_ratio()
                gn2, gd2 = factor_budget.product(gn, gn), factor_budget.product(gd, gd)
                factor_passed = (upper is not None
                                 and factor_budget.product(upper.numerator, gd2)
                                 < factor_budget.product(gn2, upper.denominator))
                if factor_passed:
                    # No expanded cascade polynomial is required for this proof.
                    result = {'status': 'certified', 'proof': {'kind': 'factorized'},
                              'resources': {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                                            'sturm_steps': 0, 'peak_integer_bits': factor_budget.peak_bits},
                              'reason': 'exact whole-interval factor upper bound'}
                else:
                    if prepared is None:
                        if leaves is None:
                            prepared = prepare_cascade(rows, precision=precision,
                                                       max_integer_bits=max_integer_bits)
                            p = prepared.gap_polynomial(gamma, max_integer_bits=max_integer_bits)
                        else:
                            p = _gap_from_leaves(rows, gamma, leaves,
                                                 max_integer_bits=max_integer_bits)
                    else:
                        p = prepared.gap_polynomial(gamma, max_integer_bits=max_integer_bits)
                    degree = len(p)-1
                    if degree > _MAX_POLYNOMIAL_DEGREE:
                        result = {'status': 'unknown', 'proof': None,
                                  'resources': {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                                                'sturm_steps': 0, 'peak_integer_bits': 0},
                                  'reason': 'expanded cascade exceeds hybrid polynomial degree budget'}
                    else:
                        result = prove_positive_hybrid(p, max_depth=max_depth, max_nodes=max_nodes,
                                                        max_sturm_steps=max_sturm_steps,
                                                        max_integer_bits=max_integer_bits)
        except (ResourceLimitError, MemoryError):
            result = {'status': 'unknown', 'proof': None,
                      'resources': {'bernstein_nodes': 0, 'bernstein_max_depth': 0,
                                    'sturm_steps': 0, 'peak_integer_bits': 0},
                      'reason': 'integer/work budget exhausted during polynomial preparation'}
    result.update(schema=SCHEMA, method=METHOD, strict=True,
                  certified=result['status'] == 'certified', denominator_stable=stable,
                  precision=precision, sections_hex=[row.hex_coefficients() for row in rows],
                  max_gain_hex=gamma.hex(),
                  input_digest=prepared.input_digest if prepared is not None else input_digest(rows, precision),
                  degree=degree, scope=SCOPE)
    return result
