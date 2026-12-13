"""Exact dyadic quadratic-Bernstein product producer for 1..64 SOS sections.

Preserves cross-section frequency compensation across [-1, 1] without expanding
a high-degree product polynomial. Every claimed PASS must be independently
checked by `verify_partitioned_cascade`.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from math import gcd

from dexted_dsp.filters.biquad import integer_coefficients
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, positive_gamma

SCHEMA = 'dexted-dsp/cascade-partitioned/v1'
METHOD = 'dyadic-quadratic-bernstein-product'
SCOPE = 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'
MAX_PARTITIONED_SECTIONS = 64


def _input_digest(rows: tuple[Biquad, ...], precision: str) -> str:
    payload = {
        'model': 'fixed-real-lti-sos',
        'precision': precision,
        'sections_hex': [row.hex_coefficients() for row in rows],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def _validate_precision(rows: tuple[Biquad, ...], precision: str) -> None:
    if type(precision) is not str or precision not in ('float32', 'float64'):
        raise ValueError("precision must be 'float32' or 'float64'")
    if precision == 'float32':
        for row in rows:
            rounded = Biquad.from_coefficients(row.coefficients, precision='float32')
            if rounded.hex_coefficients() != row.hex_coefficients():
                raise ValueError('coefficients are not rounded to float32')


def _section_quadratics(section: Biquad) -> tuple[bool, tuple[int, int, int, int, int, int]]:
    (b0, b1, b2, a1, a2), scale = integer_coefficients(section.coefficients)
    stable = (scale - abs(a2) > 0) and (scale + a1 + a2 > 0) and (scale - a1 + a2 > 0)
    if not stable:
        return False, (0, 0, 0, 0, 0, 0)
    n0 = (b0 - b2) * (b0 - b2) + b1 * b1
    n1 = 2 * b1 * (b0 + b2)
    n2 = 4 * b0 * b2
    d0 = (scale - a2) * (scale - a2) + a1 * a1
    d1 = 2 * a1 * (scale + a2)
    d2 = 4 * scale * a2
    common = gcd(n0, n1, n2, d0, d1, d2)
    if common > 1:
        n0 //= common
        n1 //= common
        n2 //= common
        d0 //= common
        d1 //= common
        d2 //= common
    return True, (n0, n1, n2, d0, d1, d2)


def _violates_at_point(
    quads: list[tuple[int, int, int, int, int, int]],
    u: int,
    w: int,
    p_g2: int,
    q_g2: int,
) -> bool:
    w2 = w * w
    uw = u * w
    u2 = u * u
    prod_n = q_g2
    prod_d = p_g2
    for n0, n1, n2, d0, d1, d2 in quads:
        nv = n0 * w2 + n1 * uw + n2 * u2
        dv = d0 * w2 + d1 * uw + d2 * u2
        prod_n *= nv
        prod_d *= dv
    return prod_n >= prod_d


def certify_partitioned_cascade(
    sections,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
    max_depth: int = 48,
    max_nodes: int = 20_000,
    paired_ratios: bool = False,
) -> dict:
    """Certify 1..64 SOS sections using per-section quadratic Bernstein bounds on a dyadic cover."""
    if type(paired_ratios) is not bool:
        raise ValueError('paired_ratios must be boolean')
    method = 'dyadic-quadratic-bernstein-ratios' if paired_ratios else METHOD
    if type(max_depth) is not int or not 0 <= max_depth <= 128:
        raise ValueError('max_depth must be an integer in [0, 128]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= 100_000:
        raise ValueError('max_nodes must be an integer in [1, 100000]')
    rows = validate_sections(sections)
    if len(rows) > MAX_PARTITIONED_SECTIONS:
        raise ValueError(f'at most {MAX_PARTITIONED_SECTIONS} sections are supported')
    _validate_precision(rows, precision)
    gamma = positive_gamma(max_gain)
    sections_hex = [row.hex_coefficients() for row in rows]
    digest = _input_digest(rows, precision)

    quads: list[tuple[int, int, int, int, int, int]] = []
    for idx, row in enumerate(rows):
        stable, q = _section_quadratics(row)
        if not stable:
            return {
                'schema': SCHEMA,
                'method': method,
                'status': 'denominator_not_schur',
                'certified': False,
                'strict': True,
                'denominator_stable': False,
                'precision': precision,
                'section_count': len(rows),
                'failed_section': idx,
                'max_gain_hex': gamma.hex(),
                'sections_hex': sections_hex,
                'input_digest': digest,
                'scope': SCOPE,
                'reason': f'section {idx} denominator fails strict Jury stability',
            }
        quads.append(q)

    pg, qg = gamma.as_integer_ratio()
    p_g2, q_g2 = pg * pg, qg * qg

    for u_end, idx_end in ((-1, 0), (1, 1)):
        if _violates_at_point(quads, u_end, 1, p_g2, q_g2):
            return {
                'schema': SCHEMA,
                'method': method,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'precision': precision,
                'section_count': len(rows),
                'max_gain_hex': gamma.hex(),
                'sections_hex': sections_hex,
                'input_digest': digest,
                'witness_t': [idx_end, 0],
                'nodes': 1,
                'max_depth': 0,
                'scope': SCOPE,
                'reason': 'nonpositive strict gain gap at frequency band endpoint',
            }

    stack: list[tuple[int, int]] = [(0, 0)]
    cover: list[list[int]] = []
    nodes = 0
    seen_depth = 0
    incomplete = False

    while stack:
        if nodes >= max_nodes:
            incomplete = True
            break
        index, depth = stack.pop()
        nodes += 1
        if depth > seen_depth:
            seen_depth = depth

        w = 1 << depth
        u0 = 2 * index - w
        m = u0 + 1
        u1 = u0 + 2
        w2 = w * w
        u0_w = u0 * w
        m_w = m * w
        u1_w = u1 * w
        u0_2 = u0 * u0
        u1_2 = u1 * u1
        u0_u1 = u0 * u1

        prod_u = q_g2
        prod_l = p_g2
        leaf_valid = True
        for n0, n1, n2, d0, d1, d2 in quads:
            dl0 = d0 * w2 + d1 * u0_w + d2 * u0_2
            dl1 = d0 * w2 + d1 * m_w + d2 * u0_u1
            dl2 = d0 * w2 + d1 * u1_w + d2 * u1_2
            low_d = dl0 if dl0 < dl1 else dl1
            if dl2 < low_d:
                low_d = dl2
            if low_d <= 0:
                leaf_valid = False
                break
            nu0 = n0 * w2 + n1 * u0_w + n2 * u0_2
            nu1 = n0 * w2 + n1 * m_w + n2 * u0_u1
            nu2 = n0 * w2 + n1 * u1_w + n2 * u1_2
            if paired_ratios:
                # With positive denominator controls the section ratio lies
                # in the convex hull of the three paired control ratios.
                top, bottom = max(0, nu0), dl0
                if nu1 * bottom > top * dl1:
                    top, bottom = nu1, dl1
                if nu2 * bottom > top * dl2:
                    top, bottom = nu2, dl2
                prod_u *= top
                prod_l *= bottom
                continue
            high_n = 0
            if nu0 > high_n:
                high_n = nu0
            if nu1 > high_n:
                high_n = nu1
            if nu2 > high_n:
                high_n = nu2
            prod_u *= high_n
            prod_l *= low_d

        if leaf_valid and prod_u < prod_l:
            cover.append([index, depth])
            continue

        if depth >= max_depth:
            incomplete = True
            continue

        if _violates_at_point(quads, m, w, p_g2, q_g2):
            return {
                'schema': SCHEMA,
                'method': method,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'precision': precision,
                'section_count': len(rows),
                'max_gain_hex': gamma.hex(),
                'sections_hex': sections_hex,
                'input_digest': digest,
                'witness_t': [2 * index + 1, depth + 1],
                'nodes': nodes,
                'max_depth': depth + 1,
                'scope': SCOPE,
                'reason': 'exact dyadic frequency witness violates strict gain ceiling',
            }

        if nodes + len(stack) + 2 > max_nodes:
            incomplete = True
            break
        stack.append((2 * index + 1, depth + 1))
        stack.append((2 * index, depth + 1))

    if incomplete:
        return {
            'schema': SCHEMA,
            'method': method,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'precision': precision,
            'section_count': len(rows),
            'max_gain_hex': gamma.hex(),
            'sections_hex': sections_hex,
            'input_digest': digest,
            'nodes': nodes,
            'max_depth': seen_depth,
            'scope': SCOPE,
            'reason': 'dyadic depth or node budget exhausted before cover completion',
        }

    return {
        'schema': SCHEMA,
        'method': method,
        'status': 'certified',
        'certified': True,
        'strict': True,
        'denominator_stable': True,
        'precision': precision,
        'section_count': len(rows),
        'max_gain_hex': gamma.hex(),
        'sections_hex': sections_hex,
        'input_digest': digest,
        'nodes': nodes,
        'max_depth': seen_depth,
        'cover': cover,
        'scope': SCOPE,
    }


def partitioned_verdict_fraction(
    rows: tuple[Biquad, ...],
    gamma: Fraction,
    *,
    max_depth: int = 48,
    max_nodes: int = 20_000,
) -> str:
    """Exact rational-threshold status ('certified', 'condition_failed', 'unknown', 'denominator_not_schur')."""
    if gamma <= 0:
        return 'condition_failed'
    quads: list[tuple[int, int, int, int, int, int]] = []
    for row in rows:
        stable, q = _section_quadratics(row)
        if not stable:
            return 'denominator_not_schur'
        quads.append(q)
    p_g2 = gamma.numerator * gamma.numerator
    q_g2 = gamma.denominator * gamma.denominator
    for u_end in (-1, 1):
        if _violates_at_point(quads, u_end, 1, p_g2, q_g2):
            return 'condition_failed'
    stack: list[tuple[int, int]] = [(0, 0)]
    nodes = 0
    while stack:
        if nodes >= max_nodes:
            return 'unknown'
        index, depth = stack.pop()
        nodes += 1
        w = 1 << depth
        u0 = 2 * index - w
        m = u0 + 1
        u1 = u0 + 2
        w2, u0_w, m_w, u1_w = w * w, u0 * w, m * w, u1 * w
        u0_2, u1_2, u0_u1 = u0 * u0, u1 * u1, u0 * u1
        prod_u, prod_l = q_g2, p_g2
        leaf_valid = True
        for n0, n1, n2, d0, d1, d2 in quads:
            dl0 = d0 * w2 + d1 * u0_w + d2 * u0_2
            dl1 = d0 * w2 + d1 * m_w + d2 * u0_u1
            dl2 = d0 * w2 + d1 * u1_w + d2 * u1_2
            low_d = min(dl0, dl1, dl2)
            if low_d <= 0:
                leaf_valid = False
                break
            nu0 = n0 * w2 + n1 * u0_w + n2 * u0_2
            nu1 = n0 * w2 + n1 * m_w + n2 * u0_u1
            nu2 = n0 * w2 + n1 * u1_w + n2 * u1_2
            prod_u *= max(0, nu0, nu1, nu2)
            prod_l *= low_d
        if leaf_valid and prod_u < prod_l:
            continue
        if depth >= max_depth:
            return 'unknown'
        if _violates_at_point(quads, m, w, p_g2, q_g2):
            return 'condition_failed'
        if nodes + len(stack) + 2 > max_nodes:
            return 'unknown'
        stack.append((2 * index + 1, depth + 1))
        stack.append((2 * index, depth + 1))
    return 'certified'
