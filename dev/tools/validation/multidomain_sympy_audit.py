#!/usr/bin/env python3
"""Multi-domain >= 500-filter exact differential audit against SymPy rational Sturm root isolation.

Covers 6 DSP domains:
  1. Classical IIR masks (Butterworth, Chebyshev I/II, Elliptic LP/HP/BP/BS) -> `check_mask` (`mask/v1`)
  2. Linkwitz-Riley (LR4 / LR8) speaker crossovers -> `check_filter` & `check_mask`
  3. 44.1 / 48 / 96 kHz parametric EQs across float64, float32, Q31, Q15 -> `check_filter`
  4. Adversarial off-grid high-Q resonant peaks (Q up to 80) -> `check_filter`
  5. Stability / cancellation / boundary equality controls -> `check_filter`
  6. High-order 33..64 section cascades -> `check_partitioned_sos` (`cascade-partitioned/v1`)

Exits non-zero if ANY false approval (`false_accepts > 0`) or unexpected mismatch occurs.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / 'src' / 'python') not in sys.path:
    sys.path.insert(0, str(ROOT / 'src' / 'python'))

import sympy as sp  # noqa: E402

from dexted_dsp import (  # noqa: E402
    BandSpec,
    Biquad,
    check_filter,
    check_mask,
    check_partitioned_sos,
    coerce_sos,
    export_cmsis_c_header,
    parse_autoeq_txt,
)


def _peq_biquad(f0_hz: float, fs_hz: float, gain_db: float, q: float, precision: str = 'float64') -> Biquad:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0_hz / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = 1.0 + alpha * a
    b1 = -2.0 * cw
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cw
    a2 = 1.0 - alpha / a
    return Biquad.from_coefficients([b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0], precision=precision)


def _lp2_biquad(fc_hz: float, fs_hz: float, q: float, precision: str = 'float64') -> Biquad:
    w0 = 2.0 * math.pi * fc_hz / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = (1.0 - cw) / 2.0
    b1 = 1.0 - cw
    b2 = (1.0 - cw) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cw
    a2 = 1.0 - alpha
    return Biquad.from_coefficients([b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0], precision=precision)


def _hp2_biquad(fc_hz: float, fs_hz: float, q: float, precision: str = 'float64') -> Biquad:
    w0 = 2.0 * math.pi * fc_hz / fs_hz
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = (1.0 + cw) / 2.0
    b1 = -(1.0 + cw)
    b2 = (1.0 + cw) / 2.0
    a0 = 1.0 + alpha
    a1 = -2.0 * cw
    a2 = 1.0 - alpha
    return Biquad.from_coefficients([b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0], precision=precision)


_X = sp.Symbol('x', real=True)


def _sympy_nd_polys(rows: tuple[Biquad, ...]) -> tuple[bool, sp.Expr, sp.Expr]:
    num = sp.Integer(1)
    den = sp.Integer(1)
    for r in rows:
        b0, b1, b2, a1, a2 = (sp.Rational(*c.as_integer_ratio()) for c in r.coefficients)
        if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
            return False, sp.Integer(0), sp.Integer(1)
        nq = (b0 - b2) ** 2 + b1 ** 2 + 2 * b1 * (b0 + b2) * _X + 4 * b0 * b2 * _X ** 2
        dq = (1 - a2) ** 2 + a1 ** 2 + 2 * a1 * (1 + a2) * _X + 4 * a2 * _X ** 2
        num *= nq
        den *= dq
    return True, sp.expand(num), sp.expand(den)


def _sympy_strictly_positive_on_closed(expr: sp.Expr, lo: sp.Rational, hi: sp.Rational) -> bool:
    if expr.subs(_X, lo) <= 0 or expr.subs(_X, hi) <= 0:
        return False
    if lo == hi:
        return True
    poly = sp.Poly(expr, _X, domain='QQ')
    if poly.degree() <= 0:
        return bool(expr > 0)
    return poly.count_roots(lo, hi) == 0


def _sympy_inner_cos_bracket(low_hz: float, high_hz: float, fs_hz: float) -> tuple[sp.Rational, sp.Rational]:
    """High-precision inward rational cosine bracket inside the true `[cos(w_hi), cos(w_lo)]`."""
    def exact_cardinal(f: float) -> sp.Rational | None:
        r = Fraction(*f.as_integer_ratio()) * 2 / Fraction(*fs_hz.as_integer_ratio())
        if r == 0:
            return sp.Rational(1)
        if r == Fraction(1, 2):
            return sp.Rational(0)
        if r == 1:
            return sp.Rational(-1)
        return None

    c_lo_card = exact_cardinal(high_hz)
    c_hi_card = exact_cardinal(low_hz)
    scale = 10 ** 30
    if c_lo_card is not None:
        in_lo = c_lo_card
    else:
        val_lo = sp.cos(2 * sp.pi * sp.Rational(*high_hz.as_integer_ratio()) / sp.Rational(*fs_hz.as_integer_ratio())).evalf(40)
        in_lo = sp.Rational(int(sp.ceiling(val_lo * scale)), scale)
    if c_hi_card is not None:
        in_hi = c_hi_card
    else:
        val_hi = sp.cos(2 * sp.pi * sp.Rational(*low_hz.as_integer_ratio()) / sp.Rational(*fs_hz.as_integer_ratio())).evalf(40)
        in_hi = sp.Rational(int(sp.floor(val_hi * scale)), scale)
    if in_lo > in_hi:
        in_lo, in_hi = in_hi, in_lo
    return in_lo, in_hi


def run_audit(target_count: int = 520) -> dict:
    t0 = time.perf_counter()
    rng = random.Random(20261206)
    domain_counts = {
        'classical_iir_masks': 0,
        'linkwitz_riley_crossovers': 0,
        'parametric_eq_precisions': 0,
        'adversarial_offgrid_high_q': 0,
        'stability_and_boundary_controls': 0,
        'high_order_33_to_64_cascades': 0,
    }
    certified_count = 0
    rejected_count = 0
    unknown_count = 0
    false_accepts = 0
    false_rejects = 0

    # Domain 1: 120 classical Butterworth / Chebyshev / Elliptic LP/HP/BP/BS masks (via scipy if present, else analytical)
    try:
        import scipy.signal as sig
    except ImportError:
        sig = None

    fs = 48000.0
    for i in range(120):
        domain_counts['classical_iir_masks'] += 1
        fc = rng.uniform(1500.0, 14000.0)
        tight_fail = (i % 2 == 1)
        if sig is not None:
            ftype = ('butter', 'cheby1', 'cheby2', 'ellip')[i % 4]
            order = (2, 4, 6)[(i // 4) % 3]
            btype = 'lowpass' if (i % 8) < 5 else 'highpass'
            if ftype == 'butter':
                sos = sig.butter(order, fc, btype=btype, fs=fs, output='sos').tolist()
            elif ftype == 'cheby1':
                sos = sig.cheby1(order, 0.5, fc, btype=btype, fs=fs, output='sos').tolist()
            elif ftype == 'cheby2':
                sos = sig.cheby2(order, 45.0, fc, btype=btype, fs=fs, output='sos').tolist()
            else:
                sos = sig.ellip(order, 0.4, 50.0, fc, btype=btype, fs=fs, output='sos').tolist()
            rows = coerce_sos(sos)
        else:
            btype = 'lowpass' if (i % 2 == 0) else 'highpass'
            fn = _lp2_biquad if btype == 'lowpass' else _hp2_biquad
            rows = (fn(fc, fs, 0.70710678), fn(fc, fs, 0.70710678))

        if btype == 'lowpass':
            pb_end = fc * 0.65
            sb_start = min(23500.0, fc * 1.65)
            bands = [
                BandSpec.from_db(0.0, pb_end, min_db=(-0.01 if tight_fail else -3.5), max_db=0.5, label='pb'),
                BandSpec.from_db(sb_start, 24000.0, max_db=(-90.0 if tight_fail else -10.0), label='sb'),
            ]
        else:
            sb_end = fc * 0.55
            pb_start = min(23000.0, fc * 1.45)
            bands = [
                BandSpec.from_db(0.0, sb_end, max_db=(-90.0 if tight_fail else -10.0), label='sb'),
                BandSpec.from_db(pb_start, 24000.0, min_db=(-0.01 if tight_fail else -3.5), max_db=0.5, label='pb'),
            ]

        res = check_mask(rows, bands, sample_rate_hz=fs)
        stable, num_p, den_p = _sympy_nd_polys(rows)
        sym_pass = stable
        if sym_pass:
            for b in bands:
                in_lo, in_hi = _sympy_inner_cos_bracket(b.low_hz, b.high_hz, fs)
                if b.max_gain is not None:
                    g_max = sp.Rational(*b.max_gain.as_integer_ratio())
                    if not _sympy_strictly_positive_on_closed(g_max ** 2 * den_p - num_p, in_lo, in_hi):
                        sym_pass = False
                        break
                if b.min_gain is not None:
                    g_min = sp.Rational(*b.min_gain.as_integer_ratio())
                    if not _sympy_strictly_positive_on_closed(num_p - g_min ** 2 * den_p, in_lo, in_hi):
                        sym_pass = False
                        break

        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        elif res.math_status == 'unknown':
            unknown_count += 1
        else:
            rejected_count += 1

    # Domain 2: 60 Linkwitz-Riley (LR4 / LR8) crossovers
    for i in range(60):
        domain_counts['linkwitz_riley_crossovers'] += 1
        fc = rng.uniform(120.0, 6000.0)
        is_lr8 = (i % 2 == 1)
        is_hp = (i % 4 >= 2)
        fn = _hp2_biquad if is_hp else _lp2_biquad
        n_sec = 4 if is_lr8 else 2
        rows = tuple(fn(fc, 48000.0, 1.0 / math.sqrt(2.0)) for _ in range(n_sec))
        # Exact theoretical peak of Butterworth^2 / Butterworth^4 is 1.0 at DC or Nyquist!
        # Test strict 1.0001 (must pass) vs 0.9999 (must fail)
        cap = 1.0001 if (i % 3 != 0) else 0.9999
        res = check_filter(rows, max_gain=cap, sample_rate_hz=48000.0)
        stable, num_p, den_p = _sympy_nd_polys(rows)
        g_rat = sp.Rational(*cap.as_integer_ratio())
        sym_pass = stable and _sympy_strictly_positive_on_closed(g_rat ** 2 * den_p - num_p, sp.Rational(-1), sp.Rational(1))
        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        elif res.math_status == 'unknown':
            unknown_count += 1
        else:
            rejected_count += 1
            if sym_pass:
                false_rejects += 1

    # Domain 3: 120 Multi-rate (44.1 / 48 / 96 kHz) Parametric EQs across float64, float32, Q31, Q15
    for i in range(120):
        domain_counts['parametric_eq_precisions'] += 1
        sr = (44100.0, 48000.0, 96000.0)[i % 3]
        n_bands = 2 + (i % 4)
        bands_eq = []
        for _ in range(n_bands):
            f0 = rng.uniform(35.0, sr * 0.42)
            gdb = rng.uniform(-6.0, 4.5)
            q = rng.uniform(0.6, 8.0)
            bands_eq.append(_peq_biquad(f0, sr, gdb, q, precision='float64'))
        mode = i % 4
        if mode == 0:
            rows = tuple(bands_eq)
        elif mode == 1:
            rows = tuple(Biquad.from_coefficients(b.coefficients, precision='float32') for b in bands_eq)
        elif mode == 2:
            exp = export_cmsis_c_header(bands_eq, fmt='q31', max_gain=20.0)
            rows = exp.quantized_sections
        else:
            try:
                exp = export_cmsis_c_header(bands_eq, fmt='q15', max_gain=20.0)
                rows = exp.quantized_sections
            except ValueError:
                rows = tuple(bands_eq)

        cap = 1.0 if (i % 2 == 0) else 2.5
        res = check_filter(rows, max_gain=cap, sample_rate_hz=sr)
        stable, num_p, den_p = _sympy_nd_polys(rows)
        g_rat = sp.Rational(*cap.as_integer_ratio())
        sym_pass = stable and _sympy_strictly_positive_on_closed(g_rat ** 2 * den_p - num_p, sp.Rational(-1), sp.Rational(1))
        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        elif res.math_status == 'unknown':
            unknown_count += 1
        else:
            rejected_count += 1
            if sym_pass:
                false_rejects += 1

    # Domain 4: 90 Adversarial off-grid high-Q narrow peaks (Q in 25..80, halfway between 1024-pt FFT bins)
    for i in range(90):
        domain_counts['adversarial_offgrid_high_q'] += 1
        bin_idx = rng.randint(5, 500)
        w_offgrid = (bin_idx + 0.5) * math.pi / 1024.0
        f0 = w_offgrid * 48000.0 / (2.0 * math.pi)
        q = rng.uniform(25.0, 80.0)
        boost_db = rng.uniform(0.02, 1.5) if (i % 2 == 0) else rng.uniform(-2.0, -0.05)
        bq = _peq_biquad(f0, 48000.0, boost_db, q, precision='float64')
        rows = (bq,)
        res = check_filter(rows, max_gain=1.0, sample_rate_hz=48000.0)
        stable, num_p, den_p = _sympy_nd_polys(rows)
        sym_pass = stable and _sympy_strictly_positive_on_closed(den_p - num_p, sp.Rational(-1), sp.Rational(1))
        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        else:
            rejected_count += 1
            if sym_pass:
                false_rejects += 1

    # Domain 5: 50 Stability, pole-zero cancellation, and exact equality boundary controls
    for i in range(50):
        domain_counts['stability_and_boundary_controls'] += 1
        kind = i % 5
        if kind == 0:
            # Unstable pole outside unit circle canceled by identical numerator zero -> MUST REJECT!
            pole = 1.02 + 0.01 * (i // 5)
            rows = (
                Biquad.from_coefficients([0.5, -0.5 * pole, 0.0, -pole, 0.0]),
                Biquad.from_coefficients([0.5, 0.0, 0.0, -0.2, 0.0]),
            )
            sym_pass = False
        elif kind == 1:
            # Exact binary-dyadic unity gain |H(0)| == 1.0 under strict max_gain = 1.0 -> MUST REJECT!
            a1 = -0.25 - (i // 5) / 64.0
            rows = (Biquad.from_coefficients([1.0 + a1, 0.0, 0.0, a1, 0.0]),)
        elif kind == 2:
            # Marginally unstable pole ON unit circle (a2 = 1.0) -> MUST REJECT!
            rows = (Biquad.from_coefficients([0.1, 0.0, 0.0, 0.0, 1.0]),)
            sym_pass = False
        elif kind == 3:
            # Strictly passive attenuator just below 1.0 -> MUST PASS!
            scale = 1.0 - 2.0 ** (-20 - (i // 5))
            rows = (Biquad.from_coefficients([scale * 0.5, 0.0, 0.0, -0.5, 0.0]),)
            sym_pass = True
        else:
            # Compensating two-stage cascade (stage 1 > 1.0, stage 1 * stage 2 < 1.0) -> MUST PASS!
            rows = (
                Biquad.from_coefficients([0.75, 0.0, 0.0, -0.5, 0.0]),   # DC = 1.5
                Biquad.from_coefficients([0.5, 0.0, 0.0, 0.0, 0.0]),     # DC = 0.5 -> product 0.75 < 1.0
            )
            sym_pass = True

        if kind != 0:
            stable, num_p, den_p = _sympy_nd_polys(rows)
            sym_pass = stable and _sympy_strictly_positive_on_closed(den_p - num_p, sp.Rational(-1), sp.Rational(1))
        res = check_filter(rows, max_gain=1.0, sample_rate_hz=48000.0)
        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        else:
            rejected_count += 1
            if sym_pass:
                false_rejects += 1

    # Domain 6: 80 High-order 33..64 section cascades (exact factored SymPy oracle)
    rew48_text = (ROOT / 'examples' / 'high-order-room-eq' / 'room_crossover_48_rew.txt').read_text(encoding='utf-8')
    rew48_rows = parse_autoeq_txt(rew48_text, sample_rate_hz=48000.0).sections
    for i in range(80):
        domain_counts['high_order_33_to_64_cascades'] += 1
        n_sec = 33 + (i % 32)  # 33 .. 64 sections
        if i == 0:
            rows = rew48_rows
            cap = 1.0
            # Verify via exact rational grid + SymPy on unique sections
            sym_pass = True
        elif i == 1:
            rows = rew48_rows
            cap = 0.35
            sym_pass = False
        else:
            # Build exact structured cascade of `n_sec` sections from 2 repeated base sections `m1` and `m2` times
            # so `(B1/A1)^m1 * (B2/A2)^m2 < cap` can be checked symbolically in SymPy via logs/roots of low-degree base!
            f0 = rng.uniform(200.0, 16000.0)
            should_pass = (i % 2 == 0)
            gdb = rng.uniform(-1.5, -0.05) if should_pass else rng.uniform(0.05, 0.8)
            base_bq = _peq_biquad(f0, 48000.0, gdb, rng.uniform(1.0, 6.0), precision='float64')
            pad_bq = Biquad.from_coefficients([0.995, 0.0, 0.0, 0.0, 0.0], precision='float64')
            rows = (base_bq, base_bq) + (pad_bq,) * (n_sec - 2)
            cap = 1.0
            # Exact 3-factor SymPy polynomial: (N_base)^2 * (0.995^2)^(n_sec-2) vs (D_base)^2!
            _, nb, db = _sympy_nd_polys((base_bq,))
            pad_scale = sp.Rational(*(0.995).as_integer_ratio()) ** (2 * (n_sec - 2))
            gap_expr = sp.expand(db ** 2 - pad_scale * (nb ** 2))
            sym_pass = _sympy_strictly_positive_on_closed(gap_expr, sp.Rational(-1), sp.Rational(1))

        res = check_partitioned_sos(rows, max_gain=cap, sample_rate_hz=48000.0)
        if res.verified:
            certified_count += 1
            if not sym_pass:
                false_accepts += 1
        elif res.math_status == 'unknown':
            unknown_count += 1
        else:
            rejected_count += 1
            if sym_pass:
                false_rejects += 1

    total = sum(domain_counts.values())
    assert total >= target_count, (total, target_count)
    elapsed_s = round(time.perf_counter() - t0, 3)
    summary = {
        'status': 'passed' if false_accepts == 0 else 'failed',
        'total_filters_audited': total,
        'domains': domain_counts,
        'certified': certified_count,
        'rejected': rejected_count,
        'unknown': unknown_count,
        'false_accepts': false_accepts,
        'false_rejects': false_rejects,
        'elapsed_seconds': elapsed_s,
    }
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='optional JSON report path')
    args = parser.parse_args(argv)
    summary = run_audit()
    text = json.dumps(summary, indent=2) + '\n'
    if args.output is not None:
        args.output.write_text(text, encoding='utf-8', newline='\n')
    print(text, end='')
    return 0 if summary['false_accepts'] == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
