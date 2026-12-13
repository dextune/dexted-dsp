"""Pole-zero proximity pairing, inter-stage L-infinity dynamic-range scaling,
and exact rational Parseval L2 fixed-point quantization noise / limit-cycle analysis.
"""
from __future__ import annotations

import cmath
from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Sequence

from dexted_dsp.certification.headroom import (
    StageGainBound,
    _evaluate_exact_stages,
    bibo_l1_bound,
    optimize_stage_order,
)
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, coerce_sos, finite_float
from dexted_dsp.filters.peak import bound_sos_peak_gain


@dataclass(frozen=True, slots=True)
class CascadeScalingResult:
    """Certified SOS cascade after pole-zero pairing, ordering, and L-infinity stage scaling."""
    original_sections: tuple[Biquad, ...]
    scaled_sections: tuple[Biquad, ...]
    stage_scale_factors: tuple[float, ...]
    original_stages: tuple[StageGainBound, ...]
    scaled_stages: tuple[StageGainBound, ...]
    original_max_internal_db: float | None
    scaled_max_internal_db: float | None
    improvement_db: float | None
    paired_poles_zeros: bool
    preserved_overall_gain: bool
    precision: str

    def as_dict(self) -> dict:
        return {
            'precision': self.precision,
            'paired_poles_zeros': self.paired_poles_zeros,
            'preserved_overall_gain': self.preserved_overall_gain,
            'stage_scale_factors': list(self.stage_scale_factors),
            'original_max_internal_db': self.original_max_internal_db,
            'scaled_max_internal_db': self.scaled_max_internal_db,
            'improvement_db': self.improvement_db,
            'original_stages': [s.as_dict() for s in self.original_stages],
            'scaled_stages': [s.as_dict() for s in self.scaled_stages],
            'scaled_sos': [
                [s.b[0], s.b[1], s.b[2], 1.0, s.a[1], s.a[2]]
                for s in self.scaled_sections
            ],
        }


def _quad_roots(c1: float, c2: float) -> tuple[complex, complex, bool]:
    """Solve 1 + c1*z^-1 + c2*z^-2 = 0 -> z^2 + c1*z + c2 = 0. Returns (r1, r2, is_complex_pair)."""
    disc = c1 * c1 - 4.0 * c2
    if disc < 0.0:
        re = -0.5 * c1
        im = 0.5 * math.sqrt(-disc)
        return complex(re, im), complex(re, -im), True
    sq = math.sqrt(disc)
    # Numerically stable quadratic roots
    if c1 >= 0.0:
        r1 = -0.5 * (c1 + sq)
    else:
        r1 = -0.5 * (c1 - sq)
    r2 = (c2 / r1) if abs(r1) > 1e-30 else 0.0
    return complex(r1, 0.0), complex(r2, 0.0), False


def _pair_distance(p_roots: tuple[complex, complex], z_roots: tuple[complex, complex]) -> float:
    p1, p2 = p_roots
    z1, z2 = z_roots
    d_direct = max(abs(p1 - z1), abs(p2 - z2))
    d_swapped = max(abs(p1 - z2), abs(p2 - z1))
    return min(d_direct, d_swapped)


