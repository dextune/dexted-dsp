"""Independent exact consumer for `dexted-dsp/cascade-partitioned/v1` proofs.

Does not import producer math from `partitioned.py`, `cascade.py`, or `hybrid.py`.
Independently reconstructs exact section quadratics from IEEE-754 integer ratios,
verifies strict Jury stability, checks full dyadic-tree cover invariants on [0, 1],
and checks the quadratic Bernstein product inequality on every cover interval.
Also exposes `_verify_cover_fraction` for differential unit testing against `Fraction`.
"""
from __future__ import annotations

from fractions import Fraction as F
import hashlib
import json
import math

from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.io.request import bounded_take

MAX_VERIFIED_PARTITIONED_SECTIONS = 64
_MAX_BITS = 262_144


def _within_int_bits(value: int) -> bool:
    return abs(value).bit_length() <= _MAX_BITS


def _within_frac_bits(value: F) -> bool:
    return (
        abs(value.numerator).bit_length() <= _MAX_BITS
        and value.denominator.bit_length() <= _MAX_BITS
    )


def _quad_square_frac(x: F, y: F, z: F) -> tuple[F, F, F]:
    return ((x - z) * (x - z) + y * y, F(2) * y * (x + z), F(4) * x * z)


def _bernstein_quad_bounds_frac(
    q: tuple[F, F, F],
    c_lo: F,
    c_mid: F,
    c_hi: F,
    c_prod: F,
) -> tuple[F, F]:
    q0, q1, q2 = q
    b0 = q0 + q1 * c_lo + q2 * (c_lo * c_lo)
    b1 = q0 + q1 * c_mid + q2 * c_prod
    b2 = q0 + q1 * c_hi + q2 * (c_hi * c_hi)
    return min(b0, b1, b2), max(b0, b1, b2)


def _verify_cover_fraction(
    rows: tuple[Biquad, ...],
    gamma: float,
    cover: list[list[int]],
) -> bool:
    """Reference pure-Fraction cover checker retained for differential testing."""
    section_polys: list[tuple[tuple[F, F, F], tuple[F, F, F]]] = []
    for row in rows:
        b0, b1, b2, a1, a2 = (F(v) for v in row.coefficients)
        if not all(_within_frac_bits(v) for v in (b0, b1, b2, a1, a2)):
            return False
        if (1 - abs(a2) <= 0) or (1 + a1 + a2 <= 0) or (1 - a1 + a2 <= 0):
            return False
        section_polys.append((_quad_square_frac(b0, b1, b2), _quad_square_frac(F(1), a1, a2)))

    gamma_f = F(gamma)
    gamma_sq = gamma_f * gamma_f
    if not (_within_frac_bits(gamma_f) and _within_frac_bits(gamma_sq)):
        return False

    intervals = sorted((F(i, 1 << d), F(i + 1, 1 << d)) for i, d in cover)
    last = F(0)
    zero, one, two = F(0), F(1), F(2)
    for lo, hi in intervals:
        if lo != last:
            return False
        c_lo = two * lo - one
        c_hi = two * hi - one
        c_mid = lo + hi - one
        c_prod = c_lo * c_hi
        prod_num = one
        prod_den = one
        for num_q, den_q in section_polys:
            den_low, _ = _bernstein_quad_bounds_frac(den_q, c_lo, c_mid, c_hi, c_prod)
            if den_low <= zero:
                return False
            _, num_high = _bernstein_quad_bounds_frac(num_q, c_lo, c_mid, c_hi, c_prod)
            if num_high < zero:
                num_high = zero
            prod_num *= num_high
            prod_den *= den_low
            if not (_within_frac_bits(prod_num) and _within_frac_bits(prod_den)):
                return False
        if not (prod_num < gamma_sq * prod_den):
            return False
        last = hi
    return last == one


