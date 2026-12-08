"""Exact zero-dependency stability certification for time-varying Cytomic TPT-SVF.

Provides two exact certification modes under schema `dexted-dsp/tv-svf/v1`:
- Mode A (`mode='trajectory'`): Multi-step matrix-product contraction
  `||A[n+mu-1] ... A[n]||_2 < G_mu` in exact `Fraction` arithmetic across every
  contiguous `horizon`-step window (`1 <= horizon <= 16`, up to 4096 steps).
- Mode B (`mode='parameter_box'`): Arbitrary-rate common quadratic Lyapunov
  stability over a continuous modulation rectangle `[g_min, g_max] x [k_min, k_max]`
  using an exact rational SPD matrix `P > 0` and an adaptive 2D tensor-product
  Bernstein quadtree proving `Q(g, k) = d(g, k)^2 (rho^2 P - A^T P A) > 0`.

Every positive result from `check_tv_svf_trajectory` and `check_tv_svf_box`
passes the independent serialized-proof verifier `verify_tv_svf_certificate`
before reporting `verified = True`.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from math import comb, lcm
import math

from dexted_dsp.certification.gate import CheckResult
from dexted_dsp.filters.model import finite_float
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_json_object

SCHEMA = 'dexted-dsp/tv-svf/v1'
METHOD_TRAJECTORY = 'exact-horizon-product-spd'
METHOD_BOX = 'exact-2d-bernstein-quadtree-lyapunov'
SCOPE_TRAJECTORY = (
    'exact linear real-arithmetic TPT-SVF trajectory contraction; '
    'no fixed-point rounding or nonlinear clipping guarantee'
)
SCOPE_BOX = (
    'exact linear real-arithmetic arbitrary-rate TPT-SVF parameter-box stability; '
    'no fixed-point rounding or nonlinear clipping guarantee'
)

MAX_HORIZON = 16
MAX_TRAJECTORY_STEPS = 4096
MAX_BOX_DEPTH = 20
MAX_BOX_NODES = 65_536
_MAX_RATIONAL_BITS = 262_144
_MAX_LYAPUNOV_DIGITS = 256


def _within_bits(value: Fraction) -> bool:
    return (
        abs(value.numerator).bit_length() <= _MAX_RATIONAL_BITS
        and value.denominator.bit_length() <= _MAX_RATIONAL_BITS
    )


def _positive_finite_float(value, name: str) -> float:
    f = finite_float(value)
    if f <= 0.0:
        raise ValueError(f'{name} must be finite and > 0')
    return f


def _contraction_float(value, name: str) -> float:
    f = finite_float(value)
    if not (0.0 < f < 1.0):
        raise ValueError(f'{name} must lie strictly in (0, 1)')
    return f


def _svf_matrix_exact_from_fracs(
    g: Fraction,
    k: Fraction,
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    d = Fraction(1, 1) + g * g + g * k
    return (
        ((Fraction(1, 1) - g * g - g * k) / d, (-Fraction(2, 1) * g) / d),
        ((Fraction(2, 1) * g) / d, (Fraction(1, 1) - g * g + g * k) / d),
    )


def svf_state_matrix(
    g: float | Fraction,
    k: float | Fraction,
    *,
    exact: bool = False,
) -> tuple[tuple[float, float], tuple[float, float]] | tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    """Return the Cytomic / Zavalishin TPT-SVF zero-input state matrix A(g, k).

    A(g, k) = (1 / (1 + g^2 + g*k)) * [[1 - g^2 - g*k, -2*g], [2*g, 1 - g^2 + g*k]].

    Returns exact `Fraction` entries when `exact=True` or when either argument is
    a `Fraction`; otherwise returns correctly rounded `float` entries.
    """
    use_exact = exact or isinstance(g, Fraction) or isinstance(k, Fraction)
    if isinstance(g, Fraction):
        gf = g
    else:
        gf = Fraction(*_positive_finite_float(g, 'g').as_integer_ratio())
    if isinstance(k, Fraction):
        kf = k
    else:
        kf = Fraction(*_positive_finite_float(k, 'k').as_integer_ratio())
    if gf <= 0 or kf <= 0:
        raise ValueError('g and k must be strictly positive')

    mat = _svf_matrix_exact_from_fracs(gf, kf)
    if use_exact:
        return mat
    return (
        (float(mat[0][0]), float(mat[0][1])),
        (float(mat[1][0]), float(mat[1][1])),
    )


def _mat2_mul_frac(
    a: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
    b: tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]],
) -> tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]:
    return (
        (a[0][0] * b[0][0] + a[0][1] * b[1][0], a[0][0] * b[0][1] + a[0][1] * b[1][1]),
        (a[1][0] * b[0][0] + a[1][1] * b[1][0], a[1][0] * b[0][1] + a[1][1] * b[1][1]),
    )


def _coerce_trajectory(
    trajectory,
    *,
    horizon: int,
    max_steps: int,
    input_kind: str = 'auto',
) -> tuple[str, list, list]:
    if type(horizon) is not int or not 1 <= horizon <= MAX_HORIZON:
        raise ValueError(f'horizon must be an integer in [1, {MAX_HORIZON}]')
    if type(max_steps) is not int or not 1 <= max_steps <= MAX_TRAJECTORY_STEPS:
        raise ValueError(f'max_steps must be an integer in [1, {MAX_TRAJECTORY_STEPS}]')
    if input_kind not in ('auto', 'svf_gk', 'matrices'):
        raise ValueError("input_kind must be 'auto', 'svf_gk', or 'matrices'")
    if isinstance(trajectory, (str, bytes, dict)):
        raise ValueError('trajectory must be a sequence of (g, k) pairs or 2x2 matrices')
    try:
        items = list(trajectory)
    except TypeError as exc:
        raise ValueError('trajectory must be a sequence') from exc
    if len(items) < horizon:
        raise ValueError(f'trajectory length ({len(items)}) must be >= horizon ({horizon})')
    if len(items) > max_steps:
        raise ValueError(f'trajectory length ({len(items)}) exceeds max_steps ({max_steps})')

    resolved = input_kind
    if resolved == 'auto':
        first = items[0]
        if isinstance(first, (str, bytes, dict)):
            raise ValueError('invalid trajectory element')
        try:
            first_seq = list(first)
        except TypeError as exc:
            raise ValueError('trajectory elements must be (g, k) pairs or 2x2 matrices') from exc
        if len(first_seq) != 2:
            raise ValueError('trajectory elements must have length 2')
        if isinstance(first_seq[0], (int, float)) and not isinstance(first_seq[0], bool):
            resolved = 'svf_gk'
        else:
            resolved = 'matrices'

    if resolved == 'svf_gk':
        pairs: list[tuple[float, float]] = []
        hex_out: list[list[str]] = []
        for idx, elem in enumerate(items):
            if isinstance(elem, (str, bytes, dict)):
                raise ValueError(f'trajectory[{idx}] must be a (g, k) pair')
            try:
                pair = list(elem)
            except TypeError as exc:
                raise ValueError(f'trajectory[{idx}] must be a (g, k) pair') from exc
            if len(pair) != 2:
                raise ValueError(f'trajectory[{idx}] must have length 2')
            g_val = _positive_finite_float(pair[0], f'trajectory[{idx}][0]')
            k_val = _positive_finite_float(pair[1], f'trajectory[{idx}][1]')
            pairs.append((g_val, k_val))
            hex_out.append([g_val.hex(), k_val.hex()])
        return 'svf_gk', pairs, hex_out

    mats: list[tuple[tuple[float, float], tuple[float, float]]] = []
    hex_mats: list[list[list[str]]] = []
    for idx, elem in enumerate(items):
        if isinstance(elem, (str, bytes, dict)):
            raise ValueError(f'trajectory[{idx}] must be a 2x2 matrix')
        try:
            rows = list(elem)
        except TypeError as exc:
            raise ValueError(f'trajectory[{idx}] must be a 2x2 matrix') from exc
        if len(rows) != 2:
            raise ValueError(f'trajectory[{idx}] must have 2 rows')
        r0_raw, r1_raw = rows[0], rows[1]
        if isinstance(r0_raw, (str, bytes, dict)) or isinstance(r1_raw, (str, bytes, dict)):
            raise ValueError(f'trajectory[{idx}] rows must be numeric sequences')
        r0 = [finite_float(x) for x in r0_raw]
        r1 = [finite_float(x) for x in r1_raw]
        if len(r0) != 2 or len(r1) != 2:
            raise ValueError(f'trajectory[{idx}] must be 2x2')
        mats.append(((r0[0], r0[1]), (r1[0], r1[1])))
        hex_mats.append([[r0[0].hex(), r0[1].hex()], [r1[0].hex(), r1[1].hex()]])
    return 'matrices', mats, hex_mats


def _trajectory_digest(
    input_kind: str,
    horizon: int,
    max_contraction: float,
    trajectory_hex: list,
) -> str:
    payload = {
        'model': 'tv-svf-trajectory',
        'input_kind': input_kind,
        'horizon': horizon,
        'max_contraction_hex': max_contraction.hex(),
        'trajectory_hex': trajectory_hex,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def certify_tv_svf_trajectory(
    trajectory,
    *,
    horizon: int = 2,
    max_contraction: float = 0.999999,
    max_steps: int = 4096,
    input_kind: str = 'auto',
) -> dict:
    """Certify exact multi-step matrix-product contraction on a finite trajectory."""
    g_bound = _contraction_float(max_contraction, 'max_contraction')
    resolved, parsed_items, trajectory_hex = _coerce_trajectory(
        trajectory, horizon=horizon, max_steps=max_steps, input_kind=input_kind
    )
    digest = _trajectory_digest(resolved, horizon, g_bound, trajectory_hex)
    step_count = len(parsed_items)
    window_count = step_count - horizon + 1

    base = {
        'schema': SCHEMA,
        'method': METHOD_TRAJECTORY,
        'mode': 'trajectory',
        'input_kind': resolved,
        'horizon': horizon,
        'step_count': step_count,
        'window_count': window_count,
        'max_contraction_hex': g_bound.hex(),
        'trajectory_hex': trajectory_hex,
        'input_digest': digest,
        'scope': SCOPE_TRAJECTORY,
    }

    # Precompute exact Fraction state matrices
    exact_mats: list[tuple[tuple[Fraction, Fraction], tuple[Fraction, Fraction]]] = []
    if resolved == 'svf_gk':
        for g_val, k_val in parsed_items:
            mat = _svf_matrix_exact_from_fracs(
                Fraction(*g_val.as_integer_ratio()),
                Fraction(*k_val.as_integer_ratio()),
            )
            exact_mats.append(mat)
    else:
        for (a00, a01), (a10, a11) in parsed_items:
            exact_mats.append((
                (Fraction(*a00.as_integer_ratio()), Fraction(*a01.as_integer_ratio())),
                (Fraction(*a10.as_integer_ratio()), Fraction(*a11.as_integer_ratio())),
            ))

    g_frac = Fraction(*g_bound.as_integer_ratio())
    g_sq = g_frac * g_frac

    for n in range(window_count):
        prod = exact_mats[n]
        for step in range(1, horizon):
            prod = _mat2_mul_frac(exact_mats[n + step], prod)
            if not all(_within_bits(v) for row in prod for v in row):
                return {
                    **base,
                    'status': 'unknown',
                    'certified': False,
                    'strict': True,
                    'failed_window': n,
                    'reason': f'window {n} exceeded exact rational bit budget',
                }

        m00, m01 = prod[0]
        m10, m11 = prod[1]
        w00 = g_sq - (m00 * m00 + m10 * m10)
        w01 = -(m00 * m01 + m10 * m11)
        w11 = g_sq - (m01 * m01 + m11 * m11)
        det_w = w00 * w11 - w01 * w01
        if not all(_within_bits(v) for v in (w00, w01, w11, det_w)):
            return {
                **base,
                'status': 'unknown',
                'certified': False,
                'strict': True,
                'failed_window': n,
                'reason': f'window {n} SPD check exceeded rational bit budget',
            }
        if not (w00 > 0 and w11 > 0 and det_w > 0):
            return {
                **base,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'failed_window': n,
                'reason': f'window {n} fails strict {horizon}-step contraction bound {g_bound:g}',
            }

    return {
        **base,
        'status': 'certified',
        'certified': True,
        'strict': True,
    }


def check_tv_svf_trajectory(
    trajectory,
    *,
    horizon: int = 2,
    max_contraction: float = 0.999999,
    max_steps: int = 4096,
    input_kind: str = 'auto',
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify and independently verify a finite time-varying TPT-SVF trajectory."""
    from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate

    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    g_bound = _contraction_float(max_contraction, 'max_contraction')
    resolved, parsed_items, trajectory_hex = _coerce_trajectory(
        trajectory, horizon=horizon, max_steps=max_steps, input_kind=input_kind
    )
    digest = _trajectory_digest(resolved, horizon, g_bound, trajectory_hex)

    result = certify_tv_svf_trajectory(
        parsed_items,
        horizon=horizon,
        max_contraction=g_bound,
        max_steps=max_steps,
        input_kind=resolved,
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
        valid = verify_tv_svf_certificate(
            parsed,
            parsed_items,
            horizon=horizon,
            max_contraction=g_bound,
            input_kind=resolved,
        )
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


# ---------------------------------------------------------------------------
# Mode B: Continuous parameter-box common quadratic Lyapunov certification
# ---------------------------------------------------------------------------

def _box_digest(g_min: float, g_max: float, k_min: float, k_max: float, contraction: float) -> str:
    payload = {
        'model': 'tv-svf-parameter-box',
        'box_hex': {
            'g_min': g_min.hex(),
            'g_max': g_max.hex(),
            'k_min': k_min.hex(),
            'k_max': k_max.hex(),
        },
        'contraction_hex': contraction.hex(),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def _spectral_radius_strictly_below_exact(g: Fraction, k: Fraction, rho: Fraction) -> bool:
    """Exact Jury test for whether both eigenvalues of A(g, k) satisfy |lambda| < rho."""
    d = Fraction(1, 1) + g * g + g * k
    det_a = (Fraction(1, 1) + g * g - g * k) / d
    tr_a = (Fraction(2, 1) * (Fraction(1, 1) - g * g)) / d
    rho2 = rho * rho
    if not (-rho2 < det_a < rho2):
        return False
    return (rho2 + det_a) > rho * abs(tr_a)


def _solve_3x3(mat: list[list[float]], rhs: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting for a 3x3 real system."""
    a = [row[:] + [rhs[i]] for i, row in enumerate(mat)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-15:
            return None
        a[col], a[piv] = a[piv], a[col]
        div = a[col][col]
        for j in range(col, 4):
            a[col][j] /= div
        for r in range(3):
            if r != col:
                f = a[r][col]
                for j in range(col, 4):
                    a[r][j] -= f * a[col][j]
    return [a[0][3], a[1][3], a[2][3]]


def _discrete_lyapunov_float(g: float, k: float) -> tuple[float, float] | None:
    """Solve P - A(g, k)^T P A(g, k) = I_2 and return normalized (p12 / p11, p22 / p11)."""
    d = 1.0 + g * g + g * k
    a00 = (1.0 - g * g - g * k) / d
    a01 = -2.0 * g / d
    a10 = 2.0 * g / d
    a11 = (1.0 - g * g + g * k) / d

    m = [
        [1.0 - a00 * a00, -2.0 * a00 * a10, -a10 * a10],
        [-a00 * a01, 1.0 - (a00 * a11 + a01 * a10), -a10 * a11],
        [-a01 * a01, -2.0 * a01 * a11, 1.0 - a11 * a11],
    ]
    sol = _solve_3x3(m, [1.0, 0.0, 1.0])
    if sol is None:
        return None
    p11, p12, p22 = sol
    if not (math.isfinite(p11) and math.isfinite(p12) and math.isfinite(p22)):
        return None
    if p11 <= 0.0 or p11 * p22 - p12 * p12 <= 0.0:
        return None
    return p12 / p11, p22 / p11


def _max_gen_eig_sq_float(p12: float, p22: float, samples: list[tuple[float, float]]) -> float:
    """Worst generalized eigenvalue max_{(g,k)} lambda_max(P^{-1} A^T P A) for p11 = 1."""
    det_p = p22 - p12 * p12
    if det_p <= 1e-12 or p22 <= 0.0:
        return float('inf')
    inv00 = p22 / det_p
    inv01 = -p12 / det_p
    inv11 = 1.0 / det_p

    worst = 0.0
    for g, k in samples:
        d = 1.0 + g * g + g * k
        a00 = (1.0 - g * g - g * k) / d
        a01 = -2.0 * g / d
        a10 = 2.0 * g / d
        a11 = (1.0 - g * g + g * k) / d

        # B = A^T P A (symmetric)
        b00 = a00 * a00 + 2.0 * p12 * a00 * a10 + p22 * a10 * a10
        b01 = a00 * a01 + p12 * (a00 * a11 + a10 * a01) + p22 * a10 * a11
        b11 = a01 * a01 + 2.0 * p12 * a01 * a11 + p22 * a11 * a11

        tr_r = inv00 * b00 + 2.0 * inv01 * b01 + inv11 * b11
        det_a = (1.0 + g * g - g * k) / d
        det_r = det_a * det_a
        disc = max(0.0, tr_r * tr_r - 4.0 * det_r)
        lam = 0.5 * (tr_r + math.sqrt(disc))
        if lam > worst:
            worst = lam
    return worst


def _search_common_lyapunov(
    g_min: float,
    g_max: float,
    k_min: float,
    k_max: float,
    rho: float,
    extra_samples: list[tuple[float, float]] | None = None,
) -> tuple[Fraction, Fraction, Fraction] | None:
    """Search for a compact rational SPD matrix P = [[1, p12], [p12, p22]] for the box."""
    # Build deterministic sample grid (corners + geometric/arithmetic interior)
    g_pts = [g_min, g_max] if g_min == g_max else [
        g_min,
        math.sqrt(g_min * math.sqrt(g_min * g_max)),
        math.sqrt(g_min * g_max),
        0.5 * (g_min + g_max),
        math.sqrt(g_max * math.sqrt(g_min * g_max)),
        g_max,
    ]
    k_pts = [k_min, k_max] if k_min == k_max else [
        k_min,
        math.sqrt(k_min * k_max),
        0.5 * (k_min + k_max),
        k_max,
    ]
    samples = [(g, k) for g in g_pts for k in k_pts]
    if extra_samples:
        samples.extend(extra_samples)

    g_geo = math.sqrt(g_min * g_max)
    k_geo = math.sqrt(k_min * k_max)
    g_ari = 0.5 * (g_min + g_max)
    k_ari = 0.5 * (k_min + k_max)

    candidates: list[tuple[float, float]] = []
    for gp, kp in (
        (g_geo, k_geo),
        (g_ari, k_ari),
        (g_min, k_min),
        (g_max, k_min),
        (g_min, k_max),
        (g_max, k_max),
    ):
        sol = _discrete_lyapunov_float(gp, kp)
        if sol is not None:
            candidates.append(sol)

    # Average of corner Lyapunov matrices
    corner_sols = [
        _discrete_lyapunov_float(gp, kp)
        for gp in (g_min, g_max)
        for kp in (k_min, k_max)
    ]
    valid_corners = [s for s in corner_sols if s is not None]
    if valid_corners:
        candidates.append((
            sum(s[0] for s in valid_corners) / len(valid_corners),
            sum(s[1] for s in valid_corners) / len(valid_corners),
        ))

    # Small negative off-diagonal coupling perturbations around I_2
    for alpha in (0.02, 0.05, 0.1, 0.25, 0.5):
        candidates.append((-alpha, 1.0))

    best_p12 = 0.0
    best_p22 = 1.0
    best_val = float('inf')
    for p12, p22 in candidates:
        val = _max_gen_eig_sq_float(p12, p22, samples)
        if val < best_val:
            best_val = val
            best_p12 = p12
            best_p22 = p22

    # 2D coordinate/diagonal pattern search to tighten the worst generalized eigenvalue
    step = 0.25 * max(1.0, abs(best_p12), abs(best_p22))
    dirs = (
        (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0),
        (1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0),
    )
    for _ in range(90):
        improved = False
        for dx, dy in dirs:
            np12 = best_p12 + step * dx
            np22 = best_p22 + step * dy
            if np22 <= np12 * np12 + 1e-9:
                continue
            val = _max_gen_eig_sq_float(np12, np22, samples)
            if val < best_val:
                best_val = val
                best_p12 = np12
                best_p22 = np22
                improved = True
        if not improved:
            step *= 0.5
            if step < 1e-11:
                break

    rho2 = rho * rho
    if not math.isfinite(best_val) or best_val >= rho2:
        return None

    # Quantize (p12, p22) to the most compact rational preserving strict contraction on samples
    for max_den in (64, 256, 1024, 16384, 262144, 1 << 24):
        q12 = Fraction(best_p12).limit_denominator(max_den)
        q22 = Fraction(best_p22).limit_denominator(max_den)
        if q22 <= q12 * q12:
            continue
        if _max_gen_eig_sq_float(float(q12), float(q22), samples) < rho2:
            return Fraction(1, 1), q12, q22

    q12 = Fraction(*best_p12.as_integer_ratio())
    q22 = Fraction(*best_p22.as_integer_ratio())
    if q22 <= q12 * q12:
        return None
    return Fraction(1, 1), q12, q22


def _biv_add(a: list[list[Fraction]], b: list[list[Fraction]], scale_b: Fraction = Fraction(1)) -> list[list[Fraction]]:
    rows = max(len(a), len(b))
    cols = max(len(a[0]), len(b[0]))
    out = [[Fraction(0) for _ in range(cols)] for _ in range(rows)]
    for i in range(len(a)):
        for j in range(len(a[0])):
            out[i][j] += a[i][j]
    for i in range(len(b)):
        for j in range(len(b[0])):
            out[i][j] += scale_b * b[i][j]
    return out


def _biv_mul(a: list[list[Fraction]], b: list[list[Fraction]]) -> list[list[Fraction]]:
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


def _build_q00_and_detq_polys(
    p11: Fraction,
    p12: Fraction,
    p22: Fraction,
    rho: Fraction,
) -> tuple[list[list[Fraction]], list[list[Fraction]]]:
    """Build exact bivariate power-basis polynomials `q00(g, k)` (5x3) and `detQ(g, k)` (9x5)."""
    f0 = Fraction(0)
    f1 = Fraction(1)
    # 3x2 grids: indices [deg_g in 0..2][deg_k in 0..1]
    d_poly = [
        [f1, f0],
        [f0, f1],
        [f1, f0],
    ]
    n00 = [
        [f1, f0],
        [f0, -f1],
        [-f1, f0],
    ]
    n01 = [
        [f0, f0],
        [Fraction(-2), f0],
        [f0, f0],
    ]
    n10 = [
        [f0, f0],
        [Fraction(2), f0],
        [f0, f0],
    ]
    n11 = [
        [f1, f0],
        [f0, f1],
        [-f1, f0],
    ]

    d2 = _biv_mul(d_poly, d_poly)
    rho2 = rho * rho

    # N^T P N
    z53 = [[f0] * 3 for _ in range(5)]
    ntpn_00 = _biv_add(z53, _biv_mul(n00, n00), p11)
    ntpn_00 = _biv_add(ntpn_00, _biv_mul(n00, n10), Fraction(2) * p12)
    ntpn_00 = _biv_add(ntpn_00, _biv_mul(n10, n10), p22)

    ntpn_01 = _biv_add(z53, _biv_mul(n00, n01), p11)
    ntpn_01 = _biv_add(ntpn_01, _biv_add(_biv_mul(n00, n11), _biv_mul(n10, n01)), p12)
    ntpn_01 = _biv_add(ntpn_01, _biv_mul(n10, n11), p22)

    ntpn_11 = _biv_add(z53, _biv_mul(n01, n01), p11)
    ntpn_11 = _biv_add(ntpn_11, _biv_mul(n01, n11), Fraction(2) * p12)
    ntpn_11 = _biv_add(ntpn_11, _biv_mul(n11, n11), p22)

    q00 = _biv_add(_biv_add(z53, d2, rho2 * p11), ntpn_00, -f1)
    q01 = _biv_add(_biv_add(z53, d2, rho2 * p12), ntpn_01, -f1)
    q11 = _biv_add(_biv_add(z53, d2, rho2 * p22), ntpn_11, -f1)

    det_q = _biv_add(_biv_mul(q00, q11), _biv_mul(q01, q01), -f1)
    return q00, det_q


def _power_to_bernstein_1d(coeffs: list[Fraction], x0: Fraction, dx: Fraction) -> list[Fraction]:
    """Convert 1D power polynomial sum c_i x^i to Bernstein basis on [x0, x0 + dx]."""
    d = len(coeffs) - 1
    # Shift and scale to u in [0, 1]
    a = [Fraction(0) for _ in range(d + 1)]
    dx_pows = [Fraction(1)]
    for _ in range(d):
        dx_pows.append(dx_pows[-1] * dx)
    x0_pows = [Fraction(1)]
    for _ in range(d):
        x0_pows.append(x0_pows[-1] * x0)

    for i in range(d + 1):
        ci = coeffs[i]
        if ci == 0:
            continue
        for p in range(i + 1):
            a[p] += ci * comb(i, p) * x0_pows[i - p] * dx_pows[p]

    # Power basis on [0, 1] -> Bernstein basis of degree d
    b = [Fraction(0) for _ in range(d + 1)]
    for r in range(d + 1):
        acc = Fraction(0)
        for p in range(r + 1):
            acc += a[p] * Fraction(comb(r, p), comb(d, p))
        b[r] = acc
    return b


def _biv_power_to_int_bernstein(
    poly: list[list[Fraction]],
    g0: Fraction,
    dg: Fraction,
    k0: Fraction,
    dk: Fraction,
) -> list[list[int]]:
    """Convert 2D power polynomial to positive-denominator-cleared integer 2D Bernstein grid."""
    ng = len(poly)
    nk = len(poly[0])
    # Transform along g for each fixed k power
    mid = [[Fraction(0) for _ in range(nk)] for _ in range(ng)]
    for ik in range(nk):
        col = [poly[ig][ik] for ig in range(ng)]
        b_col = _power_to_bernstein_1d(col, g0, dg)
        for r in range(ng):
            mid[r][ik] = b_col[r]

    # Transform along k for each fixed g Bernstein index
    bern = [_power_to_bernstein_1d(mid[r], k0, dk) for r in range(ng)]

    # Clear positive common denominator
    den = 1
    for row in bern:
        for val in row:
            den = lcm(den, val.denominator)
    return [[val.numerator * (den // val.denominator) for val in row] for row in bern]


def _de_casteljau_split_1d_int(b: list[int]) -> tuple[list[int], list[int]]:
    """Split a 1D integer Bernstein sequence at t = 1/2, scaled by 2^d > 0."""
    d = len(b) - 1
    tri = [list(b)]
    for _ in range(d):
        prev = tri[-1]
        tri.append([prev[i] + prev[i + 1] for i in range(len(prev) - 1)])
    left = [tri[r][0] << (d - r) for r in range(d + 1)]
    right = [tri[d - r][r] << r for r in range(d + 1)]
    return left, right


def _de_casteljau_split_2d_int(
    grid: list[list[int]],
) -> tuple[list[list[int]], list[list[int]], list[list[int]], list[list[int]]]:
    """Split a 2D integer Bernstein grid into (bl, br, tl, tr) quadrants, scaled by 2^(dg+dk)."""
    ng = len(grid)
    nk = len(grid[0])

    # Split along g (axis 0) for each k index
    left_g = [[0] * nk for _ in range(ng)]
    right_g = [[0] * nk for _ in range(ng)]
    for ik in range(nk):
        col = [grid[ig][ik] for ig in range(ng)]
        cl, cr = _de_casteljau_split_1d_int(col)
        for ig in range(ng):
            left_g[ig][ik] = cl[ig]
            right_g[ig][ik] = cr[ig]

    # Split each half along k (axis 1)
    bl: list[list[int]] = []
    tl: list[list[int]] = []
    for ig in range(ng):
        b_lo, b_hi = _de_casteljau_split_1d_int(left_g[ig])
        bl.append(b_lo)
        tl.append(b_hi)

    br: list[list[int]] = []
    tr: list[list[int]] = []
    for ig in range(ng):
        b_lo, b_hi = _de_casteljau_split_1d_int(right_g[ig])
        br.append(b_lo)
        tr.append(b_hi)

    return bl, br, tl, tr


def _eval_biv_frac(poly: list[list[Fraction]], g: Fraction, k: Fraction) -> Fraction:
    total = Fraction(0)
    g_pow = Fraction(1)
    for row in poly:
        k_pow = Fraction(1)
        row_sum = Fraction(0)
        for c in row:
            if c != 0:
                row_sum += c * k_pow
            k_pow *= k
        total += row_sum * g_pow
        g_pow *= g
    return total


def _quadtree_certify_p(
    q00_poly: list[list[Fraction]],
    detq_poly: list[list[Fraction]],
    g0: Fraction,
    dg: Fraction,
    k0: Fraction,
    dk: Fraction,
    max_depth: int,
    max_nodes: int,
) -> tuple[str, dict]:
    """Run adaptive 2D Bernstein quadtree certification for a fixed rational P."""
    root_q00 = _biv_power_to_int_bernstein(q00_poly, g0, dg, k0, dk)
    root_detq = _biv_power_to_int_bernstein(detq_poly, g0, dg, k0, dk)

    stack: list[tuple[int, int, int, list[list[int]], list[list[int]]]] = [
        (0, 0, 0, root_q00, root_detq)
    ]
    cover: list[list[int]] = []
    nodes = 0
    seen_depth = 0

    while stack:
        if nodes >= max_nodes:
            return 'unknown', {'nodes': nodes, 'max_depth': seen_depth}
        ix, iy, depth, b_q00, b_detq = stack.pop()
        nodes += 1
        if depth > seen_depth:
            seen_depth = depth

        # Fast corner check: 2D Bernstein corners equal exact cell-corner values (up to positive scale)
        corners_ok = (
            b_q00[0][0] > 0 and b_q00[-1][0] > 0 and b_q00[0][-1] > 0 and b_q00[-1][-1] > 0
            and b_detq[0][0] > 0 and b_detq[-1][0] > 0 and b_detq[0][-1] > 0 and b_detq[-1][-1] > 0
        )
        if not corners_ok:
            # Locate exact violating corner
            scale = 1 << depth
            for cu, cv, ci, cj in (
                (ix, iy, 0, 0),
                (ix + 1, iy, -1, 0),
                (ix, iy + 1, 0, -1),
                (ix + 1, iy + 1, -1, -1),
            ):
                if b_q00[ci][cj] <= 0 or b_detq[ci][cj] <= 0:
                    g_pt = g0 + dg * Fraction(cu, scale)
                    k_pt = k0 + dk * Fraction(cv, scale)
                    return 'p_violated', {'witness_g': g_pt, 'witness_k': k_pt}

        all_pos = (
            all(v > 0 for row in b_q00 for v in row)
            and all(v > 0 for row in b_detq for v in row)
        )
        if all_pos:
            cover.append([ix, iy, depth])
            continue

        if depth >= max_depth:
            return 'unknown', {'nodes': nodes, 'max_depth': seen_depth}

        # Check exact midpoint of cell before subdividing
        scale2 = 1 << (depth + 1)
        g_mid = g0 + dg * Fraction(2 * ix + 1, scale2)
        k_mid = k0 + dk * Fraction(2 * iy + 1, scale2)
        if _eval_biv_frac(q00_poly, g_mid, k_mid) <= 0 or _eval_biv_frac(detq_poly, g_mid, k_mid) <= 0:
            return 'p_violated', {'witness_g': g_mid, 'witness_k': k_mid}

        if nodes + len(stack) + 4 > max_nodes:
            return 'unknown', {'nodes': nodes, 'max_depth': seen_depth}

        q_bl, q_br, q_tl, q_tr = _de_casteljau_split_2d_int(b_q00)
        d_bl, d_br, d_tl, d_tr = _de_casteljau_split_2d_int(b_detq)
        nd = depth + 1
        stack.append((2 * ix + 1, 2 * iy + 1, nd, q_tr, d_tr))
        stack.append((2 * ix, 2 * iy + 1, nd, q_tl, d_tl))
        stack.append((2 * ix + 1, 2 * iy, nd, q_br, d_br))
        stack.append((2 * ix, 2 * iy, nd, q_bl, d_bl))

    return 'certified', {'nodes': nodes, 'max_depth': seen_depth, 'cover': cover}


def certify_tv_svf_box(
    g_min: float,
    g_max: float,
    k_min: float,
    k_max: float,
    *,
    contraction: float = 0.9999,
    max_depth: int = 10,
    max_nodes: int = 4096,
) -> dict:
    """Certify arbitrary-rate exponential stability on `[g_min, g_max] x [k_min, k_max]`."""
    if type(max_depth) is not int or not 0 <= max_depth <= MAX_BOX_DEPTH:
        raise ValueError(f'max_depth must be an integer in [0, {MAX_BOX_DEPTH}]')
    if type(max_nodes) is not int or not 1 <= max_nodes <= MAX_BOX_NODES:
        raise ValueError(f'max_nodes must be an integer in [1, {MAX_BOX_NODES}]')

    g0_f = _positive_finite_float(g_min, 'g_min')
    g1_f = _positive_finite_float(g_max, 'g_max')
    k0_f = _positive_finite_float(k_min, 'k_min')
    k1_f = _positive_finite_float(k_max, 'k_max')
    if g0_f > g1_f:
        raise ValueError('g_min must be <= g_max')
    if k0_f > k1_f:
        raise ValueError('k_min must be <= k_max')
    rho_f = _contraction_float(contraction, 'contraction')

    digest = _box_digest(g0_f, g1_f, k0_f, k1_f, rho_f)
    base = {
        'schema': SCHEMA,
        'method': METHOD_BOX,
        'mode': 'parameter_box',
        'box_hex': {
            'g_min': g0_f.hex(),
            'g_max': g1_f.hex(),
            'k_min': k0_f.hex(),
            'k_max': k1_f.hex(),
        },
        'contraction_hex': rho_f.hex(),
        'input_digest': digest,
        'scope': SCOPE_BOX,
    }

    g0 = Fraction(*g0_f.as_integer_ratio())
    g1 = Fraction(*g1_f.as_integer_ratio())
    k0 = Fraction(*k0_f.as_integer_ratio())
    k1 = Fraction(*k1_f.as_integer_ratio())
    rho = Fraction(*rho_f.as_integer_ratio())
    dg = g1 - g0
    dk = k1 - k0

    # Step 1: Exact point-wise spectral-radius feasibility check at corners and midpoints
    probe_points = [
        (g0, k0), (g1, k0), (g0, k1), (g1, k1),
        ((g0 + g1) / 2, (k0 + k1) / 2),
        ((g0 + g1) / 2, k0), ((g0 + g1) / 2, k1),
        (g0, (k0 + k1) / 2), (g1, (k0 + k1) / 2),
    ]
    for gp, kp in probe_points:
        if not _spectral_radius_strictly_below_exact(gp, kp, rho):
            return {
                **base,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'witness_g_rational': f'{gp.numerator}/{gp.denominator}',
                'witness_k_rational': f'{kp.numerator}/{kp.denominator}',
                'reason': (
                    f'point (g={float(gp):.6g}, k={float(kp):.6g}) has spectral radius '
                    f'>= contraction {rho_f:g}; no common Lyapunov metric exists'
                ),
            }

    # Step 2: Counterexample-guided search for a common rational SPD matrix P > 0
    extra_samples: list[tuple[float, float]] = []
    for _attempt in range(4):
        found_p = _search_common_lyapunov(g0_f, g1_f, k0_f, k1_f, rho_f, extra_samples=extra_samples)
        if found_p is None:
            return {
                **base,
                'status': 'unknown',
                'certified': False,
                'strict': True,
                'reason': 'could not find a common quadratic Lyapunov metric for the parameter box',
            }
        p11, p12, p22 = found_p
        if not (p11 > 0 and p11 * p22 - p12 * p12 > 0):
            return {
                **base,
                'status': 'unknown',
                'certified': False,
                'strict': True,
                'reason': 'candidate Lyapunov matrix failed strict SPD check',
            }
        if any(
            len(str(v.numerator)) > _MAX_LYAPUNOV_DIGITS or len(str(v.denominator)) > _MAX_LYAPUNOV_DIGITS
            for v in (p11, p12, p22)
        ):
            return {
                **base,
                'status': 'unknown',
                'certified': False,
                'strict': True,
                'reason': 'candidate Lyapunov matrix exceeded rational digit cap',
            }

        q00_poly, detq_poly = _build_q00_and_detq_polys(p11, p12, p22, rho)
        status, info = _quadtree_certify_p(
            q00_poly, detq_poly, g0, dg, k0, dk, max_depth, max_nodes
        )
        if status == 'certified':
            return {
                **base,
                'status': 'certified',
                'certified': True,
                'strict': True,
                'lyapunov_p': {
                    'p11': f'{p11.numerator}/{p11.denominator}',
                    'p12': f'{p12.numerator}/{p12.denominator}',
                    'p22': f'{p22.numerator}/{p22.denominator}',
                },
                'nodes': info['nodes'],
                'max_depth': info['max_depth'],
                'cover': info['cover'],
            }
        if status == 'p_violated':
            wg = info['witness_g']
            wk = info['witness_k']
            if not _spectral_radius_strictly_below_exact(wg, wk, rho):
                return {
                    **base,
                    'status': 'condition_failed',
                    'certified': False,
                    'strict': True,
                    'witness_g_rational': f'{wg.numerator}/{wg.denominator}',
                    'witness_k_rational': f'{wk.numerator}/{wk.denominator}',
                    'reason': (
                        f'point (g={float(wg):.6g}, k={float(wk):.6g}) has spectral radius '
                        f'>= contraction {rho_f:g}; no common Lyapunov metric exists'
                    ),
                }
            extra_samples.append((float(wg), float(wk)))
            continue
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'nodes': info.get('nodes'),
            'max_depth': info.get('max_depth'),
            'reason': '2D Bernstein quadtree depth or node budget exhausted',
        }

    return {
        **base,
        'status': 'unknown',
        'certified': False,
        'strict': True,
        'reason': 'counterexample-guided common Lyapunov search did not converge',
    }


def check_tv_svf_box(
    g_min: float,
    g_max: float,
    k_min: float,
    k_max: float,
    *,
    contraction: float = 0.9999,
    max_depth: int = 10,
    max_nodes: int = 4096,
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify and independently verify a continuous TPT-SVF parameter box."""
    from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate

    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')

    g0_f = _positive_finite_float(g_min, 'g_min')
    g1_f = _positive_finite_float(g_max, 'g_max')
    k0_f = _positive_finite_float(k_min, 'k_min')
    k1_f = _positive_finite_float(k_max, 'k_max')
    if g0_f > g1_f:
        raise ValueError('g_min must be <= g_max')
    if k0_f > k1_f:
        raise ValueError('k_min must be <= k_max')
    rho_f = _contraction_float(contraction, 'contraction')

    digest = _box_digest(g0_f, g1_f, k0_f, k1_f, rho_f)
    result = certify_tv_svf_box(
        g0_f,
        g1_f,
        k0_f,
        k1_f,
        contraction=rho_f,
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
        valid = verify_tv_svf_certificate(
            parsed,
            g_min=g0_f,
            g_max=g1_f,
            k_min=k0_f,
            k_max=k1_f,
            contraction=rho_f,
        )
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