def _pair_poles_and_zeros(rows: tuple[Biquad, ...], precision: str) -> tuple[Biquad, ...]:
    """Jackson/Oppenheim pole-zero pairing: pair highest-Q poles with nearest zeros."""
    if len(rows) <= 1:
        return rows

    total_gain = 1.0
    pole_groups: list[tuple[float, float, tuple[complex, complex]]] = []
    complex_zeros: list[tuple[float, float, tuple[complex, complex]]] = []
    real_zeros: list[float] = []

    for row in rows:
        b0, b1, b2 = row.b
        a1, a2 = row.a[1], row.a[2]
        # Verify strict Jury stability before decomposition
        if not (abs(a2) < 1.0 and 1.0 + a1 + a2 > 0.0 and 1.0 - a1 + a2 > 0.0):
            raise ValueError('cannot pair poles/zeros of an unstable section')

        p1, p2, _ = _quad_roots(a1, a2)
        pole_groups.append((a1, a2, (p1, p2)))

        # Extract monic numerator roots when leading nonzero term exists
        if abs(b0) > 1e-15:
            total_gain *= b0
            nb1 = b1 / b0
            nb2 = b2 / b0
            z1, z2, is_cplx = _quad_roots(nb1, nb2)
            if is_cplx:
                complex_zeros.append((nb1, nb2, (z1, z2)))
            else:
                real_zeros.append(z1.real)
                real_zeros.append(z2.real)
        else:
            # Degenerate numerator (b0 == 0): keep cascade gain / pairing fall-through safe
            return rows

    # Group real zeros into pairs sorted along the real axis so close real zeros pair cleanly
    real_zeros.sort()
    zero_groups: list[tuple[float, float, tuple[complex, complex]]] = list(complex_zeros)
    for k in range(0, len(real_zeros), 2):
        rz1 = real_zeros[k]
        rz2 = real_zeros[k + 1]
        zero_groups.append((-(rz1 + rz2), rz1 * rz2, (complex(rz1, 0.0), complex(rz2, 0.0))))

    # Sort pole groups by descending max pole radius (closest to unit circle first)
    pole_order = sorted(
        range(len(pole_groups)),
        key=lambda idx: max(abs(pole_groups[idx][2][0]), abs(pole_groups[idx][2][1])),
        reverse=True,
    )

    available_zeros = set(range(len(zero_groups)))
    paired_sections: list[Biquad] = []
    gain_per_stage = abs(total_gain) ** (1.0 / len(rows))
    sign_first = -1.0 if total_gain < 0.0 else 1.0

    for out_idx, p_idx in enumerate(pole_order):
        a1, a2, p_roots = pole_groups[p_idx]
        best_z = min(available_zeros, key=lambda z_idx: _pair_distance(p_roots, zero_groups[z_idx][2]))
        available_zeros.remove(best_z)
        zb1, zb2, _ = zero_groups[best_z]
        g = gain_per_stage * (sign_first if out_idx == 0 else 1.0)
        paired_sections.append(
            Biquad.from_coefficients([g, g * zb1, g * zb2, a1, a2], precision=precision)
        )
    return tuple(paired_sections)


def balance_cascade_gains(
    sections,
    *,
    target_internal_db: float = 0.0,
    preserve_overall_gain: bool = True,
    precision: str = 'float64',
    peak_bits: int = 12,
    max_depth: int = 48,
    max_nodes: int = 20_000,
) -> CascadeScalingResult:
    """Apply L-infinity inter-stage dynamic-range scaling across an SOS cascade.

    Scales each internal section numerator so cumulative peak gain after every
    intermediate stage `1 .. M-1` aligns with `target_internal_db` (default `0.0 dB`),
    preventing internal fixed-point clipping and underflow while restoring the
    exact overall cascade gain in the final stage when `preserve_overall_gain=True`.
    """
    if precision not in ('float32', 'float64'):
        raise ValueError("precision must be 'float32' or 'float64'")
    target_db = finite_float(target_internal_db)
    target_lin = 10.0 ** (target_db / 20.0)
    rows = coerce_sos(sections, precision=precision)
    n = len(rows)

    orig_stages, orig_internal_db = _evaluate_internal_stages(
        rows, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
    )

    if n == 1:
        if preserve_overall_gain:
            scale = 1.0
            scaled = rows
        else:
            p_final = orig_stages[0].bounds.upper_bound
            scale = (target_lin / p_final) if p_final and p_final > 0.0 else 1.0
            b0, b1, b2 = rows[0].b
            a1, a2 = rows[0].a[1], rows[0].a[2]
            scaled = (Biquad.from_coefficients([b0 * scale, b1 * scale, b2 * scale, a1, a2], precision=precision),)
        new_stages, new_internal_db = _evaluate_internal_stages(
            scaled, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
        )
        imp = (
            max(0.0, orig_internal_db - new_internal_db)
            if orig_internal_db is not None and new_internal_db is not None
            else 0.0
        )
        return CascadeScalingResult(
            original_sections=rows,
            scaled_sections=scaled,
            stage_scale_factors=(scale,),
            original_stages=orig_stages,
            scaled_stages=new_stages,
            original_max_internal_db=orig_internal_db,
            scaled_max_internal_db=new_internal_db,
            improvement_db=imp,
            paired_poles_zeros=False,
            preserved_overall_gain=preserve_overall_gain,
            precision=precision,
        )

    cum_scales: list[float] = []
    for k in range(n - 1):
        pk = orig_stages[k].bounds.upper_bound
        if pk is not None and pk > 1e-30:
            # Slight 0.9999 safety margin prevents binary rounding from nudging above target_lin
            cum_scales.append((target_lin * 0.9999) / pk)
        else:
            cum_scales.append(1.0)

    if preserve_overall_gain:
        cum_scales.append(1.0)
    else:
        p_last = orig_stages[-1].bounds.upper_bound
        cum_scales.append(((target_lin * 0.9999) / p_last) if p_last and p_last > 1e-30 else 1.0)

    factors: list[float] = []
    scaled_list: list[Biquad] = []
    prev_cum = 1.0
    for k, row in enumerate(rows):
        alpha = cum_scales[k] / prev_cum
        prev_cum = cum_scales[k]
        factors.append(alpha)
        b0, b1, b2 = row.b
        a1, a2 = row.a[1], row.a[2]
        scaled_list.append(
            Biquad.from_coefficients([b0 * alpha, b1 * alpha, b2 * alpha, a1, a2], precision=precision)
        )

    scaled_tuple = tuple(scaled_list)
    new_stages, new_internal_db = _evaluate_internal_stages(
        scaled_tuple, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
    )
    imp = (
        orig_internal_db - new_internal_db
        if orig_internal_db is not None and new_internal_db is not None
        else None
    )
    return CascadeScalingResult(
        original_sections=rows,
        scaled_sections=scaled_tuple,
        stage_scale_factors=tuple(factors),
        original_stages=orig_stages,
        scaled_stages=new_stages,
        original_max_internal_db=orig_internal_db,
        scaled_max_internal_db=new_internal_db,
        improvement_db=imp,
        paired_poles_zeros=False,
        preserved_overall_gain=preserve_overall_gain,
        precision=precision,
    )


