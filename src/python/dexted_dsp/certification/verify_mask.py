"""Independent serialized-proof verifier for `dexted-dsp/mask/v1` certificates.

Shares zero producer logic with `dexted_dsp.certification.mask`. Recomputes
strict Jury stability, outward cosine brackets from `(low_hz, high_hz, fs)`,
dyadic cover completeness, and per-section quadratic Bernstein bounds.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from math import lcm
import math
import re

from dexted_dsp.filters.model import Biquad, coerce_sos

_EXPECTED_SCHEMA = 'dexted-dsp/mask/v1'
_MAX_SECTIONS = 64
_MAX_STURM_SECTIONS = 32
_MAX_DEPTH = 128
_MAX_COVER_LEAVES = 200_000
_MAX_FRACTION_BITS = 262_144
_RATIONAL_RE = re.compile(r'^-?[0-9]{1,80}/[1-9][0-9]{0,80}$')

# Independent high-precision rational bounds on pi (50 fractional decimal digits):
# pi = 3.1415926535897932384626433832795028841971693993751058209...
_VERIFIER_PI_LO = Fraction(314159265358979323846264338327950288419716939937510, 10**50)
_VERIFIER_PI_HI = Fraction(314159265358979323846264338327950288419716939937511, 10**50)


def _parse_rational_str(token) -> Fraction | None:
    if type(token) is not str or not _RATIONAL_RE.fullmatch(token):
        return None
    num_s, den_s = token.split('/', 1)
    return Fraction(int(num_s), int(den_s))


def _verifier_cos_bounds(r: Fraction) -> tuple[Fraction, Fraction]:
    """Independent alternating-series rational enclosure for cos(pi * r) on [0, 1]."""
    if r == 0:
        return Fraction(1, 1), Fraction(1, 1)
    if r == Fraction(1, 2):
        return Fraction(0, 1), Fraction(0, 1)
    if r == 1:
        return Fraction(-1, 1), Fraction(-1, 1)
    if r > Fraction(1, 2):
        lo_c, hi_c = _verifier_cos_bounds(1 - r)
        return -hi_c, -lo_c

    # Independent degree-30 / degree-32 alternating sums (m=15 odd lower, m=16 even upper)
    def series(x: Fraction, terms: int) -> Fraction:
        x2 = x * x
        acc = Fraction(1, 1)
        cur = Fraction(1, 1)
        for k in range(1, terms + 1):
            cur = (-cur * x2) / ((2 * k - 1) * (2 * k))
            acc += cur
        return acc

    lo = max(Fraction(-1, 1), series(_VERIFIER_PI_HI * r, 15))
    hi = min(Fraction(1, 1), series(_VERIFIER_PI_LO * r, 16))
    return lo, hi


def _verifier_hz_cos_bracket(low_hz: float, high_hz: float, fs: float) -> tuple[Fraction, Fraction] | None:
    if not (math.isfinite(low_hz) and math.isfinite(high_hz) and math.isfinite(fs)):
        return None
    if low_hz < 0.0 or high_hz < low_hz or fs <= 0.0:
        return None
    f_lo = Fraction(*low_hz.as_integer_ratio())
    f_hi = Fraction(*high_hz.as_integer_ratio())
    f_fs = Fraction(*fs.as_integer_ratio())
    if 2 * f_hi > f_fs:
        return None
    c_lo, _ = _verifier_cos_bounds((2 * f_hi) / f_fs)
    _, c_hi = _verifier_cos_bounds((2 * f_lo) / f_fs)
    return c_lo, c_hi


def _reconstruct_quadratics(rows: tuple[Biquad, ...]) -> list[tuple[int, int, int, int, int, int]] | None:
    quads: list[tuple[int, int, int, int, int, int]] = []
    for row in rows:
        ratios = [v.as_integer_ratio() for v in row.coefficients]
        scale = max(den for _, den in ratios)
        b0, b1, b2, a1, a2 = [num * (scale // den) for num, den in ratios]
        if not (scale - abs(a2) > 0 and scale + a1 + a2 > 0 and scale - a1 + a2 > 0):
            return None
        n0 = (b0 - b2) ** 2 + b1 * b1
        n1 = 2 * b1 * (b0 + b2)
        n2 = 4 * b0 * b2
        d0 = (scale - a2) ** 2 + a1 * a1
        d1 = 2 * a1 * (scale + a2)
        d2 = 4 * scale * a2
        quads.append((n0, n1, n2, d0, d1, d2))
    return quads


def _check_frac_bits(value: Fraction) -> Fraction:
    if (
        abs(value.numerator).bit_length() > _MAX_FRACTION_BITS
        or value.denominator.bit_length() > _MAX_FRACTION_BITS
    ):
        raise OverflowError('rational Sturm verification exceeded bit cap')
    return value


def _trim_frac_poly(poly: list[Fraction]) -> list[Fraction]:
    if not poly:
        return [Fraction(0)]
    end = len(poly)
    while end > 1 and poly[end - 1] == 0:
        end -= 1
    return poly[:end]


def _mul_frac_poly(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, va in enumerate(a):
        if va == 0:
            continue
        for j, vb in enumerate(b):
            if vb == 0:
                continue
            out[i + j] = _check_frac_bits(out[i + j] + _check_frac_bits(va * vb))
    return _trim_frac_poly(out)


def _eval_frac_poly_sign(poly: list[Fraction], x: Fraction) -> int:
    acc = Fraction(0)
    for coeff in reversed(poly):
        acc = _check_frac_bits(_check_frac_bits(acc * x) + coeff)
    return 1 if acc > 0 else (-1 if acc < 0 else 0)


def _neg_rem_frac_poly(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    rem = list(a)
    deg_b = len(b) - 1
    lead_b = b[-1]
    while len(rem) - 1 >= deg_b and not (len(rem) == 1 and rem[0] == 0):
        shift = (len(rem) - 1) - deg_b
        factor = _check_frac_bits(rem[-1] / lead_b)
        rem.pop()
        for j in range(deg_b):
            rem[shift + j] = _check_frac_bits(rem[shift + j] - _check_frac_bits(factor * b[j]))
        rem = _trim_frac_poly(rem)
    if len(rem) == 1 and rem[0] == 0:
        return [Fraction(0)]
    scale = abs(rem[-1])
    return [_check_frac_bits(-c / scale) for c in rem]


def _count_variations(signs: list[int]) -> int:
    nz = [s for s in signs if s != 0]
    return sum(1 for s0, s1 in zip(nz, nz[1:]) if s0 != s1)


def _verify_frac_sturm_positivity(poly: list[Fraction], c_lo: Fraction, c_hi: Fraction, claim: dict) -> bool:
    if not isinstance(claim, dict):
        return False
    for k in ('variations_lo', 'variations_hi', 'roots_open_interval', 'sign_lo', 'sign_hi'):
        if type(claim.get(k)) is not int:
            return False
    poly = _trim_frac_poly(poly)
    if len(poly) == 1 and poly[0] == 0:
        return False
    s_lo = _eval_frac_poly_sign(poly, c_lo)
    s_hi = _eval_frac_poly_sign(poly, c_hi)
    if s_lo != 1 or s_hi != 1:
        return False
    signs_lo = [s_lo]
    signs_hi = [s_hi]
    if len(poly) > 1:
        deriv = _trim_frac_poly([_check_frac_bits(Fraction(i) * poly[i]) for i in range(1, len(poly))])
        scale_d = abs(deriv[-1])
        if scale_d > 0:
            deriv = [_check_frac_bits(c / scale_d) for c in deriv]
        cur_a = poly
        cur_b = deriv
        while not (len(cur_b) == 1 and cur_b[0] == 0):
            signs_lo.append(_eval_frac_poly_sign(cur_b, c_lo))
            signs_hi.append(_eval_frac_poly_sign(cur_b, c_hi))
            cur_a, cur_b = cur_b, _neg_rem_frac_poly(cur_a, cur_b)
    v_lo = _count_variations(signs_lo)
    v_hi = _count_variations(signs_hi)
    if v_lo != v_hi:
        return False
    return (
        claim['variations_lo'] == v_lo
        and claim['variations_hi'] == v_hi
        and claim['roots_open_interval'] == 0
        and claim['sign_lo'] == 1
        and claim['sign_hi'] == 1
    )


def _verify_band_sturm(
    quads: list[tuple[int, int, int, int, int, int]],
    c_lo: Fraction,
    c_hi: Fraction,
    min_gain: float | None,
    max_gain: float | None,
    c_band: dict,
) -> bool:
    if len(quads) > _MAX_STURM_SECTIONS or c_lo >= c_hi or 'cover' in c_band:
        return False
    sturm_claims = c_band.get('sturm')
    if not isinstance(sturm_claims, dict):
        return False
    expected_keys = set()
    if max_gain is not None:
        expected_keys.add('max_gain')
    if min_gain is not None:
        expected_keys.add('min_gain')
    if set(sturm_claims.keys()) != expected_keys:
        return False

    num_poly = [Fraction(1)]
    den_poly = [Fraction(1)]
    for n0, n1, n2, d0, d1, d2 in quads:
        num_poly = _mul_frac_poly(num_poly, [Fraction(n0), Fraction(n1), Fraction(n2)])
        den_poly = _mul_frac_poly(den_poly, [Fraction(d0), Fraction(d1), Fraction(d2)])

    if max_gain is not None:
        g_max = Fraction(*max_gain.as_integer_ratio())
        g_max2 = g_max * g_max
        sz = max(len(num_poly), len(den_poly))
        p_max = _trim_frac_poly([
            _check_frac_bits(
                _check_frac_bits(g_max2 * (den_poly[i] if i < len(den_poly) else Fraction(0)))
                - (num_poly[i] if i < len(num_poly) else Fraction(0))
            )
            for i in range(sz)
        ])
        if not _verify_frac_sturm_positivity(p_max, c_lo, c_hi, sturm_claims['max_gain']):
            return False

    if min_gain is not None:
        g_min = Fraction(*min_gain.as_integer_ratio())
        if g_min == 0:
            p_min = num_poly
        else:
            g_min2 = g_min * g_min
            sz = max(len(num_poly), len(den_poly))
            p_min = _trim_frac_poly([
                _check_frac_bits(
                    (num_poly[i] if i < len(num_poly) else Fraction(0))
                    - _check_frac_bits(g_min2 * (den_poly[i] if i < len(den_poly) else Fraction(0)))
                )
                for i in range(sz)
            ])
        if not _verify_frac_sturm_positivity(p_min, c_lo, c_hi, sturm_claims['min_gain']):
            return False

    return True


def _verify_band_cover(
    quads: list[tuple[int, int, int, int, int, int]],
    c_lo: Fraction,
    c_hi: Fraction,
    min_gain: float | None,
    max_gain: float | None,
    cover: list,
) -> bool:
    if not isinstance(cover, list) or not 1 <= len(cover) <= _MAX_COVER_LEAVES:
        return False

    min_pair = None
    if min_gain is not None:
        pm, qm = min_gain.as_integer_ratio()
        min_pair = (pm * pm, qm * qm)
    max_pair = None
    if max_gain is not None:
        px, qx = max_gain.as_integer_ratio()
        max_pair = (px * px, qx * qx)

    if c_lo == c_hi:
        if cover != [[0, 0]]:
            return False
        u = c_lo.numerator
        w = c_lo.denominator
        w2, uw, u2 = w * w, u * w, u * u
        pn, pd = 1, 1
        for n0, n1, n2, d0, d1, d2 in quads:
            dv = d0 * w2 + d1 * uw + d2 * u2
            if dv <= 0:
                return False
            pn *= n0 * w2 + n1 * uw + n2 * u2
            pd *= dv
        if max_pair is not None and max_pair[1] * pn >= max_pair[0] * pd:
            return False
        if min_pair is not None and min_pair[1] * pn <= min_pair[0] * pd:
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

    # Verify non-overlapping partition of [0, 1]
    intervals = sorted((idx << (max_depth - depth), (idx + 1) << (max_depth - depth)) for idx, depth in parsed_leaves)
    cursor = 0
    for start, end in intervals:
        if start != cursor:
            return False
        cursor = end
    if cursor != (1 << max_depth):
        return False

    common_den = lcm(c_lo.denominator, c_hi.denominator)
    a_int = c_lo.numerator * (common_den // c_lo.denominator)
    b_int = c_hi.numerator * (common_den // c_hi.denominator)
    delta = b_int - a_int

    for idx, depth in parsed_leaves:
        w = common_den << depth
        u0 = (a_int << depth) + idx * delta
        u1 = u0 + delta
        m_sum = u0 + u1

        w2 = w * w
        two_w2 = 2 * w2
        u0_w = u0 * w
        u1_w = u1 * w
        m_w = m_sum * w
        u0_2 = u0 * u0
        u1_2 = u1 * u1
        two_u0_u1 = 2 * u0 * u1

        prod_un, prod_ld = 1, 1
        prod_ln, prod_ud = 1, 1

        for n0, n1, n2, d0, d1, d2 in quads:
            bd0 = 2 * (d0 * w2 + d1 * u0_w + d2 * u0_2)
            bd1 = d0 * two_w2 + d1 * m_w + d2 * two_u0_u1
            bd2 = 2 * (d0 * w2 + d1 * u1_w + d2 * u1_2)
            low_d = min(bd0, bd1, bd2)
            high_d = max(bd0, bd1, bd2)
            if low_d <= 0 or high_d <= 0:
                return False

            bn0 = 2 * (n0 * w2 + n1 * u0_w + n2 * u0_2)
            bn1 = n0 * two_w2 + n1 * m_w + n2 * two_u0_u1
            bn2 = 2 * (n0 * w2 + n1 * u1_w + n2 * u1_2)

            if max_pair is not None:
                prod_un *= max(0, bn0, bn1, bn2)
                prod_ld *= low_d
            if min_pair is not None:
                low_n = min(bn0, bn1, bn2)
                if low_n <= 0:
                    return False
                prod_ln *= low_n
                prod_ud *= high_d

        if max_pair is not None and max_pair[1] * prod_un >= max_pair[0] * prod_ld:
            return False
        if min_pair is not None and min_pair[1] * prod_ln <= min_pair[0] * prod_ud:
            return False

    return True


def verify_mask_certificate(
    certificate: dict,
    sections,
    bands,
    *,
    sample_rate_hz: float,
    precision: str = 'float64',
) -> bool:
    """Independently verify a `dexted-dsp/mask/v1` PASS certificate."""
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
        if precision not in ('float32', 'float64') or certificate.get('precision') != precision:
            return False
        if isinstance(sample_rate_hz, bool) or not isinstance(sample_rate_hz, (int, float)):
            return False
        fs = float(sample_rate_hz)
        if not math.isfinite(fs) or fs <= 0.0 or certificate.get('sample_rate_hz_hex') != fs.hex():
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

        from dexted_dsp.certification.mask import BandSpec
        if isinstance(bands, BandSpec):
            band_list = [bands]
        elif isinstance(bands, (list, tuple)) and bands:
            band_list = [b if isinstance(b, BandSpec) else BandSpec.from_dict(b) for b in bands]
        else:
            return False

        cert_bands = certificate.get('bands')
        if not isinstance(cert_bands, list) or len(cert_bands) != len(band_list):
            return False

        digest_payload = {
            'model': 'fixed-real-lti-sos-mask',
            'precision': precision,
            'sample_rate_hz_hex': fs.hex(),
            'sections_hex': expected_sections_hex,
            'bands': [
                {
                    'low_hz_hex': b.low_hz.hex(),
                    'high_hz_hex': b.high_hz.hex(),
                    'min_gain_hex': None if b.min_gain is None else b.min_gain.hex(),
                    'max_gain_hex': None if b.max_gain is None else b.max_gain.hex(),
                }
                for b in band_list
            ],
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
        ).hexdigest()
        if certificate.get('input_digest') != expected_digest:
            return False

        quads = _reconstruct_quadratics(rows)
        if quads is None:
            return False

        for idx, (spec, c_band) in enumerate(zip(band_list, cert_bands)):
            if not isinstance(c_band, dict) or c_band.get('index') != idx:
                return False
            if (
                c_band.get('low_hz_hex') != spec.low_hz.hex()
                or c_band.get('high_hz_hex') != spec.high_hz.hex()
                or c_band.get('min_gain_hex') != (None if spec.min_gain is None else spec.min_gain.hex())
                or c_band.get('max_gain_hex') != (None if spec.max_gain is None else spec.max_gain.hex())
            ):
                return False

            cert_lo = _parse_rational_str(c_band.get('cos_lo_rational'))
            cert_hi = _parse_rational_str(c_band.get('cos_hi_rational'))
            if cert_lo is None or cert_hi is None:
                return False
            if cert_lo < -1 or cert_hi > 1 or cert_lo > cert_hi:
                return False

            # Independently confirm that [cert_lo, cert_hi] encloses the true cosine interval!
            v_bracket = _verifier_hz_cos_bracket(spec.low_hz, spec.high_hz, fs)
            if v_bracket is None:
                return False
            v_lo, v_hi = v_bracket
            # Wait: cert_lo must be <= true cos(high_hz), and v_hi is >= true cos(low_hz).
            #Wait: v_lo is a slightly tighter 10^-50 lower bound on cos(high_hz), whereas cert_lo
            # was quantized outward to 2^-64 (~5.4e-20), so cert_lo <= v_hi AND let's verify cert_lo <= cos_upper(high_hz)!
            f_lo = Fraction(*spec.low_hz.as_integer_ratio())
            f_hi = Fraction(*spec.high_hz.as_integer_ratio())
            f_fs = Fraction(*fs.as_integer_ratio())
            _, cos_hi_upper = _verifier_cos_bounds((2 * f_hi) / f_fs)
            cos_lo_lower, _ = _verifier_cos_bounds((2 * f_lo) / f_fs)
            # Necessary & sufficient outwardness against 10^-50 enclosure:
            # Since true cos(high_hz) in [v_lo, cos_hi_upper], if cert_lo <= v_lo, then cert_lo <= true cos(high_hz)!
            # Since true cos(low_hz) in [cos_lo_lower, v_hi], if cert_hi >= v_hi, then cert_hi >= true cos(low_hz)!
            if cert_lo > v_lo or cert_hi < v_hi:
                return False

            proof_kind = c_band.get('proof_kind', 'bernstein')
            if proof_kind == 'sturm':
                if not _verify_band_sturm(quads, cert_lo, cert_hi, spec.min_gain, spec.max_gain, c_band):
                    return False
            elif proof_kind == 'bernstein':
                if not _verify_band_cover(quads, cert_lo, cert_hi, spec.min_gain, spec.max_gain, c_band.get('cover')):
                    return False
            else:
                return False

        return True
    except (TypeError, ValueError, KeyError, ArithmeticError, OverflowError):
        return False
