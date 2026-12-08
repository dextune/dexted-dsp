"""Zero-dependency Chebyshev LDL* Rational Sum-of-Squares positivity certificates.

Implements `dexted-dsp/rational-sos/v1` certificates for 1..16 strictly
Schur-stable second-order sections (expanded gap degree 2d <= 32). Every
accepted certificate encodes an exact rational Markov-Lukacs identity in the
Chebyshev basis T_0(c), ..., T_d(c) with strictly positive diagonal weights
D0 > 0 and nonnegative weights D1 >= 0, verified independently in monomial basis
by `verify_rational_sos.py`.
"""
from __future__ import annotations

import decimal
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from typing import Sequence

from dexted_dsp.certification._exact_poly import (
    MAX_INTEGER_BITS,
    WorkBudget,
    evaluate,
    sturm_summary,
)
from dexted_dsp.certification.gate import (
    CheckResult,
    _build_diagnostic_witness,
    _validate_optional_fs,
)
from dexted_dsp.certification.prepared import PreparedCascade, prepare_cascade
from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
from dexted_dsp.filters.cascade import ResourceLimitError
from dexted_dsp.filters.model import Biquad, coerce_sos, positive_gamma
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_json_object

SCHEMA = 'dexted-dsp/rational-sos/v1'
METHOD = 'chebyshev-ldl-rational-sos'
BASIS = 'chebyshev_T'
SCOPE = (
    'fixed real LTI cascade; exact represented coefficients; strict Schur denominators; '
    'rational sum-of-squares positivity on [-1, 1]; no runtime-roundoff guarantee'
)
MAX_RATIONAL_SOS_SECTIONS = 16
MAX_RATIONAL_SOS_DEGREE = 32
_DEFAULT_MAX_RATIONAL_BITS = 12_000
_DEFAULT_EPS_FACTORS = (
    Decimal('0.25'),
    Decimal('0.05'),
    Decimal('0.01'),
    Decimal('0.001'),
    Decimal('0.00001'),
)

_D0 = Decimal(0)
_D1 = Decimal(1)
_D2 = Decimal(2)
_DHALF = Decimal('0.5')
_DQUARTER = Decimal('0.25')


def _rational_str(value: Fraction) -> str:
    return f'{value.numerator}/{value.denominator}'