def _evaluate_internal_stages(
    rows: tuple[Biquad, ...],
    *,
    peak_bits: int,
    max_depth: int,
    max_nodes: int,
) -> tuple[tuple[StageGainBound, ...], float | None]:
    stages, all_worst = _evaluate_exact_stages(
        rows, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
    )
    if len(rows) <= 1:
        return stages, all_worst
    internal_dbs = [s.peak_upper_db for s in stages[:-1] if s.peak_upper_db is not None]
    internal_worst = max(internal_dbs) if len(internal_dbs) == len(stages) - 1 else None
    return stages, internal_worst


def pair_and_scale_sos(
    sections,
    *,
    target_internal_db: float = 0.0,
    preserve_overall_gain: bool = True,
    precision: str = 'float64',
    peak_bits: int = 12,
    max_depth: int = 48,
    max_nodes: int = 20_000,
) -> CascadeScalingResult:
    """End-to-end Jackson/Oppenheim pole-zero pairing + section ordering + L-infinity stage scaling."""
    if precision not in ('float32', 'float64'):
        raise ValueError("precision must be 'float32' or 'float64'")
    orig_rows = coerce_sos(sections, precision=precision)
    orig_stages, orig_internal_db = _evaluate_internal_stages(
        orig_rows, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
    )

    paired = _pair_poles_and_zeros(orig_rows, precision='float64')
    ordered = optimize_stage_order(paired, peak_bits=min(peak_bits, 10), max_depth=max_depth, max_nodes=max_nodes)
    scaled_res = balance_cascade_gains(
        ordered.optimized_sections,
        target_internal_db=target_internal_db,
        preserve_overall_gain=preserve_overall_gain,
        precision=precision,
        peak_bits=peak_bits,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )
    imp = (
        orig_internal_db - scaled_res.scaled_max_internal_db
        if orig_internal_db is not None and scaled_res.scaled_max_internal_db is not None
        else None
    )
    return CascadeScalingResult(
        original_sections=orig_rows,
        scaled_sections=scaled_res.scaled_sections,
        stage_scale_factors=scaled_res.stage_scale_factors,
        original_stages=orig_stages,
        scaled_stages=scaled_res.scaled_stages,
        original_max_internal_db=orig_internal_db,
        scaled_max_internal_db=scaled_res.scaled_max_internal_db,
        improvement_db=imp,
        paired_poles_zeros=True,
        preserved_overall_gain=preserve_overall_gain,
        precision=precision,
    )


