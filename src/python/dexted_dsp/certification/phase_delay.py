"""Exact minimum-phase classification and piecewise group-delay certification (`dexted-dsp/phase-delay/v1`).

Certifies strict (`|z_i| < 1`, `b0 != 0`) or weak (`|z_i| <= 1`, `b0 != 0`) minimum-phase
numerators and piecewise group-delay floor, ceiling, and ripple (phase-linearity dispersion)
bounds across `1..64` SOS sections using the exact additive affine-over-quadratic reduction.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import heapq
import json
from math import gcd, lcm
import math
from pathlib import Path

from dexted_dsp.certification.gate import CheckResult, DiagnosticWitness
from dexted_dsp.certification.mask import (
    _finite_nonneg_float,
    hz_to_cos_enclosure,
    hz_to_cos_inward_enclosure,
)
from dexted_dsp.certification.partitioned import MAX_PARTITIONED_SECTIONS, _validate_precision
from dexted_dsp.filters.biquad import integer_coefficients
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, coerce_sos, finite_float
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_certificate_json

SCHEMA = 'dexted-dsp/phase-delay/v1'
METHOD = 'additive-affine-quadratic-bernstein-group-delay'
SCOPE = (
    'fixed real LTI cascade; exact represented coefficients; strict Schur denominators; '
    'smooth in-band group delay (no in-band transmission zeros); no runtime-roundoff guarantee'
)
_VALID_MIN_PHASE_MODES = ('none', 'weak', 'strict')


@dataclass(frozen=True, slots=True)
class SectionMinimumPhaseStatus:
    """Exact minimum-phase diagnostic for one second-order section."""
    section_index: int
    strict_minimum_phase: bool
    weak_minimum_phase: bool
    failure_kind: str | None = None

    def as_dict(self) -> dict:
        return {
            'section_index': self.section_index,
            'strict_minimum_phase': self.strict_minimum_phase,
            'weak_minimum_phase': self.weak_minimum_phase,
            'failure_kind': self.failure_kind,
        }


@dataclass(frozen=True, slots=True)
class MinimumPhaseReport:
    """Exact minimum-phase classification report across an SOS cascade."""
    mode: str
    passed: bool
    denominator_stable: bool
    strict_minimum_phase: bool
    weak_minimum_phase: bool
    failed_section: int | None
    failure_kind: str | None
    sections: tuple[SectionMinimumPhaseStatus, ...]

    def as_dict(self) -> dict:
        return {
            'mode': self.mode,
            'passed': self.passed,
            'denominator_stable': self.denominator_stable,
            'strict_minimum_phase': self.strict_minimum_phase,
            'weak_minimum_phase': self.weak_minimum_phase,
            'failed_section': self.failed_section,
            'failure_kind': self.failure_kind,
            'sections': [s.as_dict() for s in self.sections],
        }


@dataclass(frozen=True, slots=True)
class PhaseDelayBandSpec:
    """Strict group-delay floor, ceiling, and ripple specification on `[low_hz, high_hz]` (in samples)."""
    low_hz: float
    high_hz: float
    min_group_delay_samples: float | None = None
    max_group_delay_samples: float | None = None
    max_group_delay_ripple_samples: float | None = None
    label: str | None = None

    def __post_init__(self) -> None:
        lo = _finite_nonneg_float(self.low_hz, 'low_hz', allow_zero=True)
        hi = _finite_nonneg_float(self.high_hz, 'high_hz', allow_zero=True)
        if lo > hi:
            raise ValueError('low_hz must be <= high_hz')
        object.__setattr__(self, 'low_hz', lo)
        object.__setattr__(self, 'high_hz', hi)

        if (
            self.min_group_delay_samples is None
            and self.max_group_delay_samples is None
            and self.max_group_delay_ripple_samples is None
        ):
            raise ValueError(
                'PhaseDelayBandSpec requires at least one of min_group_delay_samples, '
                'max_group_delay_samples, or max_group_delay_ripple_samples'
            )

        min_gd = None if self.min_group_delay_samples is None else finite_float(self.min_group_delay_samples)
        max_gd = None if self.max_group_delay_samples is None else finite_float(self.max_group_delay_samples)
        if min_gd is not None and max_gd is not None and min_gd >= max_gd:
            raise ValueError('PhaseDelayBandSpec requires min_group_delay_samples < max_group_delay_samples')
        ripple = (
            None
            if self.max_group_delay_ripple_samples is None
            else _finite_nonneg_float(
                self.max_group_delay_ripple_samples,
                'max_group_delay_ripple_samples',
                allow_zero=False,
            )
        )
        object.__setattr__(self, 'min_group_delay_samples', min_gd)
        object.__setattr__(self, 'max_group_delay_samples', max_gd)
        object.__setattr__(self, 'max_group_delay_ripple_samples', ripple)
        if self.label is not None and type(self.label) is not str:
            raise TypeError('label must be a string or None')

    @classmethod
    def from_ms(
        cls,
        low_hz: float,
        high_hz: float,
        *,
        sample_rate_hz: float,
        min_ms: float | None = None,
        max_ms: float | None = None,
        max_ripple_ms: float | None = None,
        label: str | None = None,
    ) -> PhaseDelayBandSpec:
        fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
        scale = fs / 1000.0
        min_s = None if min_ms is None else finite_float(min_ms) * scale
        max_s = None if max_ms is None else finite_float(max_ms) * scale
        rip_s = (
            None
            if max_ripple_ms is None
            else _finite_nonneg_float(max_ripple_ms, 'max_ripple_ms', allow_zero=False) * scale
        )
        return cls(
            low_hz=low_hz,
            high_hz=high_hz,
            min_group_delay_samples=min_s,
            max_group_delay_samples=max_s,
            max_group_delay_ripple_samples=rip_s,
            label=label,
        )

    @classmethod
    def from_dict(cls, data: dict) -> PhaseDelayBandSpec:
        if not isinstance(data, dict):
            raise TypeError('phase-delay band specification must be a dict')
        if 'low_hz' not in data or 'high_hz' not in data:
            raise ValueError("phase-delay band dict requires 'low_hz' and 'high_hz'")
        return cls(
            low_hz=data['low_hz'],
            high_hz=data['high_hz'],
            min_group_delay_samples=data.get('min_group_delay_samples'),
            max_group_delay_samples=data.get('max_group_delay_samples'),
            max_group_delay_ripple_samples=data.get('max_group_delay_ripple_samples'),
            label=data.get('label'),
        )


def _classify_section_numerator(b0: int, b1: int, b2: int) -> tuple[bool, bool, str | None]:
    """Return `(is_strict, is_weak, failure_kind)` for integer-scaled numerator `(b0, b1, b2)`."""
    if b0 == 0 and b1 == 0 and b2 == 0:
        return False, False, 'identically_zero_numerator'
    if b0 == 0:
        return False, False, 'pure_delay_b0_zero'
    sgn = 1 if b0 > 0 else -1
    abs_b0 = abs(b0)
    abs_b2 = abs(b2)
    p_plus = sgn * (b0 + b1 + b2)
    p_minus = sgn * (b0 - b1 + b2)

    is_strict = (abs_b2 < abs_b0) and (p_plus > 0) and (p_minus > 0)
    if is_strict:
        return True, True, None
    is_weak = (abs_b2 <= abs_b0) and (p_plus >= 0) and (p_minus >= 0)
    if is_weak:
        return False, True, 'zero_on_unit_circle'
    return False, False, 'zero_outside_unit_circle'


def check_minimum_phase(
    source,
    *,
    mode: str = 'strict',
    precision: str = 'float64',
    sample_rate_hz: float | None = None,
    channel: int | None = None,
    normalize_a0: bool = False,
) -> MinimumPhaseReport:
    """Evaluate exact strict (`|z_i| < 1`) or weak (`|z_i| <= 1`) minimum-phase conditions."""
    if mode not in ('strict', 'weak'):
        raise ValueError("mode must be 'strict' or 'weak'")
    if isinstance(source, (str, Path)):
        from dexted_dsp.io.formats import load_filter_file
        parsed = load_filter_file(
            Path(source), precision=precision, sample_rate_hz=sample_rate_hz, channel=channel
        )
        rows = parsed.sections
    else:
        rows = coerce_sos(source, precision=precision, normalize_a0=normalize_a0)

    statuses: list[SectionMinimumPhaseStatus] = []
    failed_idx: int | None = None
    failed_kind: str | None = None

    for idx, row in enumerate(rows):
        (b0, b1, b2, a1, a2), scale = integer_coefficients(row.coefficients)
        stable = (scale - abs(a2) > 0) and (scale + a1 + a2 > 0) and (scale - a1 + a2 > 0)
        if not stable:
            return MinimumPhaseReport(
                mode=mode,
                passed=False,
                denominator_stable=False,
                strict_minimum_phase=False,
                weak_minimum_phase=False,
                failed_section=idx,
                failure_kind='denominator_not_schur',
                sections=tuple(statuses),
            )
        is_strict, is_weak, f_kind = _classify_section_numerator(b0, b1, b2)
        statuses.append(SectionMinimumPhaseStatus(idx, is_strict, is_weak, f_kind))
        ok = is_strict if mode == 'strict' else is_weak
        if not ok and failed_idx is None:
            failed_idx = idx
            failed_kind = f_kind

    all_strict = all(s.strict_minimum_phase for s in statuses)
    all_weak = all(s.weak_minimum_phase for s in statuses)
    passed = all_strict if mode == 'strict' else all_weak
    return MinimumPhaseReport(
        mode=mode,
        passed=passed,
        denominator_stable=True,
        strict_minimum_phase=all_strict,
        weak_minimum_phase=all_weak,
        failed_section=failed_idx,
        failure_kind=failed_kind,
        sections=tuple(statuses),
    )


def _section_delay_polynomials(
    section: Biquad,
) -> tuple[bool, tuple[bool, bool, str | None], tuple[int, int, int, int, int, int, int, int, int, int]]:
    """Build exact reduced integer polynomials `(n0, n1, n2, ln0, ln1, d0, d1, d2, ld0, ld1)`."""
    (b0, b1, b2, a1, a2), scale = integer_coefficients(section.coefficients)
    stable = (scale - abs(a2) > 0) and (scale + a1 + a2 > 0) and (scale - a1 + a2 > 0)
    mp = _classify_section_numerator(b0, b1, b2)
    if not stable:
        return False, mp, (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

    n0 = (b0 - b2) * (b0 - b2) + b1 * b1
    n1 = 2 * b1 * (b0 + b2)
    n2 = 4 * b0 * b2
    ln0 = (b2 - b0) * (b2 + b0)
    ln1 = (b2 - b0) * b1
    gn = gcd(n0, n1, n2, ln0, ln1)
    if gn > 1:
        n0 //= gn
        n1 //= gn
        n2 //= gn
        ln0 //= gn
        ln1 //= gn

    d0 = (scale - a2) * (scale - a2) + a1 * a1
    d1 = 2 * a1 * (scale + a2)
    d2 = 4 * scale * a2
    ld0 = (a2 - scale) * (a2 + scale)
    ld1 = (a2 - scale) * a1
    gd = gcd(d0, d1, d2, ld0, ld1)
    if gd > 1:
        d0 //= gd
        d1 //= gd
        d2 //= gd
        ld0 //= gd
        ld1 //= gd

    return True, mp, (n0, n1, n2, ln0, ln1, d0, d1, d2, ld0, ld1)


def exact_cascade_group_delay(rows: tuple[Biquad, ...], c: Fraction) -> Fraction | None:
    """Evaluate exact rational group delay `tau_g(arccos(c))` in samples, or None at a zero/pole."""
    total = Fraction(0, 1)
    for row in rows:
        b0, b1, b2, a1, a2 = (Fraction(*v.as_integer_ratio()) for v in row.coefficients)
        nv = (b0 - b2) ** 2 + b1 * b1 + 2 * b1 * (b0 + b2) * c + 4 * b0 * b2 * c * c
        dv = (1 - a2) ** 2 + a1 * a1 + 2 * a1 * (1 + a2) * c + 4 * a2 * c * c
        if nv <= 0 or dv <= 0:
            return None
        ln = (b2 - b0) * ((b2 + b0) + b1 * c)
        ld = (a2 - 1) * ((a2 + 1) + a1 * c)
        total += (ln / nv) - (ld / dv)
    return total


_DELAY_DYADIC_SHIFT = 96
_DELAY_DYADIC_DEN = 1 << _DELAY_DYADIC_SHIFT


def _quotient_bounds_dyadic(l_min: int, l_max: int, m_lo: int, m_hi: int) -> tuple[int, int]:
    """Outward `2^-96`-scaled integer bounds on `L / M` for `0 < m_lo <= M <= m_hi`."""
    den_lo = m_hi if l_min >= 0 else m_lo
    q_lo = (l_min << _DELAY_DYADIC_SHIFT) // den_lo
    den_hi = m_lo if l_max >= 0 else m_hi
    q_hi = -(((-l_max) << _DELAY_DYADIC_SHIFT) // den_hi)
    return q_lo, q_hi


def _leaf_group_delay_bounds(
    polys: list[tuple[int, int, int, int, int, int, int, int, int, int]],
    u0: int,
    u1: int,
    w: int,
) -> tuple[bool, Fraction, Fraction]:
    """Return `(valid_nonzero_band, tau_lower, tau_upper)` on `[u0/w, u1/w]` (`w > 0`)."""
    m_sum = u0 + u1
    w2 = w * w
    two_w = 2 * w
    two_w2 = 2 * w2
    u0_w = u0 * w
    u1_w = u1 * w
    m_w = m_sum * w
    u0_2 = u0 * u0
    u1_2 = u1 * u1
    two_u0_u1 = 2 * u0 * u1

    tau_lo_scaled = 0
    tau_hi_scaled = 0

    for n0, n1, n2, ln0, ln1, d0, d1, d2, ld0, ld1 in polys:
        bn0 = 2 * (n0 * w2 + n1 * u0_w + n2 * u0_2)
        bn1 = n0 * two_w2 + n1 * m_w + n2 * two_u0_u1
        bn2 = 2 * (n0 * w2 + n1 * u1_w + n2 * u1_2)
        low_n = min(bn0, bn1, bn2)
        if low_n <= 0:
            return False, Fraction(0, 1), Fraction(0, 1)
        high_n = max(bn0, bn1, bn2)

        bd0 = 2 * (d0 * w2 + d1 * u0_w + d2 * u0_2)
        bd1 = d0 * two_w2 + d1 * m_w + d2 * two_u0_u1
        bd2 = 2 * (d0 * w2 + d1 * u1_w + d2 * u1_2)
        low_d = min(bd0, bd1, bd2)
        if low_d <= 0:
            return False, Fraction(0, 1), Fraction(0, 1)
        high_d = max(bd0, bd1, bd2)

        ln_a = two_w * (ln0 * w + ln1 * u0)
        ln_b = two_w * (ln0 * w + ln1 * u1)
        qn_lo, qn_hi = _quotient_bounds_dyadic(min(ln_a, ln_b), max(ln_a, ln_b), low_n, high_n)

        ld_a = two_w * (ld0 * w + ld1 * u0)
        ld_b = two_w * (ld0 * w + ld1 * u1)
        qd_lo, qd_hi = _quotient_bounds_dyadic(min(ld_a, ld_b), max(ld_a, ld_b), low_d, high_d)

        tau_lo_scaled += qn_lo - qd_hi
        tau_hi_scaled += qn_hi - qd_lo

    return True, Fraction(tau_lo_scaled, _DELAY_DYADIC_DEN), Fraction(tau_hi_scaled, _DELAY_DYADIC_DEN)


def _point_delay_eval(
    polys: list[tuple[int, int, int, int, int, int, int, int, int, int]],
    u: int,
    w: int,
) -> tuple[bool, Fraction, Fraction]:
    """Return `(nonzero_numerator, tau_lower_dyadic, tau_upper_dyadic)` at `c = u / w`."""
    w2 = w * w
    uw = u * w
    u2 = u * u
    lo_scaled = 0
    hi_scaled = 0
    for n0, n1, n2, ln0, ln1, d0, d1, d2, ld0, ld1 in polys:
        nv = n0 * w2 + n1 * uw + n2 * u2
        dv = d0 * w2 + d1 * uw + d2 * u2
        if nv <= 0 or dv <= 0:
            return False, Fraction(0, 1), Fraction(0, 1)
        ln = w * (ln0 * w + ln1 * u)
        ld = w * (ld0 * w + ld1 * u)
        qn_lo = (ln << _DELAY_DYADIC_SHIFT) // nv
        qn_hi = -(((-ln) << _DELAY_DYADIC_SHIFT) // nv)
        qd_lo = (ld << _DELAY_DYADIC_SHIFT) // dv
        qd_hi = -(((-ld) << _DELAY_DYADIC_SHIFT) // dv)
        lo_scaled += qn_lo - qd_hi
        hi_scaled += qn_hi - qd_lo
    return True, Fraction(lo_scaled, _DELAY_DYADIC_DEN), Fraction(hi_scaled, _DELAY_DYADIC_DEN)


def _coerce_phase_bands(bands) -> tuple[PhaseDelayBandSpec, ...]:
    if bands is None:
        return ()
    if isinstance(bands, PhaseDelayBandSpec):
        return (bands,)
    if not isinstance(bands, (list, tuple)):
        raise TypeError('bands must be a sequence of PhaseDelayBandSpec or dicts')
    out = []
    for item in bands:
        if isinstance(item, PhaseDelayBandSpec):
            out.append(item)
        elif isinstance(item, dict):
            out.append(PhaseDelayBandSpec.from_dict(item))
        else:
            raise TypeError('each band must be a PhaseDelayBandSpec or dict')
    return tuple(out)


def _phase_delay_digest(
    rows: tuple[Biquad, ...],
    bands: tuple[PhaseDelayBandSpec, ...],
    fs: float | None,
    minimum_phase: str,
    precision: str,
) -> str:
    payload = {
        'model': 'fixed-real-lti-sos-phase-delay',
        'precision': precision,
        'minimum_phase': minimum_phase,
        'sample_rate_hz_hex': None if fs is None else fs.hex(),
        'sections_hex': [row.hex_coefficients() for row in rows],
        'bands': [
            {
                'low_hz_hex': b.low_hz.hex(),
                'high_hz_hex': b.high_hz.hex(),
                'min_group_delay_hex': (
                    None if b.min_group_delay_samples is None else b.min_group_delay_samples.hex()
                ),
                'max_group_delay_hex': (
                    None if b.max_group_delay_samples is None else b.max_group_delay_samples.hex()
                ),
                'max_group_delay_ripple_hex': (
                    None
                    if b.max_group_delay_ripple_samples is None
                    else b.max_group_delay_ripple_samples.hex()
                ),
            }
            for b in bands
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def _certify_single_delay_band(
    polys: list[tuple[int, int, int, int, int, int, int, int, int, int]],
    band: PhaseDelayBandSpec,
    band_index: int,
    fs: float,
    max_depth: int,
    max_nodes: int,
) -> tuple[str, dict]:
    c_lo, c_hi = hz_to_cos_enclosure(band.low_hz, band.high_hz, fs)
    inward = hz_to_cos_inward_enclosure(band.low_hz, band.high_hz, fs)

    min_gd = None if band.min_group_delay_samples is None else Fraction(*band.min_group_delay_samples.as_integer_ratio())
    max_gd = None if band.max_group_delay_samples is None else Fraction(*band.max_group_delay_samples.as_integer_ratio())
    max_rip = (
        None
        if band.max_group_delay_ripple_samples is None
        else Fraction(*band.max_group_delay_ripple_samples.as_integer_ratio())
    )

    base = {
        'index': band_index,
        'label': band.label,
        'low_hz_hex': band.low_hz.hex(),
        'high_hz_hex': band.high_hz.hex(),
        'min_group_delay_hex': (
            None if band.min_group_delay_samples is None else band.min_group_delay_samples.hex()
        ),
        'max_group_delay_hex': (
            None if band.max_group_delay_samples is None else band.max_group_delay_samples.hex()
        ),
        'max_group_delay_ripple_hex': (
            None
            if band.max_group_delay_ripple_samples is None
            else band.max_group_delay_ripple_samples.hex()
        ),
        'cos_lo_rational': f'{c_lo.numerator}/{c_lo.denominator}',
        'cos_hi_rational': f'{c_hi.numerator}/{c_hi.denominator}',
    }

    pt_min_tau: Fraction | None = None
    pt_min_cos: Fraction | None = None
    pt_max_tau: Fraction | None = None
    pt_max_cos: Fraction | None = None

    def check_inward_point(c_pt: Fraction, witness_t: list[int] | None, nodes_now: int, depth_now: int):
        nonlocal pt_min_tau, pt_min_cos, pt_max_tau, pt_max_cos
        if c_lo < c_hi:
            if inward is None or not (inward[0] <= c_pt <= inward[1]):
                return None
        nz, tau_lo_pt, tau_hi_pt = _point_delay_eval(polys, c_pt.numerator, c_pt.denominator)
        if not nz:
            return {
                **base,
                'violation_kind': 'band_contains_transmission_zero',
                'witness_cos_rational': f'{c_pt.numerator}/{c_pt.denominator}',
                'witness_t': witness_t,
                'nodes': nodes_now,
                'max_depth': depth_now,
            }
        # Point violation requires strict proof: lower bound >= max_gd, or upper bound <= min_gd!
        if max_gd is not None and tau_lo_pt >= max_gd:
            return {
                **base,
                'violation_kind': 'max_group_delay_exceeded',
                'witness_cos_rational': f'{c_pt.numerator}/{c_pt.denominator}',
                'witness_group_delay_rational': f'{tau_lo_pt.numerator}/{tau_lo_pt.denominator}',
                'witness_t': witness_t,
                'nodes': nodes_now,
                'max_depth': depth_now,
            }
        if min_gd is not None and tau_hi_pt <= min_gd:
            return {
                **base,
                'violation_kind': 'min_group_delay_violated',
                'witness_cos_rational': f'{c_pt.numerator}/{c_pt.denominator}',
                'witness_group_delay_rational': f'{tau_hi_pt.numerator}/{tau_hi_pt.denominator}',
                'witness_t': witness_t,
                'nodes': nodes_now,
                'max_depth': depth_now,
            }
        # For ripple rejection: true_max >= tau_lo_pt and true_min <= tau_hi_pt,
        # so true_max - true_min >= pt_max_lower - pt_min_upper!
        if pt_min_tau is None or tau_hi_pt < pt_min_tau:
            pt_min_tau = tau_hi_pt
            pt_min_cos = c_pt
        if pt_max_tau is None or tau_lo_pt > pt_max_tau:
            pt_max_tau = tau_lo_pt
            pt_max_cos = c_pt
        if max_rip is not None and pt_min_tau is not None and pt_max_tau is not None:
            if pt_max_tau - pt_min_tau >= max_rip:
                assert pt_max_cos is not None and pt_min_cos is not None
                rip_witness = pt_max_tau - pt_min_tau
                return {
                    **base,
                    'violation_kind': 'max_group_delay_ripple_exceeded',
                    'witness_cos_rational': f'{pt_max_cos.numerator}/{pt_max_cos.denominator}',
                    'witness_min_cos_rational': f'{pt_min_cos.numerator}/{pt_min_cos.denominator}',
                    'witness_ripple_rational': f'{rip_witness.numerator}/{rip_witness.denominator}',
                    'witness_t': witness_t,
                    'nodes': nodes_now,
                    'max_depth': depth_now,
                }
        return None

    if c_lo == c_hi:
        fail = check_inward_point(c_lo, [0, 0], 1, 0)
        if fail is not None:
            return 'condition_failed', fail
        nz, tau_lo_pt, tau_hi_pt = _point_delay_eval(polys, c_lo.numerator, c_lo.denominator)
        if not nz:
            return 'unknown', {**base, 'nodes': 1, 'max_depth': 0}
        if (
            (max_gd is not None and tau_hi_pt >= max_gd)
            or (min_gd is not None and tau_lo_pt <= min_gd)
            or (max_rip is not None and (tau_hi_pt - tau_lo_pt) >= max_rip)
        ):
            return 'unknown', {**base, 'nodes': 1, 'max_depth': 0}
        return 'certified', {
            **base,
            'nodes': 1,
            'max_depth': 0,
            'group_delay_lower_rational': f'{tau_lo_pt.numerator}/{tau_lo_pt.denominator}',
            'group_delay_upper_rational': f'{tau_hi_pt.numerator}/{tau_hi_pt.denominator}',
            'cover': [[0, 0]],
        }

    if inward is not None:
        for c_end in (inward[0], inward[1]):
            fail = check_inward_point(c_end, None, 1, 0)
            if fail is not None:
                return 'condition_failed', fail

    common_den = lcm(c_lo.denominator, c_hi.denominator)
    a_int = c_lo.numerator * (common_den // c_lo.denominator)
    b_int = c_hi.numerator * (common_den // c_hi.denominator)
    delta = b_int - a_int

    # Phase A: Resolve local leaf feasibility (nonzero numerator, min_gd, max_gd)
    stack: list[tuple[int, int]] = [(0, 0)]
    locally_valid_leaves: dict[int, tuple[int, int, Fraction, Fraction]] = {}
    leaf_seq = 0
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
        ok_nz, t_lo, t_hi = _leaf_group_delay_bounds(polys, u0, u1, w)
        local_ok = ok_nz
        if local_ok and max_gd is not None and t_hi >= max_gd:
            local_ok = False
        if local_ok and min_gd is not None and t_lo <= min_gd:
            local_ok = False

        if local_ok:
            leaf_seq += 1
            locally_valid_leaves[leaf_seq] = (index, depth, t_lo, t_hi)
            continue

        if depth >= max_depth:
            incomplete = True
            continue

        c_mid = Fraction(u0 + u1, 2 * w)
        fail = check_inward_point(c_mid, [2 * index + 1, depth + 1], nodes, depth + 1)
        if fail is not None:
            return 'condition_failed', fail

        if nodes + len(stack) + 2 > max_nodes:
            incomplete = True
            break
        stack.append((2 * index + 1, depth + 1))
        stack.append((2 * index, depth + 1))

    if incomplete or not locally_valid_leaves:
        return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}

    # Phase B: Adaptive frontier refinement when max_group_delay_ripple_samples is active
    if max_rip is not None:
        min_heap: list[tuple[Fraction, int]] = []
        max_heap: list[tuple[Fraction, int]] = []
        for lid, (_, _, t_lo, t_hi) in locally_valid_leaves.items():
            heapq.heappush(min_heap, (t_lo, lid))
            heapq.heappush(max_heap, (-t_hi, lid))

        while True:
            while min_heap and min_heap[0][1] not in locally_valid_leaves:
                heapq.heappop(min_heap)
            while max_heap and max_heap[0][1] not in locally_valid_leaves:
                heapq.heappop(max_heap)
            if not min_heap or not max_heap:
                return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}

            cur_min_lo, min_id = min_heap[0]
            neg_max_hi, max_id = max_heap[0]
            cur_max_hi = -neg_max_hi
            if cur_max_hi - cur_min_lo < max_rip:
                break

            cand_min = locally_valid_leaves[min_id]
            cand_max = locally_valid_leaves[max_id]
            span_min = cand_min[3] - cand_min[2]
            span_max = cand_max[3] - cand_max[2]

            target_id = None
            if cand_max[1] < max_depth and (span_max >= span_min or cand_min[1] >= max_depth):
                target_id = max_id
            elif cand_min[1] < max_depth:
                target_id = min_id

            if target_id is None or nodes + 2 > max_nodes:
                return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}

            idx_p, dep_p, _, _ = locally_valid_leaves.pop(target_id)
            child_depth = dep_p + 1
            if child_depth > seen_depth:
                seen_depth = child_depth

            w_p = common_den << dep_p
            u0_p = (a_int << dep_p) + idx_p * delta
            u1_p = u0_p + delta
            c_mid = Fraction(u0_p + u1_p, 2 * w_p)
            fail = check_inward_point(c_mid, [2 * idx_p + 1, child_depth], nodes + 1, child_depth)
            if fail is not None:
                return 'condition_failed', fail

            w_c = common_den << child_depth
            for c_idx in (2 * idx_p, 2 * idx_p + 1):
                nodes += 1
                cu0 = (a_int << child_depth) + c_idx * delta
                cu1 = cu0 + delta
                ok_c, clo, chi = _leaf_group_delay_bounds(polys, cu0, cu1, w_c)
                if not ok_c:
                    return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
                if max_gd is not None and chi >= max_gd:
                    return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
                if min_gd is not None and clo <= min_gd:
                    return 'unknown', {**base, 'nodes': nodes, 'max_depth': seen_depth}
                leaf_seq += 1
                locally_valid_leaves[leaf_seq] = (c_idx, child_depth, clo, chi)
                heapq.heappush(min_heap, (clo, leaf_seq))
                heapq.heappush(max_heap, (-chi, leaf_seq))

    ordered_leaves = sorted(
        locally_valid_leaves.values(),
        key=lambda item: item[0] << (seen_depth - item[1]),
    )
    band_lo = min(item[2] for item in ordered_leaves)
    band_hi = max(item[3] for item in ordered_leaves)
    cover = [[item[0], item[1]] for item in ordered_leaves]
    return 'certified', {
        **base,
        'nodes': nodes,
        'max_depth': seen_depth,
        'group_delay_lower_rational': f'{band_lo.numerator}/{band_lo.denominator}',
        'group_delay_upper_rational': f'{band_hi.numerator}/{band_hi.denominator}',
        'cover': cover,
    }


def certify_phase_delay(
    sections,
    bands=(),
    *,
    sample_rate_hz: float | None = None,
    minimum_phase: str = 'none',
    precision: str = 'float64',
    max_depth: int = 48,
    max_nodes: int = 40_000,
) -> dict:
    """Produce a `dexted-dsp/phase-delay/v1` certificate or failure/unknown report."""
    if minimum_phase not in _VALID_MIN_PHASE_MODES:
        raise ValueError("minimum_phase must be 'none', 'weak', or 'strict'")
    if type(max_depth) is not int or not 0 <= max_depth <= 128:
        raise ValueError('max_depth must be an integer in [0, 128]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= 200_000:
        raise ValueError('max_nodes must be an integer in [1, 200000]')

    rows = validate_sections(sections)
    if len(rows) > MAX_PARTITIONED_SECTIONS:
        raise ValueError(f'at most {MAX_PARTITIONED_SECTIONS} sections are supported')
    _validate_precision(rows, precision)

    band_tuple = _coerce_phase_bands(bands)
    if not band_tuple and minimum_phase == 'none':
        raise ValueError("specify at least one PhaseDelayBandSpec or set minimum_phase to 'strict'/'weak'")

    fs: float | None = None
    if sample_rate_hz is not None:
        fs = _finite_nonneg_float(sample_rate_hz, 'sample_rate_hz', allow_zero=False)
    if band_tuple and fs is None:
        raise ValueError('sample_rate_hz is required when certifying group-delay frequency bands')
    if fs is not None:
        for b in band_tuple:
            if 2 * Fraction(*b.high_hz.as_integer_ratio()) > Fraction(*fs.as_integer_ratio()):
                raise ValueError(f'band high_hz ({b.high_hz} Hz) exceeds Nyquist ({fs / 2.0} Hz)')

    sections_hex = [row.hex_coefficients() for row in rows]
    digest = _phase_delay_digest(rows, band_tuple, fs, minimum_phase, precision)

    polys: list[tuple[int, int, int, int, int, int, int, int, int, int]] = []
    mp_flags: list[tuple[bool, bool, str | None]] = []
    for idx, row in enumerate(rows):
        stable, mp_info, p_tuple = _section_delay_polynomials(row)
        if not stable:
            return {
                'schema': SCHEMA,
                'method': METHOD,
                'status': 'denominator_not_schur',
                'certified': False,
                'strict': True,
                'denominator_stable': False,
                'minimum_phase_mode': minimum_phase,
                'minimum_phase_satisfied': False,
                'precision': precision,
                'sample_rate_hz_hex': None if fs is None else fs.hex(),
                'section_count': len(rows),
                'failed_section': idx,
                'sections_hex': sections_hex,
                'input_digest': digest,
                'scope': SCOPE,
                'reason': f'section {idx} denominator fails strict Jury stability',
            }
        mp_flags.append(mp_info)
        polys.append(p_tuple)

    if minimum_phase != 'none':
        for idx, (is_strict, is_weak, f_kind) in enumerate(mp_flags):
            ok = is_strict if minimum_phase == 'strict' else is_weak
            if not ok:
                return {
                    'schema': SCHEMA,
                    'method': METHOD,
                    'status': 'condition_failed',
                    'certified': False,
                    'strict': True,
                    'denominator_stable': True,
                    'minimum_phase_mode': minimum_phase,
                    'minimum_phase_satisfied': False,
                    'precision': precision,
                    'sample_rate_hz_hex': None if fs is None else fs.hex(),
                    'section_count': len(rows),
                    'failed_section': idx,
                    'violation_kind': f'minimum_phase_{f_kind}',
                    'sections_hex': sections_hex,
                    'input_digest': digest,
                    'scope': SCOPE,
                    'reason': f'section {idx} numerator fails {minimum_phase} minimum-phase ({f_kind})',
                }

    band_reports: list[dict] = []
    has_unknown = False
    for idx, b in enumerate(band_tuple):
        assert fs is not None
        b_status, b_rep = _certify_single_delay_band(polys, b, idx, fs, max_depth, max_nodes)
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
                'minimum_phase_mode': minimum_phase,
                'minimum_phase_satisfied': (minimum_phase != 'none'),
                'precision': precision,
                'sample_rate_hz_hex': fs.hex(),
                'section_count': len(rows),
                'failed_band': idx,
                'violation_kind': b_rep['violation_kind'],
                'witness_cos_rational': b_rep.get('witness_cos_rational'),
                'witness_t': b_rep.get('witness_t'),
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
            'minimum_phase_mode': minimum_phase,
            'minimum_phase_satisfied': (minimum_phase != 'none'),
            'precision': precision,
            'sample_rate_hz_hex': None if fs is None else fs.hex(),
            'section_count': len(rows),
            'sections_hex': sections_hex,
            'input_digest': digest,
            'bands': band_reports,
            'scope': SCOPE,
            'reason': 'dyadic depth or node budget exhausted on one or more group-delay bands',
        }

    return {
        'schema': SCHEMA,
        'method': METHOD,
        'status': 'certified',
        'certified': True,
        'strict': True,
        'denominator_stable': True,
        'minimum_phase_mode': minimum_phase,
        'minimum_phase_satisfied': (minimum_phase != 'none'),
        'precision': precision,
        'sample_rate_hz_hex': None if fs is None else fs.hex(),
        'section_count': len(rows),
        'sections_hex': sections_hex,
        'input_digest': digest,
        'bands': band_reports,
        'scope': SCOPE,
    }


def _phase_delay_diagnostic(
    rows: tuple[Biquad, ...],
    bands: tuple[PhaseDelayBandSpec, ...],
    fs: float | None,
    report: dict,
) -> DiagnosticWitness | None:
    if report.get('status') != 'condition_failed' or fs is None:
        return None
    raw_c = report.get('witness_cos_rational')
    b_idx = report.get('failed_band')
    if not isinstance(raw_c, str) or type(b_idx) is not int or not 0 <= b_idx < len(bands):
        return None
    c_frac = Fraction(raw_c)
    cos_f = max(-1.0, min(1.0, float(c_frac)))
    rad = math.acos(cos_f)
    hz = rad * fs / (2.0 * math.pi)
    v_kind = report.get('violation_kind', 'group_delay_violation')
    band = bands[b_idx]
    tau_frac = exact_cascade_group_delay(rows, c_frac)
    val_f = float(tau_frac) if tau_frac is not None else 0.0
    if v_kind == 'max_group_delay_ripple_exceeded' and isinstance(band_rep_list := report.get('bands'), list):
        if b_idx < len(band_rep_list) and isinstance(raw_rip := band_rep_list[b_idx].get('witness_ripple_rational'), str):
            val_f = float(Fraction(raw_rip))
    thresh_f = 0.0
    if v_kind == 'max_group_delay_exceeded' and band.max_group_delay_samples is not None:
        thresh_f = band.max_group_delay_samples
    elif v_kind == 'min_group_delay_violated' and band.min_group_delay_samples is not None:
        thresh_f = band.min_group_delay_samples
    elif v_kind == 'max_group_delay_ripple_exceeded' and band.max_group_delay_ripple_samples is not None:
        thresh_f = band.max_group_delay_ripple_samples
    wt = report.get('witness_t')
    return DiagnosticWitness(
        witness_cos_rational=raw_c,
        witness_cos=cos_f,
        witness_radians=rad,
        witness_hz=hz,
        witness_gain_linear=val_f,
        witness_gain_db=None,
        max_gain_linear=thresh_f,
        max_gain_db=0.0,
        witness_t=(int(wt[0]), int(wt[1])) if isinstance(wt, list) and len(wt) == 2 else None,
        bound_kind=str(v_kind),
    )


def check_phase_delay(
    source,
    bands=(),
    *,
    sample_rate_hz: float | None = None,
    minimum_phase: str = 'none',
    precision: str = 'float64',
    channel: int | None = None,
    normalize_a0: bool = False,
    max_depth: int = 48,
    max_nodes: int = 40_000,
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify and independently re-verify minimum-phase and/or group-delay mask specs."""
    from dexted_dsp.certification.verify_phase_delay import verify_phase_delay_certificate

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

    band_tuple = _coerce_phase_bands(bands)
    fs = (
        None
        if effective_fs is None
        else _finite_nonneg_float(effective_fs, 'sample_rate_hz', allow_zero=False)
    )
    if band_tuple and fs is None:
        raise ValueError('sample_rate_hz is required when certifying group-delay frequency bands')

    digest = _phase_delay_digest(rows, band_tuple, fs, minimum_phase, effective_precision)
    result = certify_phase_delay(
        rows,
        band_tuple,
        sample_rate_hz=fs,
        minimum_phase=minimum_phase,
        precision=effective_precision,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )
    if result['status'] != 'certified':
        diag = _phase_delay_diagnostic(rows, band_tuple, fs, result)
        return CheckResult(
            result['status'], 'completed', 'not_run', digest, result, result.get('reason', result['status']), diag
        )

    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult('certified', 'resource_limited', 'not_run', digest, None, 'proof exceeds byte budget')
        parsed_cert = parse_certificate_json(proof_bytes, max_bytes=max_proof_bytes)
        valid = verify_phase_delay_certificate(
            parsed_cert,
            rows,
            band_tuple,
            sample_rate_hz=fs,
            minimum_phase=minimum_phase,
            precision=effective_precision,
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
