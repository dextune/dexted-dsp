"""Exact piecewise frequency-mask certification for 1..64 SOS sections.

Certifies strict passband floors (`|H(e^iw)| > min_gain`) and strict passband
or stopband ceilings (`|H(e^iw)| < max_gain`) over arbitrary frequency intervals
`[low_hz, high_hz] <= sample_rate_hz / 2` using certified outward rational
Taylor cosine enclosures and per-section quadratic Bernstein bounds.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from math import gcd, lcm
import math
from pathlib import Path

from dexted_dsp.certification._exact_poly import (
    MAX_INTEGER_BITS,
    WorkBudget,
    evaluate_rational_sign,
    primitive,
    sturm_interval_summary,
)
from dexted_dsp.certification.gate import CheckResult, DiagnosticWitness, _exact_cascade_gain_sq
from dexted_dsp.certification.partitioned import MAX_PARTITIONED_SECTIONS, _section_quadratics, _validate_precision
from dexted_dsp.certification.prepared import prepare_cascade
from dexted_dsp.filters.cascade import ResourceLimitError, validate_sections
from dexted_dsp.filters.model import Biquad, coerce_sos
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_certificate_json

SCHEMA = 'dexted-dsp/mask/v1'
METHOD = 'piecewise-dyadic-quadratic-bernstein-mask'
SCOPE = 'fixed real LTI cascade; certified outward cosine mask bounds; no runtime-roundoff guarantee'

# Certified rational bracket: _PI_LO < pi < _PI_HI (pi = 3.141592653589793238462643383279502884197169...)
_PI_LO = Fraction(3141592653589793238462643383279502884197, 10**39)
_PI_HI = Fraction(3141592653589793238462643383279502884198, 10**39)
_COS_DYADIC_SHIFT = 64
_COS_DYADIC_DEN = 1 << _COS_DYADIC_SHIFT


def _finite_nonneg_float(value, name: str, *, allow_zero: bool) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f'{name} must be a real number')
    f = float(value)
    if not math.isfinite(f) or (f < 0.0 if allow_zero else f <= 0.0):
        op = '>=' if allow_zero else '>'
        raise ValueError(f'{name} must be finite and {op} 0')
    return f


@dataclass(frozen=True, slots=True)
class BandSpec:
    """Strict frequency-response mask specification on `[low_hz, high_hz]`."""
    low_hz: float
    high_hz: float
    min_gain: float | None = None
    max_gain: float | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        lo = _finite_nonneg_float(self.low_hz, 'low_hz', allow_zero=True)
        hi = _finite_nonneg_float(self.high_hz, 'high_hz', allow_zero=True)
        if lo > hi:
            raise ValueError('low_hz must be <= high_hz')
        object.__setattr__(self, 'low_hz', lo)
        object.__setattr__(self, 'high_hz', hi)

        if self.min_gain is None and self.max_gain is None:
            raise ValueError('BandSpec requires at least one of min_gain or max_gain')
        min_g = None if self.min_gain is None else _finite_nonneg_float(self.min_gain, 'min_gain', allow_zero=True)
        max_g = None if self.max_gain is None else _finite_nonneg_float(self.max_gain, 'max_gain', allow_zero=False)
        if min_g is not None and max_g is not None and min_g >= max_g:
            raise ValueError('BandSpec requires min_gain < max_gain')
        object.__setattr__(self, 'min_gain', min_g)
        object.__setattr__(self, 'max_gain', max_g)
        if self.label is not None and type(self.label) is not str:
            raise TypeError('label must be a string or None')

    @classmethod
    def from_db(
        cls,
        low_hz: float,
        high_hz: float,
        *,
        min_db: float | None = None,
        max_db: float | None = None,
        label: str | None = None,
    ) -> BandSpec:
        if min_db is None and max_db is None:
            raise ValueError('BandSpec.from_db requires min_db and/or max_db')
        min_g = None
        max_g = None
        if min_db is not None:
            if isinstance(min_db, bool) or not isinstance(min_db, (int, float)) or not math.isfinite(float(min_db)):
                raise ValueError('min_db must be a finite number')
            min_g = 10.0 ** (float(min_db) / 20.0)
        if max_db is not None:
            if isinstance(max_db, bool) or not isinstance(max_db, (int, float)) or not math.isfinite(float(max_db)):
                raise ValueError('max_db must be a finite number')
            max_g = 10.0 ** (float(max_db) / 20.0)
        return cls(low_hz=low_hz, high_hz=high_hz, min_gain=min_g, max_gain=max_g, label=label)

    @classmethod
    def from_dict(cls, data: dict) -> BandSpec:
        if not isinstance(data, dict):
            raise TypeError('band specification must be a dict')
        if 'low_hz' not in data or 'high_hz' not in data:
            raise ValueError("band dict requires 'low_hz' and 'high_hz'")
        if 'min_gain' in data and 'min_db' in data:
            raise ValueError("specify either 'min_gain' or 'min_db', not both")
        if 'max_gain' in data and 'max_db' in data:
            raise ValueError("specify either 'max_gain' or 'max_db', not both")
        min_g = data.get('min_gain')
        if min_g is None and data.get('min_db') is not None:
            min_g = 10.0 ** (float(data['min_db']) / 20.0)
        max_g = data.get('max_gain')
        if max_g is None and data.get('max_db') is not None:
            max_g = 10.0 ** (float(data['max_db']) / 20.0)
        return cls(
            low_hz=data['low_hz'],
            high_hz=data['high_hz'],
            min_gain=min_g,
            max_gain=max_g,
            label=data.get('label'),
        )


def _cos_taylor_partial(u: Fraction, max_m: int) -> Fraction:
    """Evaluate sum_{m=0}^{max_m} (-1)^m u^(2m) / (2m)! in exact rational arithmetic."""
    u2 = u * u
    term = Fraction(1, 1)
    total = Fraction(1, 1)
    for m in range(1, max_m + 1):
        term = -term * u2 / ((2 * m - 1) * (2 * m))
        total += term
    return total


def _cos_pi_ratio_enclosure(r: Fraction) -> tuple[Fraction, Fraction]:
    """Return outward rational bounds `(lo, hi)` with `lo <= cos(pi * r) <= hi` for `r in [0, 1]`."""
    if r < 0 or r > 1:
        raise ValueError('normalized frequency ratio 2*f/fs must lie in [0, 1]')
    if r == 0:
        return Fraction(1, 1), Fraction(1, 1)
    if r == Fraction(1, 2):
        return Fraction(0, 1), Fraction(0, 1)
    if r == 1:
        return Fraction(-1, 1), Fraction(-1, 1)
    if r > Fraction(1, 2):
        lo_s, hi_s = _cos_pi_ratio_enclosure(1 - r)
        return -hi_s, -lo_s

    # Now 0 < r < 1/2, so 0 < x_lo < pi*r < x_hi < pi/2 < 1.6.
    # Alternating Taylor terms strictly decrease for m >= 1; odd max_m=13 gives strict lower,
    # even max_m=14 gives strict upper.
    x_lo = _PI_LO * r
    x_hi = _PI_HI * r
    raw_lo = _cos_taylor_partial(x_hi, 13)
    raw_hi = _cos_taylor_partial(x_lo, 14)

    q_lo = max(-_COS_DYADIC_DEN, (raw_lo.numerator * _COS_DYADIC_DEN) // raw_lo.denominator)
    q_hi = min(_COS_DYADIC_DEN, -((-raw_hi.numerator * _COS_DYADIC_DEN) // raw_hi.denominator))
    return Fraction(q_lo, _COS_DYADIC_DEN), Fraction(q_hi, _COS_DYADIC_DEN)


def hz_to_cos_enclosure(low_hz: float, high_hz: float, sample_rate_hz: float) -> tuple[Fraction, Fraction]:
    """Map `[low_hz, high_hz] <= sample_rate_hz / 2` to a certified outward `[cos_lo, cos_hi]` enclosure."""
    lo = _finite_nonneg_float(low_hz, 'low_hz', allow_zero=True)
    hi = _finite_nonneg_float(high_hz, 'high_hz', allow_zero=True)
    fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
    if lo > hi:
        raise ValueError('low_hz must be <= high_hz')
    f_lo = Fraction(*lo.as_integer_ratio())
    f_hi = Fraction(*hi.as_integer_ratio())
    f_fs = Fraction(*fs.as_integer_ratio())
    if 2 * f_hi > f_fs:
        raise ValueError('high_hz exceeds Nyquist (sample_rate_hz / 2)')
    r_lo = (2 * f_lo) / f_fs
    r_hi = (2 * f_hi) / f_fs
    c_lo, _ = _cos_pi_ratio_enclosure(r_hi)
    _, c_hi = _cos_pi_ratio_enclosure(r_lo)
    return c_lo, c_hi


def hz_to_cos_inward_enclosure(low_hz: float, high_hz: float, sample_rate_hz: float) -> tuple[Fraction, Fraction] | None:
    """Map `[low_hz, high_hz]` to a certified inward `[cos_in_lo, cos_in_hi]` subset, or None if unseparated."""
    lo = _finite_nonneg_float(low_hz, 'low_hz', allow_zero=True)
    hi = _finite_nonneg_float(high_hz, 'high_hz', allow_zero=True)
    fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
    if lo > hi:
        raise ValueError('low_hz must be <= high_hz')
    f_lo = Fraction(*lo.as_integer_ratio())
    f_hi = Fraction(*hi.as_integer_ratio())
    f_fs = Fraction(*fs.as_integer_ratio())
    if 2 * f_hi > f_fs:
        raise ValueError('high_hz exceeds Nyquist (sample_rate_hz / 2)')
    r_lo = (2 * f_lo) / f_fs
    r_hi = (2 * f_hi) / f_fs
    _, c_in_lo = _cos_pi_ratio_enclosure(r_hi)
    c_in_hi, _ = _cos_pi_ratio_enclosure(r_lo)
    if c_in_lo > c_in_hi:
        return None
    return c_in_lo, c_in_hi


def _mask_digest(rows: tuple[Biquad, ...], bands: tuple[BandSpec, ...], fs: float, precision: str) -> str:
    payload = {
        'model': 'fixed-real-lti-sos-mask',
        'precision': precision,
        'sample_rate_hz_hex': fs.hex(),
        'sections_hex': [row.hex_coefficients() for row in rows],
        'bands': [
            {
                'low_hz_hex': b.low_hz.hex(),
                'high_hz_hex': b.high_hz.hex(),
                'min_gain_hex': None if b.min_gain is None else b.min_gain.hex(),
                'max_gain_hex': None if b.max_gain is None else b.max_gain.hex(),
            }
            for b in bands
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def _point_violation_kind(
    quads: list[tuple[int, int, int, int, int, int]],
    u: int,
    w: int,
    min_pair: tuple[int, int] | None,
    max_pair: tuple[int, int] | None,
) -> str | None:
    """Check exact rational point `c = u / w` against strict min/max gain bounds."""
    w2 = w * w
    uw = u * w
    u2 = u * u
    prod_n = 1
    prod_d = 1
    for n0, n1, n2, d0, d1, d2 in quads:
        prod_n *= n0 * w2 + n1 * uw + n2 * u2
        prod_d *= d0 * w2 + d1 * uw + d2 * u2
    if max_pair is not None:
        p_max2, q_max2 = max_pair
        if q_max2 * prod_n >= p_max2 * prod_d:
            return 'max_gain_exceeded'
    if min_pair is not None:
        p_min2, q_min2 = min_pair
        if q_min2 * prod_n <= p_min2 * prod_d:
            return 'min_gain_violated'
    return None


def _build_scaled_difference(
    pos_poly: tuple[int, ...],
    pos_weight: int,
    neg_poly: tuple[int, ...],
    neg_weight: int,
    budget: WorkBudget,
) -> tuple[int, ...]:
    size = max(len(pos_poly), len(neg_poly))
    coeffs: list[int] = []
    for idx in range(size):
        a = pos_poly[idx] if idx < len(pos_poly) else 0
        b = neg_poly[idx] if idx < len(neg_poly) else 0
        coeffs.append(budget.add(budget.product(pos_weight, a), -budget.product(neg_weight, b)))
    return primitive(coeffs, budget)


def _isolate_inward_sturm_witness(
    poly: tuple[int, ...],
    quads: list[tuple[int, int, int, int, int, int]],
    ci_lo: Fraction,
    ci_hi: Fraction,
    min_pair: tuple[int, int] | None,
    max_pair: tuple[int, int] | None,
    expected_kind: str,
    budget: WorkBudget,
) -> Fraction:
    left = ci_lo
    right = ci_hi
    for _ in range(40):
        mid = (left + right) / 2
        v_mid = _point_violation_kind(quads, mid.numerator, mid.denominator, min_pair, max_pair)
        if v_mid == expected_kind:
            return mid
        s_mid = evaluate_rational_sign(poly, mid.numerator, mid.denominator, budget)
        if s_mid <= 0:
            return mid
        left_sum, _ = sturm_interval_summary(
            poly, left.numerator, left.denominator, mid.numerator, mid.denominator, _budget=budget
        )
        if left_sum['roots_open_interval'] > 0:
            right = mid
        else:
            left = mid
    return (left + right) / 2


def _sturm_band_fallback(
    rows: tuple[Biquad, ...],
    quads: list[tuple[int, int, int, int, int, int]],
    band: BandSpec,
    base: dict,
    c_lo: Fraction,
    c_hi: Fraction,
    fs: float,
    precision: str,
    min_pair: tuple[int, int] | None,
    max_pair: tuple[int, int] | None,
    nodes: int,
    seen_depth: int,
    max_sturm_steps: int,
) -> tuple[str, dict]:
    if max_sturm_steps <= 0 or len(rows) > 32 or c_lo >= c_hi:
        return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
    try:
        budget = WorkBudget(MAX_INTEGER_BITS, max_sturm_steps)
        prepared = prepare_cascade(rows, precision=precision, max_integer_bits=MAX_INTEGER_BITS)
        num_poly = prepared.numerator
        den_poly = prepared.denominator

        checks: list[tuple[str, str, tuple[int, ...]]] = []
        if max_pair is not None:
            p_max2, q_max2 = max_pair
            p_max = _build_scaled_difference(den_poly, p_max2, num_poly, q_max2, budget)
            checks.append(('max_gain', 'max_gain_exceeded', p_max))
        if min_pair is not None:
            p_min2, q_min2 = min_pair
            if p_min2 == 0:
                p_min = primitive(num_poly, budget)
            else:
                p_min = _build_scaled_difference(num_poly, q_min2, den_poly, p_min2, budget)
            checks.append(('min_gain', 'min_gain_violated', p_min))

        sturm_record: dict[str, dict] = {}
        inward = None
        inward_computed = False

        for key, violation_kind, poly in checks:
            s_lo = evaluate_rational_sign(poly, c_lo.numerator, c_lo.denominator, budget)
            s_hi = evaluate_rational_sign(poly, c_hi.numerator, c_hi.denominator, budget)
            if s_lo > 0 and s_hi > 0:
                summary, _ = sturm_interval_summary(
                    poly, c_lo.numerator, c_lo.denominator, c_hi.numerator, c_hi.denominator, _budget=budget
                )
                if summary['roots_open_interval'] == 0:
                    sturm_record[key] = summary
                    continue

            if not inward_computed:
                inward = hz_to_cos_inward_enclosure(band.low_hz, band.high_hz, fs)
                inward_computed = True
            if inward is None:
                return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
            ci_lo, ci_hi = inward
            for c_pt in (ci_lo, ci_hi):
                if _point_violation_kind(quads, c_pt.numerator, c_pt.denominator, min_pair, max_pair) == violation_kind:
                    return 'condition_failed', {
                        **base,
                        'violation_kind': violation_kind,
                        'witness_cos_rational': f'{c_pt.numerator}/{c_pt.denominator}',
                        'witness_t': None,
                        'nodes': nodes,
                        'max_depth': seen_depth,
                    }
            if ci_lo >= ci_hi:
                return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
            si_lo = evaluate_rational_sign(poly, ci_lo.numerator, ci_lo.denominator, budget)
            si_hi = evaluate_rational_sign(poly, ci_hi.numerator, ci_hi.denominator, budget)
            if si_lo <= 0 or si_hi <= 0:
                c_pt = ci_lo if si_lo <= 0 else ci_hi
                return 'condition_failed', {
                    **base,
                    'violation_kind': violation_kind,
                    'witness_cos_rational': f'{c_pt.numerator}/{c_pt.denominator}',
                    'witness_t': None,
                    'nodes': nodes,
                    'max_depth': seen_depth,
                }
            in_sum, _ = sturm_interval_summary(
                poly, ci_lo.numerator, ci_lo.denominator, ci_hi.numerator, ci_hi.denominator, _budget=budget
            )
            if in_sum['roots_open_interval'] > 0:
                c_wit = _isolate_inward_sturm_witness(
                    poly, quads, ci_lo, ci_hi, min_pair, max_pair, violation_kind, budget
                )
                return 'condition_failed', {
                    **base,
                    'violation_kind': violation_kind,
                    'witness_cos_rational': f'{c_wit.numerator}/{c_wit.denominator}',
                    'witness_t': None,
                    'nodes': nodes,
                    'max_depth': seen_depth,
                }
            return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}

        return 'certified', {
            **base,
            'nodes': nodes,
            'max_depth': seen_depth,
            'proof_kind': 'sturm',
            'sturm': sturm_record,
        }
    except (ResourceLimitError, MemoryError, ValueError, ArithmeticError):
        return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}


def _certify_single_band(
    rows: tuple[Biquad, ...],
    quads: list[tuple[int, int, int, int, int, int]],
    band: BandSpec,
    band_index: int,
    fs: float,
    precision: str,
    max_depth: int,
    max_nodes: int,
    max_sturm_steps: int,
) -> tuple[str, dict]:
    c_lo, c_hi = hz_to_cos_enclosure(band.low_hz, band.high_hz, fs)
    min_pair = None
    if band.min_gain is not None:
        pm, qm = band.min_gain.as_integer_ratio()
        min_pair = (pm * pm, qm * qm)
    max_pair = None
    if band.max_gain is not None:
        px, qx = band.max_gain.as_integer_ratio()
        max_pair = (px * px, qx * qx)

    base = {
        'index': band_index,
        'label': band.label,
        'low_hz_hex': band.low_hz.hex(),
        'high_hz_hex': band.high_hz.hex(),
        'min_gain_hex': None if band.min_gain is None else band.min_gain.hex(),
        'max_gain_hex': None if band.max_gain is None else band.max_gain.hex(),
        'cos_lo_rational': f'{c_lo.numerator}/{c_lo.denominator}',
        'cos_hi_rational': f'{c_hi.numerator}/{c_hi.denominator}',
    }

    if c_lo == c_hi:
        v_kind = _point_violation_kind(quads, c_lo.numerator, c_lo.denominator, min_pair, max_pair)
        if v_kind is not None:
            return 'condition_failed', {
                **base,
                'violation_kind': v_kind,
                'witness_cos_rational': f'{c_lo.numerator}/{c_lo.denominator}',
                'witness_t': [0, 0],
                'nodes': 1,
                'max_depth': 0,
            }
        return 'certified', {**base, 'nodes': 1, 'max_depth': 0, 'cover': [[0, 0]]}

    for c_end, idx_end in ((c_lo, 0), (c_hi, 1)):
        v_kind = _point_violation_kind(quads, c_end.numerator, c_end.denominator, min_pair, max_pair)
        if v_kind is not None:
            return 'condition_failed', {
                **base,
                'violation_kind': v_kind,
                'witness_cos_rational': f'{c_end.numerator}/{c_end.denominator}',
                'witness_t': [idx_end, 0],
                'nodes': 1,
                'max_depth': 0,
            }

    common_den = lcm(c_lo.denominator, c_hi.denominator)
    a_int = c_lo.numerator * (common_den // c_lo.denominator)
    b_int = c_hi.numerator * (common_den // c_hi.denominator)
    delta = b_int - a_int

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

        w = common_den << depth
        u0 = (a_int << depth) + index * delta
        u1 = u0 + delta
        m_sum = u0 + u1  # 2 * w * c_mid

        w2 = w * w
        two_w2 = 2 * w2
        u0_w = u0 * w
        u1_w = u1 * w
        m_w = m_sum * w
        u0_2 = u0 * u0
        u1_2 = u1 * u1
        two_u0_u1 = 2 * u0 * u1

        prod_un = 1
        prod_ld = 1
        prod_ln = 1
        prod_ud = 1
        upper_ok = True
        lower_ok = True

        for n0, n1, n2, d0, d1, d2 in quads:
            bd0 = 2 * (d0 * w2 + d1 * u0_w + d2 * u0_2)
            bd1 = d0 * two_w2 + d1 * m_w + d2 * two_u0_u1
            bd2 = 2 * (d0 * w2 + d1 * u1_w + d2 * u1_2)
            low_d = min(bd0, bd1, bd2)
            high_d = max(bd0, bd1, bd2)

            bn0 = 2 * (n0 * w2 + n1 * u0_w + n2 * u0_2)
            bn1 = n0 * two_w2 + n1 * m_w + n2 * two_u0_u1
            bn2 = 2 * (n0 * w2 + n1 * u1_w + n2 * u1_2)

            if max_pair is not None:
                if low_d <= 0:
                    upper_ok = False
                else:
                    prod_un *= max(0, bn0, bn1, bn2)
                    prod_ld *= low_d

            if min_pair is not None:
                low_n = min(bn0, bn1, bn2)
                if high_d <= 0 or (min_pair[0] > 0 and low_n <= 0) or (min_pair[0] == 0 and low_n <= 0):
                    lower_ok = False
                else:
                    prod_ln *= low_n
                    prod_ud *= high_d

        passed_leaf = True
        if max_pair is not None:
            p_max2, q_max2 = max_pair
            if not upper_ok or q_max2 * prod_un >= p_max2 * prod_ld:
                passed_leaf = False
        if passed_leaf and min_pair is not None:
            p_min2, q_min2 = min_pair
            if not lower_ok or q_min2 * prod_ln <= p_min2 * prod_ud:
                passed_leaf = False

        if passed_leaf:
            cover.append([index, depth])
            continue

        if depth >= max_depth:
            incomplete = True
            continue

        # Exact midpoint check at c_mid = m_sum / (2 * w)
        v_kind = _point_violation_kind(quads, m_sum, 2 * w, min_pair, max_pair)
        if v_kind is not None:
            c_mid = Fraction(m_sum, 2 * w)
            return 'condition_failed', {
                **base,
                'violation_kind': v_kind,
                'witness_cos_rational': f'{c_mid.numerator}/{c_mid.denominator}',
                'witness_t': [2 * index + 1, depth + 1],
                'nodes': nodes,
                'max_depth': depth + 1,
            }

        if nodes + len(stack) + 2 > max_nodes:
            incomplete = True
            break
        stack.append((2 * index + 1, depth + 1))
        stack.append((2 * index, depth + 1))

    if incomplete:
        return _sturm_band_fallback(
            rows,
            quads,
            band,
            base,
            c_lo,
            c_hi,
            fs,
            precision,
            min_pair,
            max_pair,
            nodes,
            seen_depth,
            max_sturm_steps,
        )
    return 'certified', {**base, 'nodes': nodes, 'max_depth': seen_depth, 'cover': cover}


def _coerce_bands(bands) -> tuple[BandSpec, ...]:
    if isinstance(bands, BandSpec):
        return (bands,)
    if not isinstance(bands, (list, tuple)) or not bands:
        raise ValueError('at least one BandSpec is required')
    out = []
    for item in bands:
        if isinstance(item, BandSpec):
            out.append(item)
        elif isinstance(item, dict):
            out.append(BandSpec.from_dict(item))
        else:
            raise TypeError('each band must be a BandSpec or dict')
    return tuple(out)


def certify_mask(
    sections,
    bands,
    *,
    sample_rate_hz: float,
    precision: str = 'float64',
    max_depth: int = 48,
    max_nodes: int = 40_000,
    max_sturm_steps: int = 100_000,
) -> dict:
    """Produce a `dexted-dsp/mask/v1` certificate or failure/unknown report."""
    if type(max_depth) is not int or not 0 <= max_depth <= 128:
        raise ValueError('max_depth must be an integer in [0, 128]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= 200_000:
        raise ValueError('max_nodes must be an integer in [1, 200000]')
    if type(max_sturm_steps) is not int or not 0 <= max_sturm_steps <= 1_000_000:
        raise ValueError('max_sturm_steps must be an integer in [0, 1000000]')
    fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
    rows = validate_sections(sections)
    if len(rows) > MAX_PARTITIONED_SECTIONS:
        raise ValueError(f'at most {MAX_PARTITIONED_SECTIONS} sections are supported')
    _validate_precision(rows, precision)
    band_tuple = _coerce_bands(bands)
    for b in band_tuple:
        if 2 * Fraction(*b.high_hz.as_integer_ratio()) > Fraction(*fs.as_integer_ratio()):
            raise ValueError(f'band high_hz ({b.high_hz} Hz) exceeds Nyquist ({fs / 2.0} Hz)')

    sections_hex = [row.hex_coefficients() for row in rows]
    digest = _mask_digest(rows, band_tuple, fs, precision)

    quads: list[tuple[int, int, int, int, int, int]] = []
    for idx, row in enumerate(rows):
        stable, q = _section_quadratics(row)
        if not stable:
            return {
                'schema': SCHEMA,
                'method': METHOD,
                'status': 'denominator_not_schur',
                'certified': False,
                'strict': True,
                'denominator_stable': False,
                'precision': precision,
                'sample_rate_hz_hex': fs.hex(),
                'section_count': len(rows),
                'failed_section': idx,
                'sections_hex': sections_hex,
                'input_digest': digest,
                'scope': SCOPE,
                'reason': f'section {idx} denominator fails strict Jury stability',
            }
        quads.append(q)

    band_reports: list[dict] = []
    has_unknown = False
    for idx, b in enumerate(band_tuple):
        b_status, b_rep = _certify_single_band(
            rows, quads, b, idx, fs, precision, max_depth, max_nodes, max_sturm_steps
        )
        band_reports.append(b_rep)
        if b_status == 'condition_failed':
            name = f"'{b.label}' " if b.label else ''
            return {
                'schema': SCHEMA,
                'method': METHOD,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'precision': precision,
                'sample_rate_hz_hex': fs.hex(),
                'section_count': len(rows),
                'failed_band': idx,
                'violation_kind': b_rep['violation_kind'],
                'witness_cos_rational': b_rep['witness_cos_rational'],
                'witness_t': b_rep['witness_t'],
                'sections_hex': sections_hex,
                'input_digest': digest,
                'bands': band_reports,
                'scope': SCOPE,
                'reason': f"band {idx} ({name}{b.low_hz:g}..{b.high_hz:g} Hz) failed {b_rep['violation_kind']}",
            }
        if b_status == 'unknown':
            has_unknown = True

    if has_unknown:
        return {
            'schema': SCHEMA,
            'method': METHOD,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'precision': precision,
            'sample_rate_hz_hex': fs.hex(),
            'section_count': len(rows),
            'sections_hex': sections_hex,
            'input_digest': digest,
            'bands': band_reports,
            'scope': SCOPE,
            'reason': 'dyadic depth or node budget exhausted on one or more frequency bands',
        }

    return {
        'schema': SCHEMA,
        'method': METHOD,
        'status': 'certified',
        'certified': True,
        'strict': True,
        'denominator_stable': True,
        'precision': precision,
        'sample_rate_hz_hex': fs.hex(),
        'section_count': len(rows),
        'sections_hex': sections_hex,
        'input_digest': digest,
        'bands': band_reports,
        'scope': SCOPE,
    }


def _mask_diagnostic(rows: tuple[Biquad, ...], bands: tuple[BandSpec, ...], fs: float, report: dict) -> DiagnosticWitness | None:
    if report.get('status') != 'condition_failed':
        return None
    raw_c = report.get('witness_cos_rational')
    b_idx = report.get('failed_band')
    if not isinstance(raw_c, str) or type(b_idx) is not int or not 0 <= b_idx < len(bands):
        return None
    c_frac = Fraction(raw_c)
    g2 = _exact_cascade_gain_sq(rows, c_frac)
    if g2 is None:
        return None
    gain_lin = math.sqrt(max(0.0, float(g2)))
    gain_db = 20.0 * math.log10(gain_lin) if gain_lin > 0.0 else None
    band = bands[b_idx]
    v_kind = report.get('violation_kind')
    threshold = band.max_gain if v_kind == 'max_gain_exceeded' else band.min_gain
    if threshold is None or threshold <= 0.0:
        threshold_lin = 0.0 if threshold is None else threshold
        threshold_db = -math.inf if threshold_lin <= 0.0 else 20.0 * math.log10(threshold_lin)
    else:
        threshold_lin = threshold
        threshold_db = 20.0 * math.log10(threshold_lin)
    cos_f = max(-1.0, min(1.0, float(c_frac)))
    rad = math.acos(cos_f)
    hz = rad * fs / (2.0 * math.pi)
    wt = report.get('witness_t')
    return DiagnosticWitness(
        witness_cos_rational=raw_c,
        witness_cos=cos_f,
        witness_radians=rad,
        witness_hz=hz,
        witness_gain_linear=gain_lin,
        witness_gain_db=gain_db,
        max_gain_linear=threshold_lin,
        max_gain_db=threshold_db if math.isfinite(threshold_db) else -300.0,
        witness_t=(int(wt[0]), int(wt[1])) if isinstance(wt, list) and len(wt) == 2 else None,
        bound_kind='min_gain' if v_kind == 'min_gain_violated' else 'max_gain',
    )


def check_mask(
    source,
    bands,
    *,
    sample_rate_hz: float | None = None,
    precision: str = 'float64',
    channel: int | None = None,
    normalize_a0: bool = False,
    max_depth: int = 48,
    max_nodes: int = 40_000,
    max_sturm_steps: int = 100_000,
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify and independently re-verify a piecewise frequency-response mask."""
    from dexted_dsp.certification.verify_mask import verify_mask_certificate
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    if isinstance(source, (str, Path)):
        from dexted_dsp.io.formats import load_filter_file
        parsed = load_filter_file(
            Path(source), precision=precision, sample_rate_hz=sample_rate_hz, channel=channel
        )
        rows = parsed.sections
        effective_precision = parsed.precision
        effective_fs = parsed.sample_rate_hz if sample_rate_hz is None else sample_rate_hz
    else:
        rows = coerce_sos(source, precision=precision, normalize_a0=normalize_a0)
        effective_precision = precision
        effective_fs = sample_rate_hz
    if effective_fs is None:
        raise ValueError('sample_rate_hz is required for frequency-mask verification')
    fs = _finite_nonneg_float(effective_fs, 'sample_rate_hz', allow_zero=False)
    band_tuple = _coerce_bands(bands)
    digest = _mask_digest(rows, band_tuple, fs, effective_precision)

    result = certify_mask(
        rows,
        band_tuple,
        sample_rate_hz=fs,
        precision=effective_precision,
        max_depth=max_depth,
        max_nodes=max_nodes,
        max_sturm_steps=max_sturm_steps,
    )
    if result['status'] != 'certified':
        diag = _mask_diagnostic(rows, band_tuple, fs, result)
        return CheckResult(
            result['status'], 'completed', 'not_run', digest, result, result.get('reason', result['status']), diag
        )

    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult('certified', 'resource_limited', 'not_run', digest, None, 'proof exceeds byte budget')
        parsed_cert = parse_certificate_json(proof_bytes, max_bytes=max_proof_bytes)
        valid = verify_mask_certificate(
            parsed_cert, rows, band_tuple, sample_rate_hz=fs, precision=effective_precision
        )
    except MemoryError:
        return CheckResult(
            'certified', 'resource_limited', 'not_run', digest, None, 'proof serialization/verification allocation failed'
        )
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        return CheckResult(
            'certified', 'completed', 'invalid', digest, None, 'proof serialization or verification failed'
        )
    return CheckResult(
        'certified',
        'completed',
        'valid' if valid else 'invalid',
        digest,
        parsed_cert,
        'certified' if valid else 'proof verification failed',
    )