def _poly_mul_fraction(p: list[Fraction], q: list[Fraction]) -> list[Fraction]:
    out = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        if x == 0:
            continue
        for j, y in enumerate(q):
            out[i + j] += x * y
    return out


def exact_transfer_l2_norm_sq(b_poly: Sequence[Fraction], a_poly: Sequence[Fraction]) -> Fraction:
    """Compute exact Parseval L2 norm squared `1/(2*pi) * int |B(e^iw)/A(e^iw)|^2 dw` via Astrom step-down."""
    a = [Fraction(x) for x in a_poly]
    b = [Fraction(x) for x in b_poly]
    if not a or a[0] == 0:
        raise ValueError('denominator leading coefficient a[0] must be nonzero')
    if len(b) > len(a):
        raise ValueError('numerator degree must not exceed denominator degree for Astrom recursion')
    if len(b) < len(a):
        b = b + [Fraction(0)] * (len(a) - len(b))

    # Normalize so a[0] == 1
    lead = a[0]
    a = [x / lead for x in a]
    b = [x / lead for x in b]

    n = len(a) - 1
    total = Fraction(0)
    for m in range(n, 0, -1):
        a0 = a[0]
        am = a[m]
        bm = b[m]
        a_next = [(a0 * a[i] - am * a[m - i]) / a0 for i in range(m)]
        b_next = [(a0 * b[i] - bm * a[m - i]) / a0 for i in range(m)]
        if a_next[0] <= 0:
            raise ValueError('denominator polynomial is not strictly Schur stable')
        total += (bm * bm) / a0
        a, b = a_next, b_next
    if a[0] <= 0:
        raise ValueError('denominator polynomial is not strictly Schur stable')
    total += (b[0] * b[0]) / a[0]
    return total


def exact_sos_l2_norm_sq(sections) -> Fraction:
    """Compute exact rational Parseval L2 norm squared `||H||_2^2 = sum_{n=0}^inf h[n]^2` of an SOS cascade."""
    rows = validate_sections(sections)
    num = [Fraction(1)]
    den = [Fraction(1)]
    for row in rows:
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
        num = _poly_mul_fraction(num, [b0, b1, b2])
        den = _poly_mul_fraction(den, [Fraction(1), a1, a2])
    return exact_transfer_l2_norm_sq(num, den)


@dataclass(frozen=True, slots=True)
class StageFixedPointMetrics:
    """Analytical quantization noise, guard-bit, and limit-cycle bounds for one biquad stage."""
    stage: int
    noise_gain_l2_sq: float
    noise_gain_db: float
    cumulative_bibo_l1_upper: float
    required_guard_bits: int
    pole_radius: float
    jackson_deadband_lsb: int
    rigorous_limit_cycle_lsb: int
    output_propagated_limit_cycle_lsb: int

    def as_dict(self) -> dict:
        return {
            'stage': self.stage,
            'noise_gain_l2_sq': self.noise_gain_l2_sq,
            'noise_gain_db': self.noise_gain_db,
            'cumulative_bibo_l1_upper': self.cumulative_bibo_l1_upper,
            'required_guard_bits': self.required_guard_bits,
            'pole_radius': self.pole_radius,
            'jackson_deadband_lsb': self.jackson_deadband_lsb,
            'rigorous_limit_cycle_lsb': self.rigorous_limit_cycle_lsb,
            'output_propagated_limit_cycle_lsb': self.output_propagated_limit_cycle_lsb,
        }


