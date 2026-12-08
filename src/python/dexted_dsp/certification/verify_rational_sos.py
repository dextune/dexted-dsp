"""Independent serialized-proof verifier for `dexted-dsp/rational-sos/v1`.

Shares zero polynomial-conversion, root-finding, Gram-projection, or LDL*
factorization code with `dexted_dsp.certification.rational_sos`. Reconstructs
the target gap polynomial Q(c) directly in monomial basis over `Fraction`,
checks strict Schur denominator stability of every section, verifies strict
unit-lower-triangular structure and weight positivity (D0 > 0, D1 >= 0),
expands the Chebyshev-basis sum of squares directly into monomial polynomials,
and checks exact polynomial equality up to a strictly positive rational scale.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json

from dexted_dsp.filters.model import Biquad, coerce_sos, positive_gamma

_EXPECTED_SCHEMA = 'dexted-dsp/rational-sos/v1'
_EXPECTED_METHOD = 'chebyshev-ldl-rational-sos'
_EXPECTED_BASIS = 'chebyshev_T'
_EXPECTED_SCOPE = (
    'fixed real LTI cascade; exact represented coefficients; strict Schur denominators; '
    'rational sum-of-squares positivity on [-1, 1]; no runtime-roundoff guarantee'
)
_EXPECTED_FIELDS = frozenset({
    'schema',
    'method',
    'status',
    'certified',
    'strict',
    'denominator_stable',
    'precision',
    'input_digest',
    'max_gain_hex',
    'sections_hex',
    'degree',
    'half_degree',
    'basis',
    'scope',
    'L0',
    'D0',
    'L1',
    'D1',
})
_MAX_SECTIONS = 16
_MAX_DEGREE = 32
_MAX_HALF_DEGREE = 16
_MAX_DECIMAL_DIGITS = 4_000


def _parse_exact_rational(token, max_bits: int) -> Fraction | None:
    """Parse canonical 'num/den' ASCII string under strict syntax and bit caps."""
    if type(token) is not str:
        return None
    slash = token.find('/')
    if slash <= 0 or slash != token.rfind('/') or slash == len(token) - 1:
        return None
    num_s = token[:slash]
    den_s = token[slash + 1 :]
    if len(num_s) > _MAX_DECIMAL_DIGITS + 1 or len(den_s) > _MAX_DECIMAL_DIGITS:
        return None
    if num_s[0] == '-':
        num_digits = num_s[1:]
        if not num_digits or num_digits == '0':
            return None
    else:
        num_digits = num_s
    if not num_digits.isascii() or not num_digits.isdigit():
        return None
    if len(num_digits) > 1 and num_digits[0] == '0':
        return None
    if not den_s.isascii() or not den_s.isdigit() or den_s[0] == '0':
        return None
    num = int(num_s)
    den = int(den_s)
    if den <= 0:
        return None
    if abs(num).bit_length() > max_bits or den.bit_length() > max_bits:
        return None
    return Fraction(num, den)


def _trim_mono(poly: list[Fraction]) -> list[Fraction]:
    out = list(poly)
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def _mul_mono(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai:
            for j, bj in enumerate(b):
                if bj:
                    out[i + j] += ai * bj
    return _trim_mono(out)


def _add_scaled_mono(acc: list[Fraction], poly: list[Fraction], weight: Fraction) -> None:
    if not weight:
        return
    if len(poly) > len(acc):
        acc.extend([Fraction(0)] * (len(poly) - len(acc)))
    for idx, coeff in enumerate(poly):
        if coeff:
            acc[idx] += weight * coeff


def _build_chebyshev_monomials(max_deg: int) -> list[list[Fraction]]:
    """Build T_0(c), ..., T_{max_deg}(c) independently in monomial basis."""
    basis: list[list[Fraction]] = [[Fraction(1)]]
    if max_deg >= 1:
        basis.append([Fraction(0), Fraction(1)])
    for k in range(2, max_deg + 1):
        prev1 = basis[k - 1]
        prev2 = basis[k - 2]
        cur = [Fraction(0)] * (k + 1)
        for idx, coeff in enumerate(prev1):
            if coeff:
                cur[idx + 1] += 2 * coeff
        for idx, coeff in enumerate(prev2):
            if coeff:
                cur[idx] -= coeff
        basis.append(cur)
    return basis


def _coerce_expected_sections(sections, precision: str) -> tuple[Biquad, ...] | None:
    if precision not in ('float32', 'float64'):
        return None
    if isinstance(sections, Biquad):
        rows = (sections,)
    elif isinstance(sections, (list, tuple)) and sections and all(isinstance(s, Biquad) for s in sections):
        rows = tuple(sections)
    else:
        rows = coerce_sos(sections, precision=precision)
    if not 1 <= len(rows) <= _MAX_SECTIONS:
        return None
    if precision == 'float32':
        for row in rows:
            rounded = Biquad.from_coefficients(row.coefficients, precision='float32')
            if rounded.hex_coefficients() != row.hex_coefficients():
                return None
    return rows


def _parse_unit_lower_matrix(raw, size: int, max_bits: int) -> list[list[Fraction]] | None:
    if type(raw) is not list or len(raw) != size:
        return None
    mat: list[list[Fraction]] = []
    for r, row in enumerate(raw):
        if type(row) is not list or len(row) != size:
            return None
        parsed_row: list[Fraction] = []
        for c, token in enumerate(row):
            val = _parse_exact_rational(token, max_bits)
            if val is None:
                return None
            if c > r and val != 0:
                return None
            if c == r and val != 1:
                return None
            parsed_row.append(val)
        mat.append(parsed_row)
    return mat


def _parse_weight_vector(
    raw,
    size: int,
    *,
    strict_positive: bool,
    max_bits: int,
) -> list[Fraction] | None:
    if type(raw) is not list or len(raw) != size:
        return None
    vec: list[Fraction] = []
    for token in raw:
        val = _parse_exact_rational(token, max_bits)
        if val is None:
            return None
        if strict_positive:
            if val <= 0:
                return None
        else:
            if val < 0:
                return None
        vec.append(val)
    return vec


def verify_rational_sos_certificate(
    certificate: dict,
    sections,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
    max_rational_bits: int = 16_384,
) -> bool:
    """Independently verify a `dexted-dsp/rational-sos/v1` positivity certificate."""
    try:
        if type(certificate) is not dict or set(certificate.keys()) != _EXPECTED_FIELDS:
            return False
        if type(max_rational_bits) is not int or not 64 <= max_rational_bits <= 65_536:
            return False
        if precision not in ('float32', 'float64'):
            return False

        rows = _coerce_expected_sections(sections, precision)
        if rows is None:
            return False
        gamma = positive_gamma(max_gain)

        if (
            certificate['schema'] != _EXPECTED_SCHEMA
            or certificate['method'] != _EXPECTED_METHOD
            or certificate['status'] != 'certified'
            or certificate['certified'] is not True
            or certificate['strict'] is not True
            or certificate['denominator_stable'] is not True
            or certificate['precision'] != precision
            or certificate['basis'] != _EXPECTED_BASIS
            or certificate['scope'] != _EXPECTED_SCOPE
        ):
            return False

        expected_sections_hex = [row.hex_coefficients() for row in rows]
        if certificate['max_gain_hex'] != gamma.hex():
            return False
        if certificate['sections_hex'] != expected_sections_hex:
            return False

        digest_payload = {
            'gamma_hex': gamma.hex(),
            'model': 'fixed-real-lti-sos',
            'precision': precision,
            'sections_hex': expected_sections_hex,
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('ascii')
        ).hexdigest()
        if certificate['input_digest'] != expected_digest:
            return False

        degree = certificate['degree']
        half_degree = certificate['half_degree']
        if type(degree) is not int or type(half_degree) is not int:
            return False
        if not 0 <= degree <= _MAX_DEGREE or not 0 <= half_degree <= _MAX_HALF_DEGREE:
            return False
        if half_degree != (degree + 1) // 2:
            return False

        # Reconstruct target gap polynomial Q(c) directly in monomial basis over Fraction
        # while enforcing strict Schur denominator stability on every section.
        num_poly = [Fraction(1)]
        den_poly = [Fraction(1)]
        for row in rows:
            b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
            if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
                return False
            sec_num = [
                (b0 - b2) * (b0 - b2) + b1 * b1,
                2 * b1 * (b0 + b2),
                4 * b0 * b2,
            ]
            sec_den = [
                (1 - a2) * (1 - a2) + a1 * a1,
                2 * a1 * (1 + a2),
                4 * a2,
            ]
            num_poly = _mul_mono(num_poly, _trim_mono(sec_num))
            den_poly = _mul_mono(den_poly, _trim_mono(sec_den))

        gamma_f = Fraction(*gamma.as_integer_ratio())
        gamma_sq = gamma_f * gamma_f
        q_len = max(len(num_poly), len(den_poly))
        q_target = [
            gamma_sq * (den_poly[k] if k < len(den_poly) else Fraction(0))
            - (num_poly[k] if k < len(num_poly) else Fraction(0))
            for k in range(q_len)
        ]
        q_target = _trim_mono(q_target)
        if q_target == [Fraction(0)] or len(q_target) - 1 != degree:
            return False

        # Parse matrices and weight vectors under strict shape and sign rules.
        n0 = half_degree + 1
        n1 = half_degree
        l0 = _parse_unit_lower_matrix(certificate['L0'], n0, max_rational_bits)
        d0 = _parse_weight_vector(certificate['D0'], n0, strict_positive=True, max_bits=max_rational_bits)
        l1 = _parse_unit_lower_matrix(certificate['L1'], n1, max_rational_bits)
        d1 = _parse_weight_vector(certificate['D1'], n1, strict_positive=False, max_bits=max_rational_bits)
        if l0 is None or d0 is None or l1 is None or d1 is None:
            return False

        cheb_basis = _build_chebyshev_monomials(half_degree)

        # Accumulate sum_{i=0}^d D0[i] * p_i(c)^2
        sos_poly = [Fraction(0)] * (2 * half_degree + 1)
        for i in range(n0):
            p_i = [Fraction(0)] * (half_degree + 1)
            for k in range(i, n0):
                coeff = l0[k][i]
                if coeff:
                    _add_scaled_mono(p_i, cheb_basis[k], coeff)
            p_i = _trim_mono(p_i)
            _add_scaled_mono(sos_poly, _mul_mono(p_i, p_i), d0[i])

        # Accumulate (1 - c^2) * sum_{j=0}^{d-1} D1[j] * q_j(c)^2
        if n1 > 0:
            s1_poly = [Fraction(0)] * max(1, 2 * half_degree - 1)
            for j in range(n1):
                if d1[j] == 0:
                    continue
                q_j = [Fraction(0)] * half_degree
                for k in range(j, n1):
                    coeff = l1[k][j]
                    if coeff:
                        _add_scaled_mono(q_j, cheb_basis[k], coeff)
                q_j = _trim_mono(q_j)
                _add_scaled_mono(s1_poly, _mul_mono(q_j, q_j), d1[j])
            s1_poly = _trim_mono(s1_poly)
            if s1_poly != [Fraction(0)]:
                weighted = _mul_mono([Fraction(1), Fraction(0), Fraction(-1)], s1_poly)
                _add_scaled_mono(sos_poly, weighted, Fraction(1))

        sos_poly = _trim_mono(sos_poly)
        if len(sos_poly) != len(q_target):
            return False

        lead_target = q_target[-1]
        lead_sos = sos_poly[-1]
        if lead_target == 0 or lead_sos == 0:
            return False
        scale = lead_sos / lead_target
        if scale <= 0:
            return False

        return all(sos_poly[k] == scale * q_target[k] for k in range(len(q_target)))
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError, ArithmeticError, MemoryError):
        return False
