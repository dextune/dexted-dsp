"""Independent serialized-proof verifier for `dexted-dsp/phase-delay/v1` certificates.

Shares zero producer logic with `dexted_dsp.certification.phase_delay`. Recomputes
strict Schur denominator stability, strict/weak minimum-phase numerator inequalities,
outward rational Taylor cosine brackets, complete non-overlapping dyadic covers, and
rational affine-over-quadratic group-delay enclosures over `Fraction`.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import re

from dexted_dsp.filters.model import Biquad, coerce_sos

_EXPECTED_SCHEMA = 'dexted-dsp/phase-delay/v1'
_MAX_SECTIONS = 64
_MAX_DEPTH = 128
_MAX_COVER_LEAVES = 200_000
_RATIONAL_RE = re.compile(r'^-?[0-9]{1,160}/[1-9][0-9]{0,160}$')

# Independent 50-decimal-digit pi bounds
_VERIFIER_PI_LO = Fraction(314159265358979323846264338327950288419716939937510, 10**50)
_VERIFIER_PI_HI = Fraction(314159265358979323846264338327950288419716939937511, 10**50)


def _parse_rational(token) -> Fraction | None:
    if type(token) is not str or not _RATIONAL_RE.fullmatch(token):
        return None
    num_s, den_s = token.split('/', 1)
    return Fraction(int(num_s), int(den_s))


def _cos_enclosure_50(r: Fraction) -> tuple[Fraction, Fraction]:
    if r == 0:
        return Fraction(1, 1), Fraction(1, 1)
    if r == Fraction(1, 2):
        return Fraction(0, 1), Fraction(0, 1)
    if r == 1:
        return Fraction(-1, 1), Fraction(-1, 1)
    if r > Fraction(1, 2):
        lo_s, hi_s = _cos_enclosure_50(1 - r)
        return -hi_s, -lo_s

    def partial(x: Fraction, terms: int) -> Fraction:
        x2 = x * x
        acc = Fraction(1, 1)
        term = Fraction(1, 1)
        for k in range(1, terms + 1):
            term = (-term * x2) / ((2 * k - 1) * (2 * k))
            acc += term
        return acc

    return max(Fraction(-1, 1), partial(_VERIFIER_PI_HI * r, 15)), min(Fraction(1, 1), partial(_VERIFIER_PI_LO * r, 16))


def _verify_sections_and_build_rationals(
    rows: tuple[Biquad, ...],
    minimum_phase: str,
) -> list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]] | None:
    out: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]] = []
    for row in rows:
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
        # Strict Schur denominator check over Fraction
        if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
            return None
        if minimum_phase == 'strict':
            if b0 == 0:
                return None
            beta1 = b1 / b0
            beta2 = b2 / b0
            if not (abs(beta2) < 1 and 1 + beta1 + beta2 > 0 and 1 - beta1 + beta2 > 0):
                return None
        elif minimum_phase == 'weak':
            if b0 == 0:
                return None
            beta1 = b1 / b0
            beta2 = b2 / b0
            if not (abs(beta2) <= 1 and 1 + beta1 + beta2 >= 0 and 1 - beta1 + beta2 >= 0):
                return None
        elif minimum_phase != 'none':
            return None
        out.append((b0, b1, b2, a1, a2))
    return out


_VERIFIER_DELAY_SHIFT = 128
_VERIFIER_DELAY_DEN = 1 << _VERIFIER_DELAY_SHIFT


def _floor_dyadic_128(val: Fraction) -> Fraction:
    return Fraction((val.numerator << _VERIFIER_DELAY_SHIFT) // val.denominator, _VERIFIER_DELAY_DEN)


def _ceil_dyadic_128(val: Fraction) -> Fraction:
    return Fraction(-(((-val.numerator) << _VERIFIER_DELAY_SHIFT) // val.denominator), _VERIFIER_DELAY_DEN)


def _div_interval_positive(l_lo: Fraction, l_hi: Fraction, m_lo: Fraction, m_hi: Fraction) -> tuple[Fraction, Fraction]:
    q_lo = (l_lo / m_hi) if l_lo >= 0 else (l_lo / m_lo)
    q_hi = (l_hi / m_lo) if l_hi >= 0 else (l_hi / m_hi)
    return _floor_dyadic_128(q_lo), _ceil_dyadic_128(q_hi)


def _recompute_subinterval_delay(
    rat_sections: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]],
    c0: Fraction,
    c1: Fraction,
) -> tuple[bool, Fraction, Fraction]:
    total_lo = Fraction(0, 1)
    total_hi = Fraction(0, 1)
    mid = (c0 + c1) / 2
    c0_c1 = c0 * c1

    for b0, b1, b2, a1, a2 in rat_sections:
        # Quadratic N(c) = n0 + n1*c + n2*c^2 in Bernstein basis on [c0, c1]
        n0 = (b0 - b2) ** 2 + b1 * b1
        n1 = 2 * b1 * (b0 + b2)
        n2 = 4 * b0 * b2
        bn0 = n0 + n1 * c0 + n2 * c0 * c0
        bn1 = n0 + n1 * mid + n2 * c0_c1
        bn2 = n0 + n1 * c1 + n2 * c1 * c1
        n_lo = min(bn0, bn1, bn2)
        n_hi = max(bn0, bn1, bn2)
        if n_lo <= 0:
            return False, Fraction(0, 1), Fraction(0, 1)

        d0 = (1 - a2) ** 2 + a1 * a1
        d1 = 2 * a1 * (1 + a2)
        d2 = 4 * a2
        bd0 = d0 + d1 * c0 + d2 * c0 * c0
        bd1 = d0 + d1 * mid + d2 * c0_c1
        bd2 = d0 + d1 * c1 + d2 * c1 * c1
        d_lo = min(bd0, bd1, bd2)
        d_hi = max(bd0, bd1, bd2)
        if d_lo <= 0:
            return False, Fraction(0, 1), Fraction(0, 1)

        # Affine L_N(c) = (b2 - b0) * ((b2 + b0) + b1*c)
        ln_0 = (b2 - b0) * ((b2 + b0) + b1 * c0)
        ln_1 = (b2 - b0) * ((b2 + b0) + b1 * c1)
        qn_lo, qn_hi = _div_interval_positive(min(ln_0, ln_1), max(ln_0, ln_1), n_lo, n_hi)

        # Affine L_D(c) = (a2 - 1) * ((a2 + 1) + a1*c)
        ld_0 = (a2 - 1) * ((a2 + 1) + a1 * c0)
        ld_1 = (a2 - 1) * ((a2 + 1) + a1 * c1)
        qd_lo, qd_hi = _div_interval_positive(min(ld_0, ld_1), max(ld_0, ld_1), d_lo, d_hi)

        total_lo += qn_lo - qd_hi
        total_hi += qn_hi - qd_lo

    return True, total_lo, total_hi


def _verify_delay_band_cover(
    rat_sections: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]],
    c_lo: Fraction,
    c_hi: Fraction,
    min_gd: float | None,
    max_gd: float | None,
    max_rip: float | None,
    c_band: dict,
) -> bool:
    cover = c_band.get('cover')
    if not isinstance(cover, list) or not 1 <= len(cover) <= _MAX_COVER_LEAVES:
        return False

    min_gd_q = None if min_gd is None else Fraction(*min_gd.as_integer_ratio())
    max_gd_q = None if max_gd is None else Fraction(*max_gd.as_integer_ratio())
    max_rip_q = None if max_rip is None else Fraction(*max_rip.as_integer_ratio())

    claimed_lo = _parse_rational(c_band.get('group_delay_lower_rational'))
    claimed_hi = _parse_rational(c_band.get('group_delay_upper_rational'))
    if claimed_lo is None or claimed_hi is None or claimed_lo > claimed_hi:
        return False

    if c_lo == c_hi:
        if cover != [[0, 0]]:
            return False
        ok, t_lo, t_hi = _recompute_subinterval_delay(rat_sections, c_lo, c_hi)
        if not ok:
            return False
        if claimed_lo > t_lo or claimed_hi < t_hi:
            return False
        if min_gd_q is not None and t_lo <= min_gd_q:
            return False
        if max_gd_q is not None and t_hi >= max_gd_q:
            return False
        if max_rip_q is not None and (t_hi - t_lo) >= max_rip_q:
            return False
        return True

    parsed_leaves: list[tuple[int, int]] = []
    max_depth = 0
    for item in cover:
        if not isinstance(item, list) or len(item) != 2:
            return False
        idx, depth = item
        if type(idx) is not int or type(depth) is not int:
            return False
        if depth < 0 or depth > _MAX_DEPTH or idx < 0 or idx >= (1 << depth):
            return False
        if depth > max_depth:
            max_depth = depth
        parsed_leaves.append((idx, depth))

    intervals = sorted(
        (idx << (max_depth - depth), (idx + 1) << (max_depth - depth))
        for idx, depth in parsed_leaves
    )
    cursor = 0
    for start, end in intervals:
        if start != cursor:
            return False
        cursor = end
    if cursor != (1 << max_depth):
        return False

    span = c_hi - c_lo
    global_lo: Fraction | None = None
    global_hi: Fraction | None = None

    for idx, depth in parsed_leaves:
        denom = 1 << depth
        c0 = c_lo + (span * idx) / denom
        c1 = c_lo + (span * (idx + 1)) / denom
        ok, t_lo, t_hi = _recompute_subinterval_delay(rat_sections, c0, c1)
        if not ok:
            return False
        if min_gd_q is not None and t_lo <= min_gd_q:
            return False
        if max_gd_q is not None and t_hi >= max_gd_q:
            return False
        global_lo = t_lo if global_lo is None else min(global_lo, t_lo)
        global_hi = t_hi if global_hi is None else max(global_hi, t_hi)

    assert global_lo is not None and global_hi is not None
    if claimed_lo > global_lo or claimed_hi < global_hi:
        return False
    if min_gd_q is not None and claimed_lo <= min_gd_q:
        return False
    if max_gd_q is not None and claimed_hi >= max_gd_q:
        return False
    if max_rip_q is not None and ((global_hi - global_lo) >= max_rip_q or (claimed_hi - claimed_lo) >= max_rip_q):
        return False
    return True


def verify_phase_delay_certificate(
    certificate: dict,
    sections,
    bands=(),
    *,
    sample_rate_hz: float | None = None,
    minimum_phase: str = 'none',
    precision: str = 'float64',
) -> bool:
    """Independently verify a `dexted-dsp/phase-delay/v1` PASS certificate."""
    try:
        if not isinstance(certificate, dict) or certificate.get('schema') != _EXPECTED_SCHEMA:
            return False
        if (
            certificate.get('status') != 'certified'
            or certificate.get('certified') is not True
            or certificate.get('strict') is not True
            or certificate.get('denominator_stable') is not True
        ):
            return False
        if minimum_phase not in ('none', 'weak', 'strict') or certificate.get('minimum_phase_mode') != minimum_phase:
            return False
        expected_mp_flag = minimum_phase != 'none'
        if certificate.get('minimum_phase_satisfied') is not expected_mp_flag:
            return False
        if precision not in ('float32', 'float64') or certificate.get('precision') != precision:
            return False

        from dexted_dsp.certification.phase_delay import PhaseDelayBandSpec
        if bands is None:
            band_list: list[PhaseDelayBandSpec] = []
        elif isinstance(bands, PhaseDelayBandSpec):
            band_list = [bands]
        elif isinstance(bands, (list, tuple)):
            band_list = [b if isinstance(b, PhaseDelayBandSpec) else PhaseDelayBandSpec.from_dict(b) for b in bands]
        else:
            return False

        if not band_list and minimum_phase == 'none':
            return False

        fs: float | None = None
        if sample_rate_hz is not None:
            if isinstance(sample_rate_hz, bool) or not isinstance(sample_rate_hz, (int, float)):
                return False
            fs = float(sample_rate_hz)
            if not math.isfinite(fs) or fs <= 0.0:
                return False
        if band_list and fs is None:
            return False

        expected_fs_hex = None if fs is None else fs.hex()
        if certificate.get('sample_rate_hz_hex') != expected_fs_hex:
            return False

        rows = coerce_sos(sections, precision=precision)
        if not 1 <= len(rows) <= _MAX_SECTIONS or certificate.get('section_count') != len(rows):
            return False
        if precision == 'float32':
            for r in rows:
                if Biquad.from_coefficients(r.coefficients, precision='float32').hex_coefficients() != r.hex_coefficients():
                    return False
        expected_sections_hex = [r.hex_coefficients() for r in rows]
        if certificate.get('sections_hex') != expected_sections_hex:
            return False

        cert_bands = certificate.get('bands')
        if not isinstance(cert_bands, list) or len(cert_bands) != len(band_list):
            return False

        digest_payload = {
            'model': 'fixed-real-lti-sos-phase-delay',
            'precision': precision,
            'minimum_phase': minimum_phase,
            'sample_rate_hz_hex': expected_fs_hex,
            'sections_hex': expected_sections_hex,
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
                for b in band_list
            ],
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
        ).hexdigest()
        if certificate.get('input_digest') != expected_digest:
            return False

        rat_sections = _verify_sections_and_build_rationals(rows, minimum_phase)
        if rat_sections is None:
            return False

        for idx, (spec, c_band) in enumerate(zip(band_list, cert_bands)):
            assert fs is not None
            if not isinstance(c_band, dict) or c_band.get('index') != idx:
                return False
            if (
                c_band.get('low_hz_hex') != spec.low_hz.hex()
                or c_band.get('high_hz_hex') != spec.high_hz.hex()
                or c_band.get('min_group_delay_hex')
                != (None if spec.min_group_delay_samples is None else spec.min_group_delay_samples.hex())
                or c_band.get('max_group_delay_hex')
                != (None if spec.max_group_delay_samples is None else spec.max_group_delay_samples.hex())
                or c_band.get('max_group_delay_ripple_hex')
                != (
                    None
                    if spec.max_group_delay_ripple_samples is None
                    else spec.max_group_delay_ripple_samples.hex()
                )
            ):
                return False

            cert_lo = _parse_rational(c_band.get('cos_lo_rational'))
            cert_hi = _parse_rational(c_band.get('cos_hi_rational'))
            if cert_lo is None or cert_hi is None:
                return False
            if cert_lo < -1 or cert_hi > 1 or cert_lo > cert_hi:
                return False

            f_lo = Fraction(*spec.low_hz.as_integer_ratio())
            f_hi = Fraction(*spec.high_hz.as_integer_ratio())
            f_fs = Fraction(*fs.as_integer_ratio())
            if 2 * f_hi > f_fs:
                return False
            v_lo, _ = _cos_enclosure_50((2 * f_hi) / f_fs)
            _, v_hi = _cos_enclosure_50((2 * f_lo) / f_fs)
            if cert_lo > v_lo or cert_hi < v_hi:
                return False

            if not _verify_delay_band_cover(
                rat_sections,
                cert_lo,
                cert_hi,
                spec.min_group_delay_samples,
                spec.max_group_delay_samples,
                spec.max_group_delay_ripple_samples,
                c_band,
            ):
                return False

        return True
    except (TypeError, ValueError, KeyError, ArithmeticError, OverflowError):
        return False