@dataclass(frozen=True, slots=True)
class FixedPointReport:
    """Analytical fixed-point quantization noise, accumulator guard-bit, and limit-cycle audit."""
    sections_count: int
    format: str
    fractional_bits: int
    post_shift: int
    cascade_l2_norm_sq: float
    total_noise_gain_l2_sq: float
    rounding_noise_rms: float
    rounding_noise_dbfs: float
    truncation_noise_rms: float
    truncation_noise_dbfs: float
    max_required_guard_bits: int
    worst_limit_cycle_lsb: int
    worst_limit_cycle_dbfs: float | None
    stages: tuple[StageFixedPointMetrics, ...]
    quantization: str = 'truncate'

    def as_dict(self) -> dict:
        return {
            'sections_count': self.sections_count,
            'format': self.format,
            'fractional_bits': self.fractional_bits,
            'post_shift': self.post_shift,
            'cascade_l2_norm_sq': self.cascade_l2_norm_sq,
            'total_noise_gain_l2_sq': self.total_noise_gain_l2_sq,
            'rounding_noise_rms': self.rounding_noise_rms,
            'rounding_noise_dbfs': self.rounding_noise_dbfs,
            'truncation_noise_rms': self.truncation_noise_rms,
            'truncation_noise_dbfs': self.truncation_noise_dbfs,
            'max_required_guard_bits': self.max_required_guard_bits,
            'worst_limit_cycle_lsb': self.worst_limit_cycle_lsb,
            'quantization': self.quantization,
            'worst_limit_cycle_dbfs': self.worst_limit_cycle_dbfs,
            'stages': [s.as_dict() for s in self.stages],
            'scope': (
                'exact Parseval L2 white-quantizer noise model for Direct Form I biquad cascade '
                'plus rigorous BIBO L1 zero-input granular limit-cycle bounds'
            ),
        }


