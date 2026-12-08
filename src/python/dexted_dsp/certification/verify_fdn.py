"""Independent serialized-proof verifier for `dexted-dsp/fdn/v1` certificates.

Shares zero LDL^T or operator-norm search code with `dexted_dsp.certification.fdn`.
Independently validates input bindings (including IEEE-754 signed zeros), checks
unit-lower-triangular L and nonnegative diagonal D, verifies the exact rational
matrix identity L diag(D) L^T == gamma_U^2 I_N - U^T U entry by entry, checks
gamma_U * gamma_i <= 1 in exact Fraction arithmetic, and invokes
`verify_partitioned_cascade` on every absorption channel's embedded proof.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import re

from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
from dexted_dsp.filters.model import Biquad, coerce_sos, finite_float

_EXPECTED_SCHEMA = 'dexted-dsp/fdn/v1'
_EXPECTED_METHOD = 'exact-ldl-small-gain-fdn'
_EXPECTED_SCOPE = (
    'fixed real linear FDN; delay-independent small-gain BIBO stability; '
    'no runtime-roundoff or clipping guarantee'
)
_MAX_CHANNELS = 16
_MAX_CHANNEL_SECTIONS = 16
_MAX_RATIONAL_DIGITS = 4_000
_MAX_RATIONAL_BITS = 65_536
_RATIONAL_RE = re.compile(r'^-?[0-9]{1,4000}/[1-9][0-9]{0,3999}$')

_CERT_FIELDS = {
    'schema',
    'method',
    'status',
    'certified',
    'strict',
    'denominator_stable',
    'precision',
    'channel_count',
    'mixing_matrix_hex',
    'channels_sections_hex',
    'input_digest',
    'gamma_u_rational',
    'ldl_l',
    'ldl_d',
    'channels',
    'scope',
}


def _within_bits(value: Fraction) -> bool:
    return (
        abs(value.numerator).bit_length() <= _MAX_RATIONAL_BITS
        and value.denominator.bit_length() <= _MAX_RATIONAL_BITS
    )


def _parse_rational(token) -> Fraction | None:
    if type(token) is not str or not _RATIONAL_RE.fullmatch(token):
        return None
    num_s, den_s = token.split('/', 1)
    if len(num_s.lstrip('-')) > _MAX_RATIONAL_DIGITS or len(den_s) > _MAX_RATIONAL_DIGITS:
        return None
    val = Fraction(int(num_s), int(den_s))
    if not _within_bits(val):
        return None
    return val


def _parse_matrix(mixing_matrix) -> tuple[tuple[float, ...], ...] | None:
    if isinstance(mixing_matrix, (str, bytes, dict)):
        return None
    try:
        rows_raw = list(mixing_matrix)
    except TypeError:
        return None
    n = len(rows_raw)
    if not 1 <= n <= _MAX_CHANNELS:
        return None
    rows: list[tuple[float, ...]] = []
    for row_raw in rows_raw:
        if isinstance(row_raw, (str, bytes, dict)):
            return None
        try:
            items = list(row_raw)
        except TypeError:
            return None
        if len(items) != n:
            return None
        rows.append(tuple(finite_float(v) for v in items))
    return tuple(rows)


def _parse_channels(
    absorption_channels,
    n_channels: int,
    precision: str,
) -> tuple[tuple[Biquad, ...], ...] | None:
    if isinstance(absorption_channels, (str, bytes, dict, Biquad)):
        return None
    try:
        raw_list = list(absorption_channels)
    except TypeError:
        return None
    if len(raw_list) != n_channels:
        return None
    out: list[tuple[Biquad, ...]] = []
    for ch in raw_list:
        if isinstance(ch, Biquad):
            rows = (ch,)
        elif isinstance(ch, (list, tuple)) and ch and all(isinstance(s, Biquad) for s in ch):
            rows = tuple(ch)
        else:
            rows = coerce_sos(ch, precision=precision)
        if not 1 <= len(rows) <= _MAX_CHANNEL_SECTIONS:
            return None
        if precision == 'float32':
            for row in rows:
                if Biquad.from_coefficients(row.coefficients, precision='float32').hex_coefficients() != row.hex_coefficients():
                    return None
        out.append(rows)
    return tuple(out)


def verify_fdn_certificate(
    certificate: dict,
    mixing_matrix,
    absorption_channels,
    *,
    precision: str = 'float64',
) -> bool:
    """Return True iff `certificate` is a valid `dexted-dsp/fdn/v1` PASS proof."""
    try:
        if type(precision) is not str or precision not in ('float32', 'float64'):
            return False
        if type(certificate) is not dict or set(certificate) != _CERT_FIELDS:
            return False

        u_rows = _parse_matrix(mixing_matrix)
        if u_rows is None:
            return False
        n = len(u_rows)
        channels = _parse_channels(absorption_channels, n, precision)
        if channels is None:
            return False

        expected_matrix_hex = [[v.hex() for v in row] for row in u_rows]
        expected_channels_hex = [[s.hex_coefficients() for s in ch] for ch in channels]
        digest_payload = {
            'model': 'fixed-real-linear-fdn',
            'precision': precision,
            'mixing_matrix_hex': expected_matrix_hex,
            'channels_sections_hex': expected_channels_hex,
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
        ).hexdigest()

        if (
            certificate['schema'] != _EXPECTED_SCHEMA
            or certificate['method'] != _EXPECTED_METHOD
            or certificate['status'] != 'certified'
            or certificate['certified'] is not True
            or certificate['strict'] is not True
            or certificate['denominator_stable'] is not True
            or certificate['precision'] != precision
            or type(certificate['channel_count']) is not int
            or certificate['channel_count'] != n
            or certificate['mixing_matrix_hex'] != expected_matrix_hex
            or certificate['channels_sections_hex'] != expected_channels_hex
            or certificate['input_digest'] != expected_digest
            or certificate['scope'] != _EXPECTED_SCOPE
        ):
            return False

        gamma_u = _parse_rational(certificate['gamma_u_rational'])
        if gamma_u is None or gamma_u <= 0:
            return False
        gamma_u_sq = gamma_u * gamma_u
        if not _within_bits(gamma_u_sq):
            return False

        # Parse and validate L (unit lower triangular) and D (>= 0)
        raw_l = certificate['ldl_l']
        raw_d = certificate['ldl_d']
        if type(raw_l) is not list or len(raw_l) != n:
            return False
        if type(raw_d) is not list or len(raw_d) != n:
            return False

        d_vec: list[Fraction] = []
        for token in raw_d:
            val = _parse_rational(token)
            if val is None or val < 0:
                return False
            d_vec.append(val)

        l_mat: list[list[Fraction]] = []
        for i, row_tokens in enumerate(raw_l):
            if type(row_tokens) is not list or len(row_tokens) != n:
                return False
            row_vals: list[Fraction] = []
            for j, token in enumerate(row_tokens):
                val = _parse_rational(token)
                if val is None:
                    return False
                if i == j and val != 1:
                    return False
                if j > i and val != 0:
                    return False
                row_vals.append(val)
            l_mat.append(row_vals)

        # Independently verify L diag(D) L^T == gamma_U^2 I_N - U^T U entry by entry
        u_frac = [[Fraction(*v.as_integer_ratio()) for v in row] for row in u_rows]
        for i in range(n):
            for j in range(i, n):
                gram_ij = Fraction(0)
                for k in range(n):
                    gram_ij += u_frac[k][i] * u_frac[k][j]
                expected_m = (gamma_u_sq - gram_ij) if i == j else -gram_ij
                if not _within_bits(expected_m):
                    return False

                recon_ij = Fraction(0)
                limit = i if i < j else j
                for k in range(limit + 1):
                    if d_vec[k] != 0 and l_mat[i][k] != 0 and l_mat[j][k] != 0:
                        recon_ij += l_mat[i][k] * d_vec[k] * l_mat[j][k]
                        if not _within_bits(recon_ij):
                            return False
                if recon_ij != expected_m:
                    return False

        # Verify each absorption channel's small-gain ceiling and embedded proof
        cert_channels = certificate['channels']
        if type(cert_channels) is not list or len(cert_channels) != n:
            return False

        for idx, item in enumerate(cert_channels):
            if type(item) is not dict or set(item) != {'channel', 'max_gain_hex', 'proof'}:
                return False
            if type(item['channel']) is not int or item['channel'] != idx:
                return False
            gamma_i_hex = item['max_gain_hex']
            if type(gamma_i_hex) is not str:
                return False
            gamma_i = float.fromhex(gamma_i_hex)
            if not math.isfinite(gamma_i) or gamma_i <= 0.0 or gamma_i.hex() != gamma_i_hex:
                return False
            gamma_i_frac = Fraction(*gamma_i.as_integer_ratio())
            if gamma_u * gamma_i_frac > 1:
                return False
            if not verify_partitioned_cascade(item['proof'], channels[idx], gamma_i, precision=precision):
                return False

        return True
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError, ArithmeticError, MemoryError):
        return False