def _independent_integer_sections(
    rows: tuple[Biquad, ...],
) -> list[tuple[int, int, int, int, int, int]] | None:
    """Independently build exact integer quadratic pairs using `float.as_integer_ratio`."""
    quads: list[tuple[int, int, int, int, int, int]] = []
    for row in rows:
        vals = row.coefficients
        if len(vals) != 5 or any(not math.isfinite(v) for v in vals):
            return None
        ratios = [float(v).as_integer_ratio() for v in vals]
        # IEEE-754 denominators are powers of two, so max denominator is their LCM.
        scale = max(den for _, den in ratios)
        b0, b1, b2, a1, a2 = (num * (scale // den) for num, den in ratios)
        if not ((scale - abs(a2) > 0) and (scale + a1 + a2 > 0) and (scale - a1 + a2 > 0)):
            return None
        n0 = (b0 - b2) ** 2 + b1 ** 2
        n1 = 2 * b1 * (b0 + b2)
        n2 = 4 * b0 * b2
        d0 = (scale - a2) ** 2 + a1 ** 2
        d1 = 2 * a1 * (scale + a2)
        d2 = 4 * scale * a2
        g = math.gcd(n0, n1, n2, d0, d1, d2)
        if g > 1:
            n0, n1, n2, d0, d1, d2 = (
                n0 // g, n1 // g, n2 // g, d0 // g, d1 // g, d2 // g
            )
        if not all(_within_int_bits(x) for x in (n0, n1, n2, d0, d1, d2)):
            return None
        quads.append((n0, n1, n2, d0, d1, d2))
    return quads


def verify_partitioned_cascade(
    report: dict,
    expected_sections,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
) -> bool:
    """Return True iff `report` is a valid partitioned whole-band PASS certificate."""
    try:
        rows = bounded_take(expected_sections, MAX_VERIFIED_PARTITIONED_SECTIONS, 'SOS sections')
        if not 1 <= len(rows) <= MAX_VERIFIED_PARTITIONED_SECTIONS:
            return False
        if any(not isinstance(s, Biquad) for s in rows):
            return False
        if type(precision) is not str or precision not in ('float32', 'float64'):
            return False
        if precision == 'float32':
            for row in rows:
                if Biquad.from_coefficients(row.coefficients, precision='float32').hex_coefficients() != row.hex_coefficients():
                    return False

        if type(report) is not dict:
            return False
        fields = {
            'schema', 'method', 'status', 'certified', 'strict', 'denominator_stable',
            'precision', 'section_count', 'max_gain_hex', 'sections_hex', 'input_digest',
            'nodes', 'max_depth', 'cover', 'scope',
        }
        if set(report) != fields:
            return False

        gamma = positive_gamma(max_gain)
        sections_hex = [row.hex_coefficients() for row in rows]
        digest_payload = {
            'model': 'fixed-real-lti-sos',
            'precision': precision,
            'sections_hex': sections_hex,
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
        ).hexdigest()

        if (
            report['schema'] != 'dexted-dsp/cascade-partitioned/v1'
            or report['method'] not in ('dyadic-quadratic-bernstein-product',
                                         'dyadic-quadratic-bernstein-ratios')
            or report['status'] != 'certified'
            or report['certified'] is not True
            or report['strict'] is not True
            or report['denominator_stable'] is not True
            or report['precision'] != precision
            or type(report['section_count']) is not int
            or report['section_count'] != len(rows)
            or report['sections_hex'] != sections_hex
            or report['max_gain_hex'] != gamma.hex()
            or report['input_digest'] != expected_digest
            or report['scope'] != 'fixed real LTI cascade; all section denominators stable; no runtime-roundoff guarantee'
        ):
            return False

        nodes = report['nodes']
        md = report['max_depth']
        if type(nodes) is not int or not 1 <= nodes <= 100_000:
            return False
        if type(md) is not int or not 0 <= md <= 128:
            return False

        cover = report['cover']
        if type(cover) is not list or not 1 <= len(cover) <= min(nodes, 50_000):
            return False
        for item in cover:
            if type(item) is not list or len(item) != 2:
                return False
            idx, depth = item
            if type(idx) is not int or type(depth) is not int or not 0 <= depth <= md:
                return False
            if idx < 0 or idx.bit_length() > depth or idx >= (1 << depth):
                return False

        if nodes != 2 * len(cover) - 1 or md != max(d for _, d in cover):
            return False

        quads = _independent_integer_sections(rows)
        if quads is None:
            return False

        pg, qg = float(gamma).as_integer_ratio()
        p_g2, q_g2 = pg * pg, qg * qg
        if not (_within_int_bits(p_g2) and _within_int_bits(q_g2)):
            return False

        # Sort dyadic leaves at common denominator 2^md to verify exact partition of [0, 1] without Fraction overhead
        scale_md = 1 << md
        ordered = sorted((idx << (md - depth), (idx + 1) << (md - depth), idx, depth) for idx, depth in cover)
        cursor = 0
        for start_scaled, end_scaled, idx, depth in ordered:
            if start_scaled != cursor:
                return False
            cursor = end_scaled

            w = 1 << depth
            c0 = 2 * idx - w
            cm = c0 + 1
            c1 = c0 + 2
            w2 = w * w
            c0_w, cm_w, c1_w = c0 * w, cm * w, c1 * w
            c0_2, c1_2, c0_c1 = c0 * c0, c1 * c1, c0 * c1

            lhs = q_g2
            rhs = p_g2
            for n0, n1, n2, d0, d1, d2 in quads:
                d_b0 = d0 * w2 + d1 * c0_w + d2 * c0_2
                d_b1 = d0 * w2 + d1 * cm_w + d2 * c0_c1
                d_b2 = d0 * w2 + d1 * c1_w + d2 * c1_2
                d_min = d_b0 if d_b0 < d_b1 else d_b1
                if d_b2 < d_min:
                    d_min = d_b2
                if d_min <= 0:
                    return False

                n_b0 = n0 * w2 + n1 * c0_w + n2 * c0_2
                n_b1 = n0 * w2 + n1 * cm_w + n2 * c0_c1
                n_b2 = n0 * w2 + n1 * c1_w + n2 * c1_2
                if report['method'] == 'dyadic-quadratic-bernstein-ratios':
                    # Find a supporting ratio t/s with t*d_i >= s*n_i
                    # at all three Bernstein controls, including the middle.
                    pairs = ((n_b2, d_b2), (n_b1, d_b1), (n_b0, d_b0))
                    n_max, d_min = next((t, s) for t, s in pairs
                                        if all(t*d >= s*n for n, d in pairs))
                    if n_max < 0:
                        return False
                else:
                    n_max = max(0, n_b0, n_b1, n_b2)
                lhs *= n_max
                rhs *= d_min
                if not (_within_int_bits(lhs) and _within_int_bits(rhs)):
                    return False
            if not (lhs < rhs):
                return False

        return cursor == scale_md
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError, ArithmeticError, MemoryError, StopIteration):
        return False