def analyze_fixed_point(
    sections,
    *,
    fmt: str = 'q31',
    post_shift: int | None = None,
    quantization: str = 'truncate',
) -> FixedPointReport:
    """Analyze Direct Form I fixed-point roundoff noise (dBFS), guard bits, and limit cycles.

    Models a single post-accumulator quantizer per biquad stage (`Q15` -> 15 fractional bits,
    `Q31` -> 31 fractional bits). Because Direct Form I feeds back quantized `y_k[n-1], y_k[n-2]`,
    stage `k`'s quantizer error traverses `G_k(z) = (1 / A_k(z)) * prod_{j=k+1}^M (B_j(z) / A_j(z))`,
    whose Parseval energy `||G_k||_2^2` is computed in exact rational arithmetic.
    """
    if quantization not in ('truncate', 'round'):
        raise ValueError("quantization must be 'truncate' or 'round'")
    fmt_norm = fmt.lower()
    if fmt_norm not in ('q15', 'q31'):
        raise ValueError("fmt must be 'q15' or 'q31'")
    frac_bits = 15 if fmt_norm == 'q15' else 31
    rows = coerce_sos(sections, precision='float64')
    n = len(rows)

    max_shift = 15 if fmt_norm == 'q15' else 30
    if post_shift is None:
        max_coeff = max(
            abs(c)
            for r in rows
            for c in (r.b[0], r.b[1], r.b[2], r.a[1], r.a[2])
        )
        ps = 0
        limit = 1.0 - (2.0 ** (-frac_bits))
        while max_coeff / (1 << ps) > limit and ps < max_shift:
            ps += 1
    else:
        if type(post_shift) is not int or not 0 <= post_shift <= max_shift:
            raise ValueError(f'post_shift must be an integer in [0, {max_shift}]')
        ps = post_shift

    cascade_l2_sq = float(exact_sos_l2_norm_sq(rows))

    # Precompute exact rational polynomials for each section
    b_polys: list[list[Fraction]] = []
    a_polys: list[list[Fraction]] = []
    for r in rows:
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in r.coefficients)
        b_polys.append([b0, b1, b2])
        a_polys.append([Fraction(1), a1, a2])

    stage_metrics: list[StageFixedPointMetrics] = []
    total_noise_l2_sq = Fraction(0)
    combined_error = Fraction(0)
    prev_l1 = 1.0

    for k in range(n):
        # G_k(z) = prod_{j=k+1}^{n-1} B_j(z) / prod_{j=k}^{n-1} A_j(z)
        g_num = [Fraction(1)]
        for j in range(k + 1, n):
            g_num = _poly_mul_fraction(g_num, b_polys[j])
        g_den = [Fraction(1)]
        for j in range(k, n):
            g_den = _poly_mul_fraction(g_den, a_polys[j])
        gk_l2_sq = exact_transfer_l2_norm_sq(g_num, g_den)
        total_noise_l2_sq += gk_l2_sq

        cum_l1 = bibo_l1_bound(rows[: k + 1], max_samples=512).l1_upper
        r = rows[k]
        b_abs = abs(r.b[0]) + abs(r.b[1]) + abs(r.b[2])
        a_abs = abs(r.a[1]) + abs(r.a[2])
        worst_mac = (b_abs * prev_l1 + a_abs * cum_l1) / (1 << ps)
        guard_bits = max(0, math.ceil(math.log2(max(1.0, worst_mac))))
        prev_l1 = cum_l1

        # Zero-input granular limit-cycle analysis for 1 / A_k(z)
        rec_only = Biquad.from_coefficients([1.0, 0.0, 0.0, r.a[1], r.a[2]], precision='float64')
        rec_l1 = bibo_l1_bound((rec_only,), max_samples=512)
        # A floor residual is strictly below one LSB. A nearest-rounding
        # residual can attain half an LSB. Preserve the fractional bound
        # until after downstream gain multiplication.
        inverse_gain = (1 / (1 - abs(Fraction(r.a[1]))) if r.a[2] == 0
                        else Fraction(rec_l1.l1_upper))
        error = inverse_gain * (1 if quantization == 'truncate' else Fraction(1, 2))
        rigorous_lsb = math.ceil(error) - 1 if quantization == 'truncate' else math.floor(error)
        jackson_lsb = int(math.floor(0.5 / max(1.0 - abs(r.a[2]), 1e-12)))
        if k + 1 < n:
            down_l1 = bibo_l1_bound(rows[k + 1 :], max_samples=512).l1_upper
        else:
            down_l1 = 1.0
        propagated = error * Fraction(down_l1)
        combined_error += propagated
        out_lc_lsb = math.ceil(propagated)

        gk_f = max(1e-300, float(gk_l2_sq))
        stage_metrics.append(
            StageFixedPointMetrics(
                stage=k + 1,
                noise_gain_l2_sq=float(gk_l2_sq),
                noise_gain_db=10.0 * math.log10(gk_f),
                cumulative_bibo_l1_upper=cum_l1,
                required_guard_bits=guard_bits,
                pole_radius=rec_l1.max_pole_radius,
                jackson_deadband_lsb=jackson_lsb,
                rigorous_limit_cycle_lsb=rigorous_lsb,
                output_propagated_limit_cycle_lsb=out_lc_lsb,
            )
        )

    lsb = 2.0 ** (-frac_bits)
    total_l2_f = float(total_noise_l2_sq)
    # Round-to-nearest variance: Delta^2 / 12; two's-complement truncation variance (around 0): Delta^2 / 3
    round_var = (lsb * lsb / 12.0) * total_l2_f
    trunc_var = (lsb * lsb / 3.0) * total_l2_f
    round_rms = math.sqrt(max(0.0, round_var))
    trunc_rms = math.sqrt(max(0.0, trunc_var))
    round_dbfs = 20.0 * math.log10(max(round_rms, 1e-300))
    trunc_dbfs = 20.0 * math.log10(max(trunc_rms, 1e-300))

    max_guard = max((s.required_guard_bits for s in stage_metrics), default=0)
    # Contributions from different quantizers may coincide. Only the final
    # register is on an integer grid after superposition.
    worst_lc_lsb = (math.ceil(combined_error) - 1 if quantization == 'truncate'
                    else math.floor(combined_error))
    worst_lc_dbfs = (
        20.0 * math.log10(worst_lc_lsb * lsb) if worst_lc_lsb > 0 else None
    )

    return FixedPointReport(
        sections_count=n,
        format=fmt_norm,
        fractional_bits=frac_bits,
        post_shift=ps,
        cascade_l2_norm_sq=cascade_l2_sq,
        total_noise_gain_l2_sq=total_l2_f,
        rounding_noise_rms=round_rms,
        rounding_noise_dbfs=round_dbfs,
        truncation_noise_rms=trunc_rms,
        truncation_noise_dbfs=trunc_dbfs,
        max_required_guard_bits=max_guard,
        worst_limit_cycle_lsb=worst_lc_lsb,
        worst_limit_cycle_dbfs=worst_lc_dbfs,
        quantization=quantization,
        stages=tuple(stage_metrics),
    )