def _input_digest(rows: tuple[Biquad, ...], gamma: float, precision: str) -> str:
    payload = {
        'gamma_hex': gamma.hex(),
        'model': 'fixed-real-lti-sos',
        'precision': precision,
        'sections_hex': [row.hex_coefficients() for row in rows],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(raw).hexdigest()


def _coerce_source(source, precision: str) -> tuple[tuple[Biquad, ...], PreparedCascade | None]:
    if precision not in ('float32', 'float64'):
        raise ValueError('precision must be float32 or float64')
    if isinstance(source, PreparedCascade):
        if source.precision != precision:
            raise ValueError(
                f'PreparedCascade precision {source.precision!r} does not match requested {precision!r}'
            )
        return source.sections, source
    if isinstance(source, Biquad):
        return (source,), None
    if isinstance(source, (list, tuple)) and source and all(isinstance(s, Biquad) for s in source):
        return tuple(source), None
    rows = coerce_sos(source, precision=precision)
    return rows, None


def _monomial_to_chebyshev_exact(coeffs: Sequence[Fraction]) -> list[Fraction]:
    """Convert ascending monomial polynomial to exact Chebyshev T_0..T_n coefficients."""
    if not coeffs:
        return [Fraction(0)]
    acc: list[Fraction] = [coeffs[-1]]
    for idx in range(len(coeffs) - 2, -1, -1):
        nxt = [Fraction(0)] * (len(acc) + 1)
        if acc[0]:
            nxt[1] += acc[0]
        for k in range(1, len(acc)):
            val = acc[k]
            if val:
                half = val / 2
                nxt[k - 1] += half
                nxt[k + 1] += half
        nxt[0] += coeffs[idx]
        acc = nxt
    return acc


def _dec_from_fraction(val: Fraction, ctx: decimal.Context) -> Decimal:
    return ctx.divide(Decimal(val.numerator), Decimal(val.denominator))


def _cheb_eval_dec(cheb: Sequence[Decimal], c: Decimal) -> Decimal:
    """Evaluate a Chebyshev series at real c in [-1, 1] via Clenshaw's algorithm."""
    b_next = _D0
    b_curr = _D0
    two_c = c + c
    for k in range(len(cheb) - 1, 0, -1):
        b_curr, b_next = cheb[k] + two_c * b_curr - b_next, b_curr
    return cheb[0] + c * b_curr - b_next


def _estimate_q_min_dec(cheb: Sequence[Decimal], deg: int) -> Decimal:
    """Estimate min_{c in [-1, 1]} Q(c) using Chebyshev grid + local zoom refinement."""
    m_grid = max(128, 16 * max(1, deg))
    best_c = _D0
    best_v: Decimal | None = None
    for k in range(m_grid + 1):
        c = Decimal(str(math.cos(math.pi * k / m_grid)))
        val = _cheb_eval_dec(cheb, c)
        if best_v is None or val < best_v:
            best_v = val
            best_c = c

    assert best_v is not None
    # Two-stage local zoom around the sample minimum to resolve sharp high-Q dips.
    span = Decimal(str(math.pi / m_grid))
    for _ in range(3):
        lo = max(-_D1, best_c - span)
        hi = min(_D1, best_c + span)
        step = (hi - lo) / Decimal(32)
        if step <= _D0:
            break
        for j in range(33):
            c = lo + step * j
            val = _cheb_eval_dec(cheb, c)
            if val < best_v:
                best_v = val
                best_c = c
        span = step * _D2
    return best_v


def _dc_mul(a: tuple[Decimal, Decimal], b: tuple[Decimal, Decimal]) -> tuple[Decimal, Decimal]:
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


def _dc_div(a: tuple[Decimal, Decimal], b: tuple[Decimal, Decimal]) -> tuple[Decimal, Decimal] | None:
    br, bi = b
    denom = br * br + bi * bi
    if denom == _D0:
        return None
    return (a[0] * br + a[1] * bi) / denom, (a[1] * br - a[0] * bi) / denom


def _dc_abs_approx(z: tuple[Decimal, Decimal]) -> float:
    return math.hypot(float(z[0]), float(z[1]))


def _dc_abs_dec(z: tuple[Decimal, Decimal]) -> Decimal:
    return (z[0] * z[0] + z[1] * z[1]).sqrt()


def _cheb_eval_and_deriv_dc(
    cheb: Sequence[Decimal],
    z: tuple[Decimal, Decimal],
) -> tuple[tuple[Decimal, Decimal], tuple[Decimal, Decimal]]:
    """Evaluate Chebyshev series P(z) and P'(z) at Decimal complex z."""
    n = len(cheb) - 1
    if n == 0:
        return (cheb[0], _D0), (_D0, _D0)
    zr, zi = z
    two_zr, two_zi = zr + zr, zi + zi
    t_pr, t_pi = _D1, _D0
    t_cr, t_ci = zr, zi
    dt_pr, dt_pi = _D0, _D0
    dt_cr, dt_ci = _D1, _D0
    vr = cheb[0] + cheb[1] * zr
    vi = cheb[1] * zi
    dvr = cheb[1]
    dvi = _D0
    for k in range(2, n + 1):
        t_nr = two_zr * t_cr - two_zi * t_ci - t_pr
        t_ni = two_zr * t_ci + two_zi * t_cr - t_pi
        dt_nr = (t_cr + t_cr) + (two_zr * dt_cr - two_zi * dt_ci) - dt_pr
        dt_ni = (t_ci + t_ci) + (two_zr * dt_ci + two_zi * dt_cr) - dt_pi
        ck = cheb[k]
        if ck != _D0:
            vr += ck * t_nr
            vi += ck * t_ni
            dvr += ck * dt_nr
            dvi += ck * dt_ni
        t_pr, t_pi, t_cr, t_ci = t_cr, t_ci, t_nr, t_ni
        dt_pr, dt_pi, dt_cr, dt_ci = dt_cr, dt_ci, dt_nr, dt_ni
    return (vr, vi), (dvr, dvi)


def _newton_polygon_radii_dec(mono: Sequence[Decimal]) -> list[float]:
    """Compute Bini's initial root radii from the upper convex hull of (k, log|a_k|)."""
    n = len(mono) - 1
    pts: list[tuple[int, float]] = []
    for k, coeff in enumerate(mono):
        if coeff != _D0:
            ac = abs(coeff)
            pts.append((k, float(ac.ln())))
    if len(pts) < 2:
        return [1.2] * n

    hull: list[tuple[int, float]] = []
    for pt in pts:
        while len(hull) >= 2:
            x1, y1 = hull[-2]
            x2, y2 = hull[-1]
            x3, y3 = pt
            if (x2 - x1) * (y3 - y2) >= (y2 - y1) * (x3 - x2):
                hull.pop()
            else:
                break
        hull.append(pt)

    radii: list[float] = []
    for (k1, y1), (k2, y2) in zip(hull, hull[1:]):
        span = k2 - k1
        log_r = max(-25.0, min(25.0, (y1 - y2) / span))
        radii.extend([math.exp(log_r)] * span)
    while len(radii) < n:
        radii.append(1.2)
    return radii[:n]


def _aberth_ehrlich_roots_dec(
    mono: Sequence[Decimal],
    cheb: Sequence[Decimal],
    *,
    tol_exp: int,
    max_iter: int = 350,
) -> list[tuple[Decimal, Decimal]] | None:
    """Arbitrary-precision stdlib Decimal Aberth-Ehrlich complex root finder."""
    n = len(mono) - 1
    while n > 0 and mono[n] == _D0:
        n -= 1
    if n <= 0:
        return []
    m = list(mono[: n + 1])
    ch = list(cheb[: n + 1])
    if n == 1:
        return [(-m[0] / m[1], _D0)]
    if n == 2:
        a, b, c = m[2], m[1], m[0]
        disc = b * b - Decimal(4) * a * c
        two_a = a + a
        if disc >= _D0:
            s = disc.sqrt()
            return [((-b + s) / two_a, _D0), ((-b - s) / two_a, _D0)]
        s = (-disc).sqrt()
        re = -b / two_a
        im = s / two_a
        return [(re, im), (re, -im)]

    radii = _newton_polygon_radii_dec(m)
    roots: list[tuple[Decimal, Decimal]] = []
    for k in range(n):
        angle = 2.0 * math.pi * k / n + 0.123456789 + 0.0173205 * (k % 7)
        r = radii[k]
        re = r * math.cos(angle)
        im = r * math.sin(angle)
        if abs(im) < 1e-3:
            im += 0.15 if k % 2 == 0 else -0.15
        roots.append((Decimal(str(re)), Decimal(str(im))))

    tol = Decimal(10) ** (-tol_exp)
    loose_tol = Decimal(10) ** (-max(12, tol_exp // 2))
    threshold_cheb = Decimal('1.5')
    nudge = (Decimal('1e-12'), Decimal('1.3e-12'))

    max_rel = _D1
    for _ in range(max_iter):
        max_rel = _D0
        for i in range(n):
            z = roots[i]
            az = _dc_abs_dec(z)
            if az <= threshold_cheb:
                pz, dpz = _cheb_eval_and_deriv_dc(ch, z)
                if pz[0] == _D0 and pz[1] == _D0:
                    continue
                newton = _dc_div(pz, dpz)
                if newton is None:
                    roots[i] = (z[0] + nudge[0], z[1] + nudge[1])
                    max_rel = max(max_rel, Decimal('1e-6'))
                    continue
            else:
                inv_z = _dc_div((_D1, _D0), z)
                if inv_z is None:
                    return None
                wr, wi = inv_z
                # P(z)/z^n = m[0]*w^n + m[1]*w^(n-1) + ... + m[n]
                # P'(z)/z^(n-1) = 1*m[1]*w^(n-1) + 2*m[2]*w^(n-2) + ... + n*m[n]
                pr, pi = m[0], _D0
                for k in range(1, n + 1):
                    pr, pi = pr * wr - pi * wi + m[k], pr * wi + pi * wr
                dpr, dpi = m[1], _D0
                for k in range(2, n + 1):
                    dpr, dpi = dpr * wr - dpi * wi + Decimal(k) * m[k], dpr * wi + dpi * wr
                if pr == _D0 and pi == _D0:
                    continue
                ratio = _dc_div((pr, pi), (dpr, dpi))
                if ratio is None:
                    roots[i] = (z[0] * (Decimal(1) + nudge[0]), z[1] + nudge[1])
                    max_rel = max(max_rel, Decimal('1e-6'))
                    continue
                newton = _dc_mul(z, ratio)

            sr, si = _D0, _D0
            for j in range(n):
                if j != i:
                    diff = (z[0] - roots[j][0], z[1] - roots[j][1])
                    inv_d = _dc_div((_D1, _D0), diff)
                    if inv_d is not None:
                        sr += inv_d[0]
                        si += inv_d[1]
            prod = _dc_mul(newton, (sr, si))
            denom = (_D1 - prod[0], -prod[1])
            step = _dc_div(newton, denom)
            if step is None:
                step = (newton[0] * _DHALF, newton[1] * _DHALF)
            nxt = (z[0] - step[0], z[1] - step[1])
            if not (nxt[0].is_finite() and nxt[1].is_finite()):
                return None
            roots[i] = nxt
            rel = _dc_abs_dec(step) / max(_D1, _dc_abs_dec(nxt))
            if rel > max_rel:
                max_rel = rel
        if max_rel <= tol:
            return roots

    if max_rel <= loose_tol:
        return roots
    return None


def _classify_roots_dec(
    roots: Sequence[tuple[Decimal, Decimal]],
) -> tuple[list[tuple[Decimal, Decimal]], list[Decimal], list[Decimal]] | None:
    """Partition Decimal complex roots into conjugate pairs (a, b), real r > 1, and real r < -1."""
    n = len(roots)
    used = [False] * n
    pairs: list[tuple[Decimal, Decimal]] = []
    pos_reals: list[Decimal] = []
    neg_reals: list[Decimal] = []

    real_imag_tol = Decimal('1e-12')
    pair_dist_tol = Decimal('1e-6')
    order = sorted(range(n), key=lambda idx: abs(roots[idx][1]), reverse=True)

    for idx in order:
        if used[idx]:
            continue
        zr, zi = roots[idx]
        scale = max(_D1, abs(zr))
        if abs(zi) <= real_imag_tol * scale and abs(zr) > _D1:
            continue
        best_j = -1
        best_dist: Decimal | None = None
        for j in range(n):
            if j == idx or used[j]:
                continue
            dr = roots[j][0] - zr
            di = roots[j][1] + zi
            dist = (dr * dr + di * di).sqrt()
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_j = j
        if best_j >= 0 and best_dist is not None and best_dist <= pair_dist_tol * max(_D1, _dc_abs_dec(roots[idx])):
            used[idx] = True
            used[best_j] = True
            a = _DHALF * (zr + roots[best_j][0])
            b = _DHALF * (abs(zi) + abs(roots[best_j][1]))
            pairs.append((a, b))
        elif abs(zr) > _D1 and abs(zi) <= Decimal('1e-8') * scale:
            continue
        else:
            return None

    for idx in range(n):
        if used[idx]:
            continue
        zr = roots[idx][0]
        if zr > _D1:
            pos_reals.append(zr)
        elif zr < -_D1:
            neg_reals.append(zr)
        else:
            return None

    return pairs, pos_reals, neg_reals


def _cheb_mul_dec(a: Sequence[Decimal], b: Sequence[Decimal]) -> list[Decimal]:
    out = [_D0] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai == _D0:
            continue
        for j, bj in enumerate(b):
            if bj == _D0:
                continue
            prod = _DHALF * ai * bj
            out[i + j] += prod
            out[abs(i - j)] += prod
    return out


def _cheb_mul_one_minus_c2_dec(p: Sequence[Decimal]) -> list[Decimal]:
    out = [_D0] * (len(p) + 2)
    for m, val in enumerate(p):
        if val == _D0:
            continue
        out[m] += _DHALF * val
        out[m + 2] -= _DQUARTER * val
        out[abs(m - 2)] -= _DQUARTER * val
    return out


def _pivoted_ldl_compress_dec(
    gram: list[list[Decimal]],
    tol_rel: Decimal,
) -> list[tuple[Decimal, list[Decimal]]]:
    """Compress a symmetric PSD Decimal matrix into <= m rank-1 terms via pivoted LDL*."""
    m = len(gram)
    if m == 0:
        return []
    mat = [row[:] for row in gram]
    max_diag = max(mat[i][i] for i in range(m))
    if max_diag <= _D0:
        return []
    tol = tol_rel * max_diag
    terms: list[tuple[Decimal, list[Decimal]]] = []
    for _ in range(m):
        pivot_idx = max(range(m), key=lambda i: mat[i][i])
        piv = mat[pivot_idx][pivot_idx]
        if piv <= tol or not piv.is_finite():
            break
        col = [mat[i][pivot_idx] / piv for i in range(m)]
        terms.append((piv, col))
        for i in range(m):
            ci = piv * col[i]
            if ci == _D0:
                continue
            row_i = mat[i]
            for j in range(m):
                row_i[j] -= ci * col[j]
    return terms


def _build_markov_lukacs_grams_dec(
    lead_pos: Decimal,
    pairs: Sequence[tuple[Decimal, Decimal]],
    pos_reals: Sequence[Decimal],
    neg_reals: Sequence[Decimal],
    d: int,
    compress_tol: Decimal,
) -> tuple[list[list[Decimal]], list[list[Decimal]]] | None:
    """Build Chebyshev-basis Decimal Gram matrices (G0, G1) of sizes (d+1)x(d+1) and d x d."""
    factors: list[tuple[list[tuple[Decimal, list[Decimal]]], list[tuple[Decimal, list[Decimal]]]]] = []

    for a, b in pairs:
        a_terms: list[tuple[Decimal, list[Decimal]]] = [(_D1, [-a, _D1])]
        if b > _D0:
            a_terms.append((b * b, [_D1, _D0]))
        factors.append((a_terms, []))

    reals: list[tuple[int, Decimal]] = [(1, r) for r in pos_reals] + [(-1, r) for r in neg_reals]
    idx = 0
    while idx + 1 < len(reals):
        s1, r1 = reals[idx]
        s2, r2 = reals[idx + 1]
        idx += 2
        if s1 == 1 and s2 == 1:
            u, v = r1 - _D1, r2 - _D1
            half_uv = _DHALF * (u + v)
            a_terms = [(_D1 + half_uv, [_D1, -_D1]), (u * v, [_D1, _D0])]
            b_terms = [(half_uv, [_D1])]
        elif s1 == -1 and s2 == -1:
            u, v = -r1 - _D1, -r2 - _D1
            half_uv = _DHALF * (u + v)
            a_terms = [(_D1 + half_uv, [_D1, _D1]), (u * v, [_D1, _D0])]
            b_terms = [(half_uv, [_D1])]
        else:
            if s1 == 1:
                u, v = r1 - _D1, -r2 - _D1
            else:
                u, v = r2 - _D1, -r1 - _D1
            a_terms = [
                (_DHALF * u, [_D1, _D1]),
                (_DHALF * v, [_D1, -_D1]),
                (u * v, [_D1, _D0]),
            ]
            b_terms = [(_D1 + _DHALF * (u + v), [_D1])]
        factors.append((a_terms, b_terms))

    if idx < len(reals):
        s1, r1 = reals[idx]
        if s1 == 1:
            u = r1 - _D1
            a_terms = [(u, [_D1, _D0]), (_DHALF, [_D1, -_D1])]
            b_terms = [(_DHALF, [_D1])]
        else:
            u = -r1 - _D1
            a_terms = [(u, [_D1, _D0]), (_DHALF, [_D1, _D1])]
            b_terms = [(_DHALF, [_D1])]
        factors.append((a_terms, b_terms))

    if len(factors) > d:
        return None

    cur_a: list[tuple[Decimal, list[Decimal]]] = [(lead_pos, [_D1])]
    cur_b: list[tuple[Decimal, list[Decimal]]] = []
    cur_deg = 0

    for fa, fb in factors:
        nxt_deg = cur_deg + 1
        g0 = [[_D0] * (nxt_deg + 1) for _ in range(nxt_deg + 1)]
        g1 = [[_D0] * nxt_deg for _ in range(nxt_deg)]

        def _add_outer(mat: list[list[Decimal]], w: Decimal, vec: Sequence[Decimal]) -> None:
            if w <= _D0:
                return
            lim = len(mat)
            for i in range(min(len(vec), lim)):
                vi = vec[i]
                if vi == _D0:
                    continue
                wvi = w * vi
                row_i = mat[i]
                for j in range(min(len(vec), lim)):
                    vj = vec[j]
                    if vj != _D0:
                        row_i[j] += wvi * vj

        for w1, p1 in cur_a:
            for w2, p2 in fa:
                _add_outer(g0, w1 * w2, _cheb_mul_dec(p1, p2))
        for w1, q1 in cur_b:
            for w2, q2 in fb:
                prod = _cheb_mul_one_minus_c2_dec(_cheb_mul_dec(q1, q2))
                _add_outer(g0, w1 * w2, prod)

        for w1, p1 in cur_a:
            for w2, q2 in fb:
                _add_outer(g1, w1 * w2, _cheb_mul_dec(p1, q2))
        for w1, q1 in cur_b:
            for w2, p2 in fa:
                _add_outer(g1, w1 * w2, _cheb_mul_dec(q1, p2))

        cur_a = _pivoted_ldl_compress_dec(g0, compress_tol)
        cur_b = _pivoted_ldl_compress_dec(g1, compress_tol)
        cur_deg = nxt_deg

    final_g0 = [[_D0] * (d + 1) for _ in range(d + 1)]
    final_g1 = [[_D0] * d for _ in range(d)]
    for w, vec in cur_a:
        for i in range(min(len(vec), d + 1)):
            for j in range(min(len(vec), d + 1)):
                final_g0[i][j] += w * vec[i] * vec[j]
    for w, vec in cur_b:
        for i in range(min(len(vec), d)):
            for j in range(min(len(vec), d)):
                final_g1[i][j] += w * vec[i] * vec[j]
    return final_g0, final_g1


def _cheb_u_basis_vectors(d: int) -> list[list[int]]:
    """Return exact integer Chebyshev-T coordinates of U_0, ..., U_{d-1}."""
    if d <= 0:
        return []
    vecs: list[list[int]] = [[1]]
    if d >= 2:
        vecs.append([0, 2])
    for m in range(2, d):
        prev2 = vecs[m - 2]
        cur = prev2 + [0] * (m + 1 - len(prev2))
        cur[m] += 2
        vecs.append(cur)
    return vecs


def _poly_cheb_from_grams_exact(
    g0: Sequence[Sequence[Fraction]],
    g1: Sequence[Sequence[Fraction]],
    d: int,
) -> list[Fraction]:
    """Compute exact Chebyshev-T coefficients of v^T G0 v + (1 - c^2) u^T G1 u."""
    out = [Fraction(0)] * (2 * d + 1)
    half = Fraction(1, 2)
    quarter = Fraction(1, 4)

    for i in range(d + 1):
        diag = g0[i][i]
        if diag:
            if i == 0:
                out[0] += diag
            else:
                hd = diag * half
                out[2 * i] += hd
                out[0] += hd
        for j in range(i + 1, d + 1):
            off = g0[i][j]
            if off:
                out[i + j] += off
                out[j - i] += off

    if d >= 1:
        b_cheb = [Fraction(0)] * (2 * d - 1)
        for i in range(d):
            diag = g1[i][i]
            if diag:
                if i == 0:
                    b_cheb[0] += diag
                else:
                    hd = diag * half
                    b_cheb[2 * i] += hd
                    b_cheb[0] += hd
            for j in range(i + 1, d):
                off = g1[i][j]
                if off:
                    b_cheb[i + j] += off
                    b_cheb[j - i] += off

        for m, val in enumerate(b_cheb):
            if val:
                out[m] += val * half
                out[m + 2] -= val * quarter
                out[abs(m - 2)] -= val * quarter

    return out


def _project_residual_into_g0(
    g0: list[list[Fraction]],
    residual: list[Fraction],
    d: int,
) -> None:
    """Exact Peyrl-Parrilo affine projection of Chebyshev residual onto symmetric G0."""
    rem = list(residual)
    for k in range(2 * d, 1, -1):
        rk = rem[k]
        if not rk:
            continue
        a = k // 2
        b = k - a
        if a == b:
            g0[a][a] += 2 * rk
            rem[0] -= rk
        else:
            g0[a][b] += rk
            g0[b][a] += rk
            rem[b - a] -= rk
        rem[k] = Fraction(0)

    if d >= 1 and rem[1]:
        delta = rem[1] / 2
        g0[0][1] += delta
        g0[1][0] += delta
        rem[1] = Fraction(0)

    if rem[0]:
        g0[0][0] += rem[0]
        rem[0] = Fraction(0)


def _exact_ldl(
    gram: Sequence[Sequence[Fraction]],
    *,
    strict_positive: bool,
    max_rational_bits: int,
) -> tuple[list[list[Fraction]], list[Fraction]] | None:
    """Exact rational LDL* factorization with strict bit-budget enforcement."""
    n = len(gram)
    if n == 0:
        return [], []
    lower = [[Fraction(1) if i == j else Fraction(0) for j in range(n)] for i in range(n)]
    diag = [Fraction(0)] * n

    def _within_bits(val: Fraction) -> bool:
        return (
            abs(val.numerator).bit_length() <= max_rational_bits
            and val.denominator.bit_length() <= max_rational_bits
        )

    for j in range(n):
        acc = gram[j][j]
        for k in range(j):
            lk = lower[j][k]
            if lk and diag[k]:
                acc -= lk * lk * diag[k]
        if not _within_bits(acc):
            return None
        if strict_positive:
            if acc <= 0:
                return None
        else:
            if acc < 0:
                return None
        diag[j] = acc
        for i in range(j + 1, n):
            val = gram[i][j]
            for k in range(j):
                lik = lower[i][k]
                ljk = lower[j][k]
                if lik and ljk and diag[k]:
                    val -= lik * ljk * diag[k]
            if acc == 0:
                if val != 0:
                    return None
                lower[i][j] = Fraction(0)
            else:
                entry = val / acc
                if not _within_bits(entry):
                    return None
                lower[i][j] = entry
    return lower, diag


def _quantize_dec_dyadic(val: Decimal, shift: int) -> Fraction:
    scale = Decimal(1 << shift)
    rounded = int((val * scale).to_integral_value(rounding=decimal.ROUND_HALF_EVEN))
    return Fraction(rounded, 1 << shift)


def _attempt_sos_construction(
    q_scaled_mono: Sequence[Fraction],
    q_cheb_exact: Sequence[Fraction],
    d: int,
    *,
    max_rational_bits: int,
) -> tuple[list[list[Fraction]], list[Fraction], list[list[Fraction]], list[Fraction]] | None:
    """Attempt exact Chebyshev LDL* SOS construction using adaptive Decimal precision."""
    deg = len(q_scaled_mono) - 1
    u_basis = _cheb_u_basis_vectors(d)

    # First estimate q_min at moderate precision to size the working decimal precision.
    with decimal.localcontext() as probe_ctx:
        probe_ctx.prec = 70
        q_cheb_probe = [_dec_from_fraction(x, probe_ctx) for x in q_cheb_exact]
        q_min_probe = _estimate_q_min_dec(q_cheb_probe, deg)
        if not q_min_probe.is_finite() or q_min_probe <= _D0:
            probe_ctx.prec = 140
            q_cheb_probe = [_dec_from_fraction(x, probe_ctx) for x in q_cheb_exact]
            q_min_probe = _estimate_q_min_dec(q_cheb_probe, deg)
            if not q_min_probe.is_finite() or q_min_probe <= _D0:
                return None
        neg_log10 = max(0, int(-q_min_probe.log10())) if q_min_probe < _D1 else 0

    work_prec = max(60, min(180, neg_log10 + 40))
    tol_exp = max(24, min(work_prec - 14, neg_log10 + 20))
    compress_tol = Decimal(10) ** (-max(26, work_prec - 10))

    with decimal.localcontext() as ctx:
        ctx.prec = work_prec
        q_cheb_d = [_dec_from_fraction(x, ctx) for x in q_cheb_exact]
        q_mono_d = [_dec_from_fraction(x, ctx) for x in q_scaled_mono]
        q_min = _estimate_q_min_dec(q_cheb_d, deg)
        if not q_min.is_finite() or q_min <= _D0:
            return None

        for factor in _DEFAULT_EPS_FACTORS:
            eps = factor * q_min / Decimal(d + 1)
            if not eps.is_finite() or eps <= _D0:
                continue

            const_shift = Decimal(d + 1) * eps
            pert_mono = list(q_mono_d)
            pert_mono[0] -= const_shift
            pert_cheb = list(q_cheb_d)
            pert_cheb[0] -= const_shift

            if _estimate_q_min_dec(pert_cheb, deg) <= _D0:
                continue

            roots = _aberth_ehrlich_roots_dec(pert_mono, pert_cheb, tol_exp=tol_exp)
            if roots is None or len(roots) != deg:
                continue

            classified = _classify_roots_dec(roots)
            if classified is None:
                continue
            pairs, pos_reals, neg_reals = classified

            lead_pos = abs(pert_mono[-1])
            if not lead_pos.is_finite() or lead_pos <= _D0:
                continue

            grams = _build_markov_lukacs_grams_dec(
                lead_pos, pairs, pos_reals, neg_reals, d, compress_tol
            )
            if grams is None:
                continue
            g0_d, g1_d = grams

            # Exact Chebyshev identity: (d + 1) * eps = eps * T_0^2 + sum_{k=1}^d eps*(T_k^2 + (1-c^2)U_{k-1}^2)
            for k in range(d + 1):
                g0_d[k][k] += eps
            for vec in u_basis:
                for i, ui in enumerate(vec):
                    if ui == 0:
                        continue
                    dui = Decimal(ui)
                    for j, uj in enumerate(vec):
                        if uj != 0:
                            g1_d[i][j] += eps * dui * Decimal(uj)

            eps_bits = max(0, int(math.ceil(-float(eps.ln()) / math.log(2.0)))) if eps < _D1 else 0
            quant_shift = max(48, min(320, eps_bits + 24))

            g0_q = [[Fraction(0)] * (d + 1) for _ in range(d + 1)]
            for i in range(d + 1):
                g0_q[i][i] = _quantize_dec_dyadic(g0_d[i][i], quant_shift)
                for j in range(i + 1, d + 1):
                    val = _quantize_dec_dyadic(_DHALF * (g0_d[i][j] + g0_d[j][i]), quant_shift)
                    g0_q[i][j] = val
                    g0_q[j][i] = val

            g1_q = [[Fraction(0)] * d for _ in range(d)]
            for i in range(d):
                g1_q[i][i] = _quantize_dec_dyadic(g1_d[i][i], quant_shift)
                for j in range(i + 1, d):
                    val = _quantize_dec_dyadic(_DHALF * (g1_d[i][j] + g1_d[j][i]), quant_shift)
                    g1_q[i][j] = val
                    g1_q[j][i] = val

            current_cheb = _poly_cheb_from_grams_exact(g0_q, g1_q, d)
            residual = [q_cheb_exact[k] - current_cheb[k] for k in range(2 * d + 1)]
            _project_residual_into_g0(g0_q, residual, d)

            if _poly_cheb_from_grams_exact(g0_q, g1_q, d) != list(q_cheb_exact):
                continue

            ldl0 = _exact_ldl(g0_q, strict_positive=True, max_rational_bits=max_rational_bits)
            if ldl0 is None:
                continue
            ldl1 = _exact_ldl(g1_q, strict_positive=False, max_rational_bits=max_rational_bits)
            if ldl1 is None:
                continue
            return ldl0[0], ldl0[1], ldl1[0], ldl1[1]

    return None


def certify_rational_sos(
    source,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
    max_integer_bits: int = MAX_INTEGER_BITS,
    max_sturm_steps: int = 100_000,
    max_rational_bits: int = _DEFAULT_MAX_RATIONAL_BITS,
) -> dict:
    """Produce a `dexted-dsp/rational-sos/v1` positivity certificate (or fail-closed status)."""
    if type(max_rational_bits) is not int or not 64 <= max_rational_bits <= 65_536:
        raise ValueError('max_rational_bits must be an integer in [64, 65536]')
    rows, prebuilt = _coerce_source(source, precision)
    if not 1 <= len(rows) <= MAX_RATIONAL_SOS_SECTIONS:
        raise ValueError(f'rational SOS supports 1..{MAX_RATIONAL_SOS_SECTIONS} sections')
    gamma = positive_gamma(max_gain)
    digest = _input_digest(rows, gamma, precision)
    sections_hex = [row.hex_coefficients() for row in rows]

    base = {
        'schema': SCHEMA,
        'method': METHOD,
        'precision': precision,
        'input_digest': digest,
        'max_gain_hex': gamma.hex(),
        'sections_hex': sections_hex,
        'basis': BASIS,
        'scope': SCOPE,
    }

    try:
        prepared = (
            prebuilt
            if prebuilt is not None
            else prepare_cascade(rows, precision=precision, max_integer_bits=max_integer_bits)
        )
    except ResourceLimitError as exc:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': False,
            'reason': str(exc),
        }

    if not prepared.denominator_stable:
        return {
            **base,
            'status': 'denominator_not_schur',
            'certified': False,
            'strict': True,
            'denominator_stable': False,
            'reason': 'one or more section denominators failed strict Jury/Schur stability',
        }

    try:
        q_poly = prepared.gap_polynomial(gamma, max_integer_bits=max_integer_bits)
    except ResourceLimitError as exc:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': str(exc),
        }

    deg = len(q_poly) - 1
    if deg > MAX_RATIONAL_SOS_DEGREE:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': f'gap polynomial degree {deg} exceeds limit {MAX_RATIONAL_SOS_DEGREE}',
        }

    if deg == 0:
        c0 = q_poly[0]
        if c0 <= 0:
            return {
                **base,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'reason': 'constant gap polynomial is non-positive',
            }
        return {
            **base,
            'status': 'certified',
            'certified': True,
            'strict': True,
            'denominator_stable': True,
            'degree': 0,
            'half_degree': 0,
            'L0': [['1/1']],
            'D0': [f'{c0}/1'],
            'L1': [],
            'D1': [],
        }

    try:
        budget = WorkBudget(max_integer_bits, max_sturm_steps)
        val_minus = evaluate(q_poly, -1, budget)
        val_plus = evaluate(q_poly, 1, budget)
        if val_minus <= 0 or val_plus <= 0:
            return {
                **base,
                'status': 'condition_failed',
                'certified': False,
                'strict': True,
                'denominator_stable': True,
                'reason': 'gap polynomial is non-positive at DC or Nyquist endpoint',
            }
        summary, _ = sturm_summary(
            q_poly,
            max_steps=max_sturm_steps,
            max_integer_bits=max_integer_bits,
        )
    except ResourceLimitError as exc:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': str(exc),
        }

    if summary['roots_open_interval'] > 0:
        return {
            **base,
            'status': 'condition_failed',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': 'gap polynomial has a real root on (-1, 1); gain cap is not strictly satisfied',
        }

    max_bits = max(abs(c).bit_length() for c in q_poly)
    scale_shift = max(0, max_bits - 1)
    scale_den = 1 << scale_shift
    q_scaled_mono = [Fraction(c, scale_den) for c in q_poly]

    d = (deg + 1) // 2
    q_cheb_exact = _monomial_to_chebyshev_exact(q_scaled_mono)
    if len(q_cheb_exact) < 2 * d + 1:
        q_cheb_exact.extend([Fraction(0)] * (2 * d + 1 - len(q_cheb_exact)))

    sos_result = _attempt_sos_construction(
        q_scaled_mono,
        q_cheb_exact,
        d,
        max_rational_bits=max_rational_bits,
    )
    if sos_result is None:
        return {
            **base,
            'status': 'unknown',
            'certified': False,
            'strict': True,
            'denominator_stable': True,
            'reason': 'rational SOS LDL* construction did not succeed within precision/bit budget',
        }

    l0, d0, l1, d1 = sos_result
    return {
        **base,
        'status': 'certified',
        'certified': True,
        'strict': True,
        'denominator_stable': True,
        'degree': deg,
        'half_degree': d,
        'L0': [[_rational_str(v) for v in row] for row in l0],
        'D0': [_rational_str(v) for v in d0],
        'L1': [[_rational_str(v) for v in row] for row in l1],
        'D1': [_rational_str(v) for v in d1],
    }


