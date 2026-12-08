"""Independent serialized-proof verifier for `dexted-dsp/tv-svf/v1` certificates.

Shares zero Lyapunov-search, quadtree-generation, or de Casteljau code with
`dexted_dsp.certification.tv_svf`. Independently checks:
- SHA-256 input digest and exact IEEE-754 hex bindings (including signed zero),
- Mode A (`mode='trajectory'`): exact `Fraction` SPD check on every contiguous
  `horizon`-step product `W = G_mu^2 I_2 - M_n^T M_n > 0`,
- Mode B (`mode='parameter_box'`): strict `P > 0`, complete non-overlapping 2D
  quadtree partition of `[0, 1]^2`, and direct shifted-power-to-Bernstein
  strict positivity of `q00(g, k)` and `detQ(g, k)` on every leaf.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from math import comb, lcm
import math
import re

from dexted_dsp.filters.model import finite_float

_EXPECTED_SCHEMA = 'dexted-dsp/tv-svf/v1'
_METHOD_TRAJECTORY = 'exact-horizon-product-spd'
_METHOD_BOX = 'exact-2d-bernstein-quadtree-lyapunov'
_SCOPE_TRAJECTORY = (
    'exact linear real-arithmetic TPT-SVF trajectory contraction; '
    'no fixed-point rounding or nonlinear clipping guarantee'
)
_SCOPE_BOX = (
    'exact linear real-arithmetic arbitrary-rate TPT-SVF parameter-box stability; '
    'no fixed-point rounding or nonlinear clipping guarantee'
)

_MAX_HORIZON = 16
_MAX_STEPS = 4096
_MAX_BOX_DEPTH = 20
_MAX_COVER_LEAVES = 65_536
_MAX_RATIONAL_BITS = 262_144
_RATIONAL_RE = re.compile(r'^-?[0-9]{1,256}/[1-9][0-9]{0,255}$')

_TRAJECTORY_FIELDS = {
    'schema',
    'method',
    'mode',
    'status',
    'certified',
    'strict',
    'input_kind',
    'horizon',
    'step_count',
    'window_count',
    'max_contraction_hex',
    'trajectory_hex',
    'input_digest',
    'scope',
}

_BOX_FIELDS = {
    'schema',
    'method',
    'mode',
    'status',
    'certified',
    'strict',
    'box_hex',
    'contraction_hex',
    'lyapunov_p',
    'nodes',
    'max_depth',
    'cover',
    'input_digest',
    'scope',
}


def _within_int_bits(value: int) -> bool:
    return abs(value).bit_length() <= _MAX_RATIONAL_BITS


def _within_frac_bits(value: Fraction) -> bool:
    return (
        abs(value.numerator).bit_length() <= _MAX_RATIONAL_BITS
        and value.denominator.bit_length() <= _MAX_RATIONAL_BITS
    )


def _parse_rational(token) -> Fraction | None:
    if type(token) is not str or not _RATIONAL_RE.fullmatch(token):
        return None
    num_s, den_s = token.split('/', 1)
    val = Fraction(int(num_s), int(den_s))
    if not _within_frac_bits(val):
        return None
    return val


def _svf_a_exact(g: Fraction, k: Fraction) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    d = Fraction(1) + g * g + g * k
    return (
        ((Fraction(1) - g * g - g * k) / d, (Fraction(-2) * g) / d),
        ((Fraction(2) * g) / d, (Fraction(1) - g * g + g * k) / d),
    )


def _mul_2x2(
    a: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    b: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    return (
        (a[0][0] * b[0][0] + a[0][1] * b[1][0], a[0][0] * b[0][1] + a[0][1] * b[1][1]),
        (a[1][0] * b[0][0] + a[1][1] * b[1][0], a[1][0] * b[0][1] + a[1][1] * b[1][1]),
    )


def _verify_trajectory_mode(
    certificate: dict,
    trajectory,
    *,
    horizon: int,
    max_contraction: float,
    input_kind: str = 'auto',
) -> bool:
    if set(certificate) != _TRAJECTORY_FIELDS:
        return False
    if type(horizon) is not int or not 1 <= horizon <= _MAX_HORIZON:
        return False
    if input_kind not in ('auto', 'svf_gk', 'matrices'):
        return False
    g_bound = finite_float(max_contraction)
    if not (0.0 < g_bound < 1.0):
        return False

    if isinstance(trajectory, (str, bytes, dict)):
        return False
    items = list(trajectory)
    if not horizon <= len(items) <= _MAX_STEPS:
        return False

    resolved = input_kind
    if resolved == 'auto':
        first = list(items[0])
        if len(first) != 2:
            return False
        if isinstance(first[0], (int, float)) and not isinstance(first[0], bool):
            resolved = 'svf_gk'
        else:
            resolved = 'matrices'

    expected_hex: list = []
    exact_mats: list[tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]] = []

    if resolved == 'svf_gk':
        for elem in items:
            if isinstance(elem, (str, bytes, dict)):
                return False
            pair = list(elem)
            if len(pair) != 2:
                return False
            gv = finite_float(pair[0])
            kv = finite_float(pair[1])
            if gv <= 0.0 or kv <= 0.0:
                return False
            expected_hex.append([gv.hex(), kv.hex()])
            exact_mats.append(_svf_a_exact(Fraction(*gv.as_integer_ratio()), Fraction(*kv.as_integer_ratio())))
    else:
        for elem in items:
            if isinstance(elem, (str, bytes, dict)):
                return False
            rows = list(elem)
            if len(rows) != 2:
                return False
            if isinstance(rows[0], (str, bytes, dict)) or isinstance(rows[1], (str, bytes, dict)):
                return False
            r0 = [finite_float(x) for x in rows[0]]
            r1 = [finite_float(x) for x in rows[1]]
            if len(r0) != 2 or len(r1) != 2:
                return False
            expected_hex.append([[r0[0].hex(), r0[1].hex()], [r1[0].hex(), r1[1].hex()]])
            exact_mats.append((
                (Fraction(*r0[0].as_integer_ratio()), Fraction(*r0[1].as_integer_ratio())),
                (Fraction(*r1[0].as_integer_ratio()), Fraction(*r1[1].as_integer_ratio())),
            ))

    step_count = len(items)
    window_count = step_count - horizon + 1
    digest_payload = {
        'model': 'tv-svf-trajectory',
        'input_kind': resolved,
        'horizon': horizon,
        'max_contraction_hex': g_bound.hex(),
        'trajectory_hex': expected_hex,
    }
    expected_digest = hashlib.sha256(
        json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()

    if (
        certificate['schema'] != _EXPECTED_SCHEMA
        or certificate['method'] != _METHOD_TRAJECTORY
        or certificate['mode'] != 'trajectory'
        or certificate['status'] != 'certified'
        or certificate['certified'] is not True
        or certificate['strict'] is not True
        or certificate['input_kind'] != resolved
        or type(certificate['horizon']) is not int
        or certificate['horizon'] != horizon
        or type(certificate['step_count']) is not int
        or certificate['step_count'] != step_count
        or type(certificate['window_count']) is not int
        or certificate['window_count'] != window_count
        or certificate['max_contraction_hex'] != g_bound.hex()
        or certificate['trajectory_hex'] != expected_hex
        or certificate['input_digest'] != expected_digest
        or certificate['scope'] != _SCOPE_TRAJECTORY
    ):
        return False

    g_sq = Fraction(*g_bound.as_integer_ratio()) ** 2
    for n in range(window_count):
        m = exact_mats[n]
        for step in range(1, horizon):
            m = _mul_2x2(exact_mats[n + step], m)
            if not all(_within_frac_bits(v) for row in m for v in row):
                return False
        m00, m01 = m[0]
        m10, m11 = m[1]
        w00 = g_sq - (m00 * m00 + m10 * m10)
        w01 = -(m00 * m01 + m10 * m11)
        w11 = g_sq - (m01 * m01 + m11 * m11)
        det_w = w00 * w11 - w01 * w01
        if not all(_within_frac_bits(v) for v in (w00, w01, w11, det_w)):
            return False
        if not (w00 > 0 and w11 > 0 and det_w > 0):
            return False

    return True


def _poly_mul_2d_frac(a: list[list[Fraction]], b: list[list[Fraction]]) -> list[list[Fraction]]:
    ra, ca = len(a), len(a[0])
    rb, cb = len(b), len(b[0])
    out = [[Fraction(0) for _ in range(ca + cb - 1)] for _ in range(ra + rb - 1)]
    for i in range(ra):
        for j in range(ca):
            va = a[i][j]
            if va == 0:
                continue
            for ii in range(rb):
                for jj in range(cb):
                    vb = b[ii][jj]
                    if vb != 0:
                        out[i + ii][j + jj] += va * vb
    return out


def _poly_lincomb_2d_frac(terms: list[tuple[Fraction, list[list[Fraction]]]]) -> list[list[Fraction]]:
    rows = max(len(p) for _, p in terms)
    cols = max(len(p[0]) for _, p in terms)
    out = [[Fraction(0) for _ in range(cols)] for _ in range(rows)]
    for weight, poly in terms:
        if weight == 0:
            continue
        for i in range(len(poly)):
            for j in range(len(poly[0])):
                val = poly[i][j]
                if val != 0:
                    out[i][j] += weight * val
    return out


def _clear_poly_den_int(poly: list[list[Fraction]]) -> list[list[int]]:
    den = 1
    for row in poly:
        for val in row:
            den = lcm(den, val.denominator)
    return [[val.numerator * (den // val.denominator) for val in row] for row in poly]


def _build_power_to_bernstein_int_matrix(deg: int) -> list[list[int]]:
    """Return exact positive-scaled integer matrix M[r][p] = L_deg * C(r, p) / C(deg, p)."""
    scale = 1
    for p in range(deg + 1):
        scale = lcm(scale, comb(deg, p))
    mat: list[list[int]] = []
    for r in range(deg + 1):
        row = []
        for p in range(deg + 1):
            if p <= r:
                row.append((scale // comb(deg, p)) * comb(r, p))
            else:
                row.append(0)
        mat.append(row)
    return mat


_P2B_INT_CACHE = {
    2: _build_power_to_bernstein_int_matrix(2),
    4: _build_power_to_bernstein_int_matrix(4),
    8: _build_power_to_bernstein_int_matrix(8),
}


def _shift_and_bernstein_1d_int(
    coeffs: list[int],
    x0_num: int,
    dx_num: int,
    w_den: int,
) -> list[int]:
    """Direct exact integer shifted-power-to-Bernstein transform on [x0/w, (x0+dx)/w]."""
    d = len(coeffs) - 1
    # Precompute powers of w_den, x0_num, dx_num
    w_pows = [1] * (d + 1)
    x0_pows = [1] * (d + 1)
    dx_pows = [1] * (d + 1)
    for k in range(1, d + 1):
        w_pows[k] = w_pows[k - 1] * w_den
        x0_pows[k] = x0_pows[k - 1] * x0_num
        dx_pows[k] = dx_pows[k - 1] * dx_num

    # Shifted power coefficients a[p] = coeff of u^p in w^d * f((x0 + dx*u)/w)
    a = [0] * (d + 1)
    for p in range(d + 1):
        if p > 0 and dx_num == 0:
            a[p] = 0
            continue
        acc = 0
        for i in range(p, d + 1):
            ci = coeffs[i]
            if ci != 0:
                acc += ci * w_pows[d - i] * comb(i, p) * x0_pows[i - p]
        a[p] = acc * dx_pows[p]

    p2b = _P2B_INT_CACHE[d]
    out = [0] * (d + 1)
    for r in range(d + 1):
        row = p2b[r]
        acc = 0
        for p in range(r + 1):
            acc += row[p] * a[p]
        out[r] = acc
    return out


def _leaf_2d_bernstein_strictly_positive(
    poly_int: list[list[int]],
    g0_num: int,
    dg_num: int,
    wg_den: int,
    k0_num: int,
    dk_num: int,
    wk_den: int,
) -> bool:
    """Check strict positivity of all 2D tensor-product Bernstein coefficients on a leaf."""
    ng = len(poly_int)
    nk = len(poly_int[0])

    # Transform along g (axis 0) for each k power
    mid = [[0] * nk for _ in range(ng)]
    for ik in range(nk):
        col = [poly_int[ig][ik] for ig in range(ng)]
        b_col = _shift_and_bernstein_1d_int(col, g0_num, dg_num, wg_den)
        for r in range(ng):
            mid[r][ik] = b_col[r]

    # Transform along k (axis 1) for each g Bernstein index and verify strict positivity
    for r in range(ng):
        b_row = _shift_and_bernstein_1d_int(mid[r], k0_num, dk_num, wk_den)
        for val in b_row:
            if not _within_int_bits(val) or val <= 0:
                return False
    return True


def _verify_box_mode(
    certificate: dict,
    *,
    g_min: float,
    g_max: float,
    k_min: float,
    k_max: float,
    contraction: float,
) -> bool:
    if set(certificate) != _BOX_FIELDS:
        return False

    g0_f = finite_float(g_min)
    g1_f = finite_float(g_max)
    k0_f = finite_float(k_min)
    k1_f = finite_float(k_max)
    rho_f = finite_float(contraction)
    if not (0.0 < g0_f <= g1_f and 0.0 < k0_f <= k1_f and 0.0 < rho_f < 1.0):
        return False

    expected_box_hex = {
        'g_min': g0_f.hex(),
        'g_max': g1_f.hex(),
        'k_min': k0_f.hex(),
        'k_max': k1_f.hex(),
    }
    digest_payload = {
        'model': 'tv-svf-parameter-box',
        'box_hex': expected_box_hex,
        'contraction_hex': rho_f.hex(),
    }
    expected_digest = hashlib.sha256(
        json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()

    if (
        certificate['schema'] != _EXPECTED_SCHEMA
        or certificate['method'] != _METHOD_BOX
        or certificate['mode'] != 'parameter_box'
        or certificate['status'] != 'certified'
        or certificate['certified'] is not True
        or certificate['strict'] is not True
        or certificate['box_hex'] != expected_box_hex
        or certificate['contraction_hex'] != rho_f.hex()
        or certificate['input_digest'] != expected_digest
        or certificate['scope'] != _SCOPE_BOX
    ):
        return False

    lyap = certificate['lyapunov_p']
    if type(lyap) is not dict or set(lyap) != {'p11', 'p12', 'p22'}:
        return False
    p11 = _parse_rational(lyap['p11'])
    p12 = _parse_rational(lyap['p12'])
    p22 = _parse_rational(lyap['p22'])
    if p11 is None or p12 is None or p22 is None:
        return False
    if not (p11 > 0 and p11 * p22 - p12 * p12 > 0):
        return False

    nodes = certificate['nodes']
    md = certificate['max_depth']
    cover = certificate['cover']
    if type(nodes) is not int or not 1 <= nodes <= _MAX_COVER_LEAVES:
        return False
    if type(md) is not int or not 0 <= md <= _MAX_BOX_DEPTH:
        return False
    if type(cover) is not list or not 1 <= len(cover) <= _MAX_COVER_LEAVES:
        return False

    # Validate complete non-overlapping 2D quadtree cover of [0, 1]^2
    seen: set[tuple[int, int, int]] = set()
    parsed_leaves: list[tuple[int, int, int]] = []
    max_seen_depth = 0
    for item in cover:
        if type(item) is not list or len(item) != 3:
            return False
        ix, iy, depth = item
        if type(ix) is not int or type(iy) is not int or type(depth) is not int:
            return False
        if not 0 <= depth <= md:
            return False
        limit = 1 << depth
        if not (0 <= ix < limit and 0 <= iy < limit):
            return False
        key = (ix, iy, depth)
        if key in seen:
            return False
        seen.add(key)
        parsed_leaves.append(key)
        if depth > max_seen_depth:
            max_seen_depth = depth

    if max_seen_depth != md:
        return False
    if (len(parsed_leaves) - 1) % 3 != 0:
        return False
    expected_nodes = len(parsed_leaves) + (len(parsed_leaves) - 1) // 3
    if nodes != expected_nodes:
        return False

    # Check pairwise disjointness (no ancestor in seen) and full unit area sum == 4^md
    area_sum = 0
    for ix, iy, depth in parsed_leaves:
        for d_anc in range(depth):
            shift = depth - d_anc
            if (ix >> shift, iy >> shift, d_anc) in seen:
                return False
        area_sum += 1 << (2 * (md - depth))
    if area_sum != (1 << (2 * md)):
        return False

    # Independently construct exact q00(g, k) and detQ(g, k) polynomials
    f0 = Fraction(0)
    f1 = Fraction(1)
    d_poly = [[f1, f0], [f0, f1], [f1, f0]]
    n00 = [[f1, f0], [f0, -f1], [-f1, f0]]
    n01 = [[f0, f0], [Fraction(-2), f0], [f0, f0]]
    n10 = [[f0, f0], [Fraction(2), f0], [f0, f0]]
    n11 = [[f1, f0], [f0, f1], [-f1, f0]]

    d2 = _poly_mul_2d_frac(d_poly, d_poly)
    rho2 = Fraction(*rho_f.as_integer_ratio()) ** 2

    q00 = _poly_lincomb_2d_frac([
        (rho2 * p11, d2),
        (-p11, _poly_mul_2d_frac(n00, n00)),
        (Fraction(-2) * p12, _poly_mul_2d_frac(n00, n10)),
        (-p22, _poly_mul_2d_frac(n10, n10)),
    ])
    q01 = _poly_lincomb_2d_frac([
        (rho2 * p12, d2),
        (-p11, _poly_mul_2d_frac(n00, n01)),
        (-p12, _poly_mul_2d_frac(n00, n11)),
        (-p12, _poly_mul_2d_frac(n10, n01)),
        (-p22, _poly_mul_2d_frac(n10, n11)),
    ])
    q11 = _poly_lincomb_2d_frac([
        (rho2 * p22, d2),
        (-p11, _poly_mul_2d_frac(n01, n01)),
        (Fraction(-2) * p12, _poly_mul_2d_frac(n01, n11)),
        (-p22, _poly_mul_2d_frac(n11, n11)),
    ])
    det_q = _poly_lincomb_2d_frac([
        (f1, _poly_mul_2d_frac(q00, q11)),
        (-f1, _poly_mul_2d_frac(q01, q01)),
    ])

    q00_int = _clear_poly_den_int(q00)
    detq_int = _clear_poly_den_int(det_q)

    # Exact common-denominator integer representation of box endpoints
    g0_r = Fraction(*g0_f.as_integer_ratio())
    g1_r = Fraction(*g1_f.as_integer_ratio())
    k0_r = Fraction(*k0_f.as_integer_ratio())
    k1_r = Fraction(*k1_f.as_integer_ratio())

    wg_base = lcm(g0_r.denominator, g1_r.denominator)
    g0_base = g0_r.numerator * (wg_base // g0_r.denominator)
    dg_base = g1_r.numerator * (wg_base // g1_r.denominator) - g0_base

    wk_base = lcm(k0_r.denominator, k1_r.denominator)
    k0_base = k0_r.numerator * (wk_base // k0_r.denominator)
    dk_base = k1_r.numerator * (wk_base // k1_r.denominator) - k0_base

    for ix, iy, depth in parsed_leaves:
        wg = wg_base << depth
        g_lo_num = (g0_base << depth) + ix * dg_base
        wk = wk_base << depth
        k_lo_num = (k0_base << depth) + iy * dk_base

        if not _leaf_2d_bernstein_strictly_positive(
            q00_int, g_lo_num, dg_base, wg, k_lo_num, dk_base, wk
        ):
            return False
        if not _leaf_2d_bernstein_strictly_positive(
            detq_int, g_lo_num, dg_base, wg, k_lo_num, dk_base, wk
        ):
            return False

    return True


def verify_tv_svf_certificate(
    certificate: dict,
    expected=None,
    *,
    trajectory=None,
    horizon: int | None = None,
    max_contraction: float | None = None,
    input_kind: str = 'auto',
    g_min: float | None = None,
    g_max: float | None = None,
    k_min: float | None = None,
    k_max: float | None = None,
    contraction: float | None = None,
) -> bool:
    """Return True iff `certificate` is a valid `dexted-dsp/tv-svf/v1` PASS proof."""
    try:
        if type(certificate) is not dict or certificate.get('schema') != _EXPECTED_SCHEMA:
            return False
        mode = certificate.get('mode')
        if mode == 'trajectory':
            traj = trajectory if trajectory is not None else expected
            if traj is None or horizon is None or max_contraction is None:
                return False
            if trajectory is not None and expected is not None and trajectory is not expected:
                return False
            return _verify_trajectory_mode(
                certificate,
                traj,
                horizon=horizon,
                max_contraction=max_contraction,
                input_kind=input_kind,
            )
        if mode == 'parameter_box':
            if expected is not None and all(v is None for v in (g_min, g_max, k_min, k_max)):
                if isinstance(expected, dict):
                    g_min = expected.get('g_min')
                    g_max = expected.get('g_max')
                    k_min = expected.get('k_min')
                    k_max = expected.get('k_max')
                elif isinstance(expected, (list, tuple)) and len(expected) == 4:
                    g_min, g_max, k_min, k_max = expected
                else:
                    return False
            if any(v is None for v in (g_min, g_max, k_min, k_max, contraction)):
                return False
            return _verify_box_mode(
                certificate,
                g_min=g_min,
                g_max=g_max,
                k_min=k_min,
                k_max=k_max,
                contraction=contraction,
            )
        return False
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError, ArithmeticError, MemoryError):
        return False
