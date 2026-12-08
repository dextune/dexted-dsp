"""Exact zero-dependency Feedback Delay Network (FDN) stability certification.

Certifies delay-independent strict BIBO stability of an N-channel linear FDN
(1 <= N <= 16) with real mixing matrix U and diagonal per-channel SOS
absorption filters Gamma(z) = diag(g_1(z), ..., g_N(z)) via:
1. An exact rational LDL^T Gram witness L diag(D) L^T = gamma_U^2 I_N - U^T U
   with unit-lower-triangular L and D >= 0, proving ||U||_2 <= gamma_U.
2. Independent whole-band partitioned SOS proofs sup_w |g_i(e^iw)| < gamma_i
   with strict Jury stability on every section and gamma_U * gamma_i <= 1.

Every positive decision from `check_fdn` passes the independently implemented
serialized-proof verifier `verify_fdn_certificate` before reporting
`verified = True`.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import sys

from dexted_dsp.certification.gate import CheckResult
from dexted_dsp.certification.partitioned import (
    certify_partitioned_cascade,
    partitioned_verdict_fraction,
)
from dexted_dsp.filters.model import Biquad, coerce_sos, finite_float
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_json_object

SCHEMA = 'dexted-dsp/fdn/v1'
METHOD = 'exact-ldl-small-gain-fdn'
SCOPE = (
    'fixed real linear FDN; delay-independent small-gain BIBO stability; '
    'no runtime-roundoff or clipping guarantee'
)

MAX_FDN_CHANNELS = 16
MAX_CHANNEL_SECTIONS = 16
_MAX_RATIONAL_BITS = 13_000
_MAX_RATIONAL_DIGITS = 4_000


def _within_rational_budget(value: Fraction) -> bool:
    return (
        abs(value.numerator).bit_length() <= _MAX_RATIONAL_BITS
        and value.denominator.bit_length() <= _MAX_RATIONAL_BITS
    )


def _format_rational(value: Fraction) -> str | None:
    if not _within_rational_budget(value):
        return None
    num_s = str(value.numerator)
    den_s = str(value.denominator)
    if len(num_s) > _MAX_RATIONAL_DIGITS or len(den_s) > _MAX_RATIONAL_DIGITS:
        return None
    return f'{num_s}/{den_s}'


def _coerce_mixing_matrix(mixing_matrix) -> tuple[tuple[float, ...], ...]:
    if isinstance(mixing_matrix, (str, bytes, dict)):
        raise ValueError('mixing_matrix must be a non-empty square sequence of real numbers')
    try:
        rows_raw = list(mixing_matrix)
    except TypeError as exc:
        raise ValueError('mixing_matrix must be a square sequence of sequences') from exc
    n = len(rows_raw)
    if not 1 <= n <= MAX_FDN_CHANNELS:
        raise ValueError(f'mixing_matrix dimension must be in 1..{MAX_FDN_CHANNELS}')
    rows: list[tuple[float, ...]] = []
    for r_idx, row_raw in enumerate(rows_raw):
        if isinstance(row_raw, (str, bytes, dict)):
            raise ValueError(f'mixing_matrix row {r_idx} must be a numeric sequence')
        try:
            items = list(row_raw)
        except TypeError as exc:
            raise ValueError(f'mixing_matrix row {r_idx} must be a sequence') from exc
        if len(items) != n:
            raise ValueError(f'mixing_matrix row {r_idx} must have length {n}')
        rows.append(tuple(finite_float(v) for v in items))
    return tuple(rows)


def _coerce_channel_sos(channel, precision: str) -> tuple[Biquad, ...]:
    if type(precision) is not str or precision not in ('float32', 'float64'):
        raise ValueError("precision must be 'float32' or 'float64'")
    if isinstance(channel, Biquad):
        rows = (channel,)
    elif isinstance(channel, (list, tuple)) and channel and all(isinstance(s, Biquad) for s in channel):
        rows = tuple(channel)
    else:
        rows = coerce_sos(channel, precision=precision)
    if not 1 <= len(rows) <= MAX_CHANNEL_SECTIONS:
        raise ValueError(f'each absorption channel must have 1..{MAX_CHANNEL_SECTIONS} sections')
    if precision == 'float32':
        for row in rows:
            rounded = Biquad.from_coefficients(row.coefficients, precision='float32')
            if rounded.hex_coefficients() != row.hex_coefficients():
                raise ValueError('channel coefficients are not rounded to float32')
    return rows


def _coerce_absorption_channels(
    absorption_channels,
    n_channels: int,
    precision: str,
) -> tuple[tuple[Biquad, ...], ...]:
    if isinstance(absorption_channels, (str, bytes, dict, Biquad)):
        raise ValueError('absorption_channels must be a sequence of per-channel SOS cascades')
    try:
        raw_list = list(absorption_channels)
    except TypeError as exc:
        raise ValueError('absorption_channels must be a sequence') from exc
    if len(raw_list) != n_channels:
        raise ValueError(
            f'absorption_channels length ({len(raw_list)}) must match mixing_matrix size ({n_channels})'
        )
    return tuple(_coerce_channel_sos(ch, precision) for ch in raw_list)


def _fdn_digest(
    matrix_hex: list[list[str]],
    channels_hex: list[list[list[str]]],
    precision: str,
) -> str:
    payload = {
        'model': 'fixed-real-linear-fdn',
        'precision': precision,
        'mixing_matrix_hex': matrix_hex,
        'channels_sections_hex': channels_hex,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def _gram_matrix_exact(u_rows: tuple[tuple[float, ...], ...]) -> list[list[Fraction]] | None:
    """Compute exact G = U^T U in Fraction arithmetic."""
    n = len(u_rows)
    u_frac = [[Fraction(*v.as_integer_ratio()) for v in row] for row in u_rows]
    gram = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            acc = Fraction(0)
            for k in range(n):
                acc += u_frac[k][i] * u_frac[k][j]
            if not _within_rational_budget(acc):
                return None
            gram[i][j] = acc
            gram[j][i] = acc
    return gram


def _is_zero_gram(gram: list[list[Fraction]]) -> bool:
    return all(val == 0 for row in gram for val in row)


def _is_identity_gram(gram: list[list[Fraction]]) -> bool:
    n = len(gram)
    for i in range(n):
        for j in range(n):
            expected = 1 if i == j else 0
            if gram[i][j] != expected:
                return False
    return True


def _exact_ldl_psd(
    gram: list[list[Fraction]],
    gamma_u: Fraction,
) -> tuple[str, tuple[list[list[Fraction]], list[Fraction]] | None]:
    """Attempt exact rational LDL^T of M = gamma_u^2 I_N - G.

    Returns:
        ('ok', (L, D)) if M >= 0 with unit-lower-triangular L and D >= 0,
        ('not_psd', None) if M has a negative direction (proving ||U||_2 > gamma_u),
        ('budget', None) if exact rational bit-length exceeds the safety budget.
    """
    if gamma_u <= 0:
        return 'not_psd', None
    g2 = gamma_u * gamma_u
    if not _within_rational_budget(g2):
        return 'budget', None

    n = len(gram)
    mat = [
        [(g2 - gram[i][j]) if i == j else -gram[i][j] for j in range(n)]
        for i in range(n)
    ]
    for row in mat:
        for val in row:
            if not _within_rational_budget(val):
                return 'budget', None

    l_mat = [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]
    d_vec = [Fraction(0) for _ in range(n)]

    for k in range(n):
        dk = mat[k][k]
        for j in range(k):
            if d_vec[j] != 0 and l_mat[k][j] != 0:
                dk -= l_mat[k][j] * l_mat[k][j] * d_vec[j]
                if not _within_rational_budget(dk):
                    return 'budget', None
        if dk < 0:
            return 'not_psd', None
        d_vec[k] = dk
        if dk == 0:
            # For a PSD Schur complement, a zero diagonal forces its column to be zero.
            for i in range(k + 1, n):
                rem = mat[i][k]
                for j in range(k):
                    if d_vec[j] != 0 and l_mat[i][j] != 0 and l_mat[k][j] != 0:
                        rem -= l_mat[i][j] * l_mat[k][j] * d_vec[j]
                        if not _within_rational_budget(rem):
                            return 'budget', None
                if rem != 0:
                    return 'not_psd', None
                l_mat[i][k] = Fraction(0)
        else:
            for i in range(k + 1, n):
                rem = mat[i][k]
                for j in range(k):
                    if d_vec[j] != 0 and l_mat[i][j] != 0 and l_mat[k][j] != 0:
                        rem -= l_mat[i][j] * l_mat[k][j] * d_vec[j]
                        if not _within_rational_budget(rem):
                            return 'budget', None
                lik = rem / dk
                if not _within_rational_budget(lik):
                    return 'budget', None
                l_mat[i][k] = lik

    return 'ok', (l_mat, d_vec)


def _power_iteration_norm(u_rows: tuple[tuple[float, ...], ...]) -> float:
    """Float64 power-iteration estimate of ||U||_2 across deterministic starts."""
    n = len(u_rows)
    best = 0.0
    starts: list[list[float]] = []
    # Start 1: all ones
    starts.append([1.0] * n)
    # Start 2: alternating signs
    starts.append([1.0 if (i % 2 == 0) else -1.0 for i in range(n)])
    # Start 3: column with largest Euclidean norm
    best_col = 0
    best_col_norm = -1.0
    for j in range(n):
        cn = sum(u_rows[i][j] * u_rows[i][j] for i in range(n))
        if cn > best_col_norm:
            best_col_norm = cn
            best_col = j
    e_vec = [0.0] * n
    e_vec[best_col] = 1.0
    starts.append(e_vec)

    for init in starts:
        v = list(init)
        nv = math.hypot(*v)
        if nv == 0.0:
            continue
        v = [x / nv for x in v]
        for _ in range(64):
            uv = [sum(u_rows[i][j] * v[j] for j in range(n)) for i in range(n)]
            sigma = math.hypot(*uv)
            if not math.isfinite(sigma) or sigma == 0.0:
                break
            if sigma > best:
                best = sigma
            w = [sum(u_rows[i][j] * uv[i] for i in range(n)) for j in range(n)]
            nw = math.hypot(*w)
            if not math.isfinite(nw) or nw == 0.0:
                break
            v = [x / nw for x in w]
    return best


def _dyadic_ceil(value: Fraction | float, sig_bits: int = 24) -> Fraction:
    """Round a strictly positive value upward to a compact dyadic rational."""
    frac = Fraction(*value.as_integer_ratio()) if isinstance(value, float) else value
    if frac <= 0:
        raise ValueError('value must be strictly positive')
    # Determine binary exponent floor(log2(frac))
    exp = frac.numerator.bit_length() - frac.denominator.bit_length()
    if frac < Fraction(1, 1) * (Fraction(1 << exp, 1) if exp >= 0 else Fraction(1, 1 << (-exp))):
        exp -= 1
    shift = sig_bits - 1 - exp
    if shift >= 0:
        scaled_num = frac.numerator << shift
        q = -((-scaled_num) // frac.denominator)
        return Fraction(q, 1 << shift)
    step = 1 << (-shift)
    scaled_den = frac.denominator * step
    q = -((-frac.numerator) // scaled_den)
    return Fraction(q * step, 1)


def _dyadic_floor(value: Fraction | float, sig_bits: int = 24) -> Fraction:
    """Round a strictly positive value downward to a compact dyadic rational."""
    frac = Fraction(*value.as_integer_ratio()) if isinstance(value, float) else value
    if frac <= 0:
        return Fraction(0)
    exp = frac.numerator.bit_length() - frac.denominator.bit_length()
    if frac < (Fraction(1 << exp, 1) if exp >= 0 else Fraction(1, 1 << (-exp))):
        exp -= 1
    shift = sig_bits - 1 - exp
    if shift >= 0:
        q = (frac.numerator << shift) // frac.denominator
        return Fraction(q, 1 << shift)
    step = 1 << (-shift)
    q = frac.numerator // (frac.denominator * step)
    return Fraction(q * step, 1)


def _exact_frobenius_upper_bound(gram: list[list[Fraction]]) -> Fraction:
    """Return a guaranteed strict rational upper bound >= ||U||_F >= ||U||_2."""
    trace = sum((gram[i][i] for i in range(len(gram))), Fraction(0))
    if trace <= 0:
        return Fraction(1, 1024)
    # Exact integer square-root upper bound on trace = p / q:
    # sqrt(p/q) = sqrt(p*q)/q <= (isqrt(p*q) + 1) / q
    pq = trace.numerator * trace.denominator
    root_hi = math.isqrt(pq) + 1
    raw = Fraction(root_hi, trace.denominator)
    return _dyadic_ceil(raw, sig_bits=24)


def _downward_reciprocal_float(gamma_u: Fraction) -> float:
    """Return largest positive float64 `g` such that `Fraction(g) * gamma_u <= 1`."""
    if gamma_u <= 0:
        return 0.0
    inv = Fraction(1, 1) / gamma_u
    try:
        g = float(inv)
    except OverflowError:
        g = sys.float_info.max
    if not math.isfinite(g):
        g = sys.float_info.max
    if g <= 0.0:
        return 0.0
    while g > 0.0 and Fraction(*g.as_integer_ratio()) * gamma_u > 1:
        g = math.nextafter(g, 0.0)
    return g


def _find_initial_gamma_bracket(
    u_rows: tuple[tuple[float, ...], ...],
    gram: list[list[Fraction]],
) -> tuple[str, Fraction | None, Fraction | None, tuple[list[list[Fraction]], list[Fraction]] | None]:
    """Find a tight bracket `(lo, hi)` with `lo < ||U||_2 <= hi` and LDL witness at `hi`.

    When `U` is exact orthogonal (`U^T U == I`), returns `('exact', Fraction(1), Fraction(1), (I, 0))`.
    When `U == 0`, returns `('zero', Fraction(0), Fraction(1, 1024), (I, D))`.
    """
    n = len(gram)
    if _is_zero_gram(gram):
        g_zero = Fraction(1, 1024)
        l_id = [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]
        d_vec = [g_zero * g_zero for _ in range(n)]
        return 'zero', Fraction(0), g_zero, (l_id, d_vec)

    if _is_identity_gram(gram):
        l_id = [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]
        d_zero = [Fraction(0) for _ in range(n)]
        return 'exact', Fraction(1), Fraction(1), (l_id, d_zero)

    # Try exact gamma_u = 1 first for near-orthogonal / contractive matrices
    sigma_est = _power_iteration_norm(u_rows)
    frob_hi = _exact_frobenius_upper_bound(gram)

    hi: Fraction | None = None
    hi_ldl: tuple[list[list[Fraction]], list[Fraction]] | None = None
    lo: Fraction = Fraction(0)

    # Probe near power-iteration estimate first using compact dyadic rationals
    if sigma_est > 0.0 and math.isfinite(sigma_est):
        cand_lo = _dyadic_floor(sigma_est * (1.0 - 1e-6), sig_bits=24)
        if cand_lo > 0:
            st_lo, _ = _exact_ldl_psd(gram, cand_lo)
            if st_lo == 'not_psd':
                lo = cand_lo

        for margin in (1e-7, 1e-5, 1e-3, 1e-1):
            cand_hi = _dyadic_ceil(sigma_est * (1.0 + margin), sig_bits=24)
            st_hi, witness = _exact_ldl_psd(gram, cand_hi)
            if st_hi == 'ok':
                hi = cand_hi
                hi_ldl = witness
                break
            if st_hi == 'not_psd' and cand_hi > lo:
                lo = cand_hi
            elif st_hi == 'budget':
                return 'budget', None, None, None

    if hi is None:
        st_f, witness = _exact_ldl_psd(gram, frob_hi)
        if st_f != 'ok':
            return 'budget', None, None, None
        hi = frob_hi
        hi_ldl = witness

    # Tighten bracket with outward rational bisection until relative width <= 1e-6
    for _ in range(28):
        if hi <= lo:
            break
        if lo > 0 and (hi - lo) * 1_000_000 <= hi:
            break
        mid = _dyadic_ceil((lo + hi) / 2, sig_bits=28)
        if mid >= hi or mid <= lo:
            mid = (lo + hi) / 2
            if mid >= hi or mid <= lo:
                break
        st_m, wit_m = _exact_ldl_psd(gram, mid)
        if st_m == 'ok':
            hi = mid
            hi_ldl = wit_m
        elif st_m == 'not_psd':
            lo = mid
        else:
            # Budget hit on tighter rational; keep last valid compact witness
            break

    return 'bracket', lo, hi, hi_ldl


def certify_fdn(
    mixing_matrix,
    absorption_channels,
    *,
    precision: str = 'float64',
    max_depth: int = 48,
    max_nodes: int = 20_000,
) -> dict:
    """Produce a `dexted-dsp/fdn/v1` certificate or fail-closed failure/unknown report."""
    if type(max_depth) is not int or not 0 <= max_depth <= 128:
        raise ValueError('max_depth must be an integer in [0, 128]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= 100_000:
        raise ValueError('max_nodes must be an integer in [1, 100000]')

    u_rows = _coerce_mixing_matrix(mixing_matrix)
    n = len(u_rows)
    channels = _coerce_absorption_channels(absorption_channels, n, precision)

    matrix_hex = [[v.hex() for v in row] for row in u_rows]
    channels_hex = [[s.hex_coefficients() for s in ch] for ch in channels]
    digest = _fdn_digest(matrix_hex, channels_hex, precision)

    base = {
        'schema': SCHEMA,
        'method': METHOD,
        'precision': precision,
        'channel_count': n,
        'mixing_matrix_hex': matrix_hex,
        'channels_sections_hex': channels_hex,
        'input_digest': digest,
        'scope': SCOPE,
    }

    # Step 1: Always check strict Jury/Schur stability on every channel first.
    for ch_idx, ch_rows in enumerate(channels):
        verdict = partitioned_verdict_fraction(ch_rows, Fraction(1), max_depth=0, max_nodes=1)
        if verdict == 'denominator_not_schur':
            # Re-run certify_partitioned_cascade to report exact failed_section
            probe = certify_partitioned_cascade(ch_rows, 1.0, precision=precision, max_depth=0, max_nodes=1)
            return {
                **base,
                'status': 'denominator_not_schur',
                'certified': False,
                'strict': True,
                'denominator_stable': False,
                'failed_channel': ch_idx,
                'failed_section': probe.get('failed_section'),
                'reason': f'absorption channel {ch_idx} fails strict Jury denominator stability',
            }

    # Step 2: Exact Gram matrix G = U^T U and LDL^T upper bound gamma_U.
    gram = _gram_matrix_exact(u_rows)
    if gram is None:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': 'exact Gram matrix exceeded rational bit budget',
        }

    kind, lo, gamma_u, ldl_witness = _find_initial_gamma_bracket(u_rows, gram)
    if kind == 'budget' or gamma_u is None or ldl_witness is None or gamma_u <= 0:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': 'exact LDL norm bound search exceeded rational bit budget',
        }

    # Step 3: Certify each absorption channel with gamma_i = down(1 / gamma_U).
    # If U == 0 and a channel exceeds 1/gamma_U, shrink gamma_U cleanly;
    # if U != 0 and a channel fails due to bracket slack, tighten [lo, gamma_u].
    assert lo is not None
    max_refine = 28
    refine_count = 0

    while True:
        gamma_i = _downward_reciprocal_float(gamma_u)
        if gamma_i <= 0.0 or not math.isfinite(gamma_i):
            return {
                **base,
                'status': 'unknown',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'reason': 'reciprocal channel gain ceiling underflowed float64 range',
            }

        channel_entries: list[dict] = []
        failed_ch: int | None = None
        failed_report: dict | None = None
        has_unknown = False

        for ch_idx, ch_rows in enumerate(channels):
            ch_rep = certify_partitioned_cascade(
                ch_rows,
                gamma_i,
                precision=precision,
                max_depth=max_depth,
                max_nodes=max_nodes,
            )
            st = ch_rep['status']
            if st == 'denominator_not_schur':
                return {
                    **base,
                    'status': 'denominator_not_schur',
                    'certified': False,
                    'strict': True,
                    'denominator_stable': False,
                    'failed_channel': ch_idx,
                    'failed_section': ch_rep.get('failed_section'),
                    'reason': f'absorption channel {ch_idx} fails strict Jury denominator stability',
                }
            if st == 'condition_failed':
                failed_ch = ch_idx
                failed_report = ch_rep
                break
            if st != 'certified':
                has_unknown = True
                break
            channel_entries.append({
                'channel': ch_idx,
                'max_gain_hex': gamma_i.hex(),
                'proof': ch_rep,
            })

        if failed_ch is None and not has_unknown:
            # Format L, D, gamma_u with strict digit/bit checks before certifying.
            gamma_u_str = _format_rational(gamma_u)
            l_mat, d_vec = ldl_witness
            ldl_l_str: list[list[str]] = []
            ldl_d_str: list[str] = []
            fmt_ok = gamma_u_str is not None
            if fmt_ok:
                for row in l_mat:
                    row_s: list[str] = []
                    for val in row:
                        s = _format_rational(val)
                        if s is None:
                            fmt_ok = False
                            break
                        row_s.append(s)
                    if not fmt_ok:
                        break
                    ldl_l_str.append(row_s)
            if fmt_ok:
                for val in d_vec:
                    s = _format_rational(val)
                    if s is None:
                        fmt_ok = False
                        break
                    ldl_d_str.append(s)
            if not fmt_ok:
                return {
                    **base,
                    'status': 'unknown',
                    'certified': False,
                    'strict': True,
                    'denominator_stable': True,
                    'reason': 'LDL witness exceeded serialized rational digit budget',
                }

            return {
                **base,
                'status': 'certified',
                'certified': True,
                'strict': True,
                'denominator_stable': True,
                'gamma_u_rational': gamma_u_str,
                'ldl_l': ldl_l_str,
                'ldl_d': ldl_d_str,
                'channels': channel_entries,
            }

        # Handle zero-matrix U: shrink gamma_u so 1/gamma_u exceeds channel gain
        if kind == 'zero' and failed_ch is not None and refine_count < 16:
            refine_count += 1
            gamma_u = gamma_u / 1024
            l_id = [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]
            d_vec = [gamma_u * gamma_u for _ in range(n)]
            ldl_witness = (l_id, d_vec)
            continue

        # Handle failed channel for nonzero U: prove definite failure using lower bound lo,
        # or tighten [lo, gamma_u] if the margin lies inside the bracket gap.
        if failed_ch is not None:
            if kind == 'exact':
                # Exact ||U||_2 == 1 and channel gain >= 1 at an exact witness
                return {
                    **base,
                    'status': 'condition_failed',
                    'certified': False,
                    'strict': True,
                    'denominator_stable': True,
                    'failed_channel': failed_ch,
                    'gamma_u_rational': f'{gamma_u.numerator}/{gamma_u.denominator}',
                    'channel_max_gain_hex': gamma_i.hex(),
                    'channel_witness_t': failed_report.get('witness_t') if failed_report else None,
                    'reason': (
                        f'absorption channel {failed_ch} violates small-gain ceiling '
                        f'1 / gamma_U (gamma_U = {float(gamma_u):.6g})'
                    ),
                }
            if lo > 0:
                upper_thresh = Fraction(1, 1) / lo
                v_upper = partitioned_verdict_fraction(
                    channels[failed_ch],
                    upper_thresh,
                    max_depth=max_depth,
                    max_nodes=max_nodes,
                )
                if v_upper == 'condition_failed':
                    return {
                        **base,
                        'status': 'condition_failed',
                        'certified': False,
                        'strict': True,
                        'denominator_stable': True,
                        'failed_channel': failed_ch,
                        'gamma_u_rational': f'{gamma_u.numerator}/{gamma_u.denominator}',
                        'channel_max_gain_hex': gamma_i.hex(),
                        'channel_witness_t': failed_report.get('witness_t') if failed_report else None,
                        'reason': (
                            f'absorption channel {failed_ch} violates small-gain condition '
                            f'||U||_2 * sup |g_i| < 1 (proved lower bound ||U||_2 > {float(lo):.6g})'
                        ),
                    }

            if refine_count < max_refine and gamma_u > lo:
                refine_count += 1
                mid = (lo + gamma_u) / 2
                st_m, wit_m = _exact_ldl_psd(gram, mid)
                if st_m == 'ok' and wit_m is not None:
                    gamma_u = mid
                    ldl_witness = wit_m
                    continue
                if st_m == 'not_psd':
                    lo = mid
                    continue

        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': 'FDN small-gain certification exhausted depth, node, or norm-refinement budget',
        }


def check_fdn(
    mixing_matrix,
    absorption_channels,
    *,
    precision: str = 'float64',
    max_depth: int = 48,
    max_nodes: int = 20_000,
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify an FDN and independently verify its serialized `dexted-dsp/fdn/v1` proof."""
    from dexted_dsp.certification.verify_fdn import verify_fdn_certificate

    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')

    u_rows = _coerce_mixing_matrix(mixing_matrix)
    n = len(u_rows)
    channels = _coerce_absorption_channels(absorption_channels, n, precision)

    matrix_hex = [[v.hex() for v in row] for row in u_rows]
    channels_hex = [[s.hex_coefficients() for s in ch] for ch in channels]
    digest = _fdn_digest(matrix_hex, channels_hex, precision)

    result = certify_fdn(
        u_rows,
        channels,
        precision=precision,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )
    if result['status'] != 'certified':
        return CheckResult(
            result['status'],
            'completed',
            'not_run',
            digest,
            result,
            result.get('reason', result['status']),
        )

    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult(
                'certified', 'resource_limited', 'not_run', digest, None, 'proof exceeds byte budget'
            )
        parsed = parse_json_object(proof_bytes, max_bytes=max_proof_bytes)
        valid = verify_fdn_certificate(parsed, u_rows, channels, precision=precision)
    except MemoryError:
        return CheckResult(
            'certified',
            'resource_limited',
            'not_run',
            digest,
            None,
            'proof serialization/verification allocation failed',
        )
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        return CheckResult(
            'certified',
            'completed',
            'invalid',
            digest,
            None,
            'proof serialization or verification failed',
        )

    return CheckResult(
        'certified',
        'completed',
        'valid' if valid else 'invalid',
        digest,
        parsed,
        'certified' if valid else 'proof verification failed',
    )