def check_rational_sos(
    source,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
    max_integer_bits: int = MAX_INTEGER_BITS,
    max_sturm_steps: int = 100_000,
    max_rational_bits: int = _DEFAULT_MAX_RATIONAL_BITS,
    max_proof_bytes: int = 4_194_304,
    sample_rate_hz: float | None = None,
) -> CheckResult:
    """Produce, canonicalize, parse, and independently verify a `rational-sos/v1` proof."""
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    fs = _validate_optional_fs(sample_rate_hz)
    rows, prebuilt = _coerce_source(source, precision)
    if not 1 <= len(rows) <= MAX_RATIONAL_SOS_SECTIONS:
        raise ValueError(f'rational SOS supports 1..{MAX_RATIONAL_SOS_SECTIONS} sections')
    gamma = positive_gamma(max_gain)
    digest = _input_digest(rows, gamma, precision)

    result = certify_rational_sos(
        prebuilt if prebuilt is not None else rows,
        gamma,
        precision=precision,
        max_integer_bits=max_integer_bits,
        max_sturm_steps=max_sturm_steps,
        max_rational_bits=max_rational_bits,
    )
    status = result['status']
    if status != 'certified':
        diag = _build_diagnostic_witness(rows, gamma, status, result, fs)
        return CheckResult(
            status,
            'completed',
            'not_run',
            digest,
            result,
            result.get('reason', status),
            diag,
        )

    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult(
                'certified',
                'resource_limited',
                'not_run',
                digest,
                None,
                'proof exceeds byte budget',
            )
        parsed = parse_json_object(proof_bytes, max_bytes=max_proof_bytes)
        valid = verify_rational_sos_certificate(
            parsed,
            rows,
            gamma,
            precision=precision,
            max_rational_bits=max_rational_bits,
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
