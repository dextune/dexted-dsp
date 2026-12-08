"""Shared helpers for the Dexted DSP runnable performance showcase.

Provides zero-dependency SOS time-domain simulation (float64 reference and
Direct Form I Q15/Q31 fixed-point with stage saturation tracking), frequency
grid evaluation, SNR calculation, and consistent terminal table formatting.
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
from typing import Sequence


EXAMPLES_DIR = Path(__file__).resolve().parent.parent
SHOWCASE_DIR = Path(__file__).resolve().parent
DATA_DIR = SHOWCASE_DIR / "data"
REPO_ROOT = EXAMPLES_DIR.parent


def ensure_dexted_dsp_importable() -> None:
    """Allow running directly from a source checkout without pip install."""
    src_python = REPO_ROOT / "src" / "python"
    if src_python.is_dir() and str(src_python) not in sys.path:
        sys.path.insert(0, str(src_python))


def to_sos_rows(sections: Sequence) -> list[list[float]]:
    """Normalize Biquad objects, 5-element, or 6-element rows to [b0, b1, b2, 1.0, a1, a2]."""
    rows: list[list[float]] = []
    for sec in sections:
        if hasattr(sec, "b") and hasattr(sec, "a"):
            rows.append([
                float(sec.b[0]), float(sec.b[1]), float(sec.b[2]),
                1.0, float(sec.a[1]), float(sec.a[2]),
            ])
        elif len(sec) == 5:
            b0, b1, b2, a1, a2 = (float(v) for v in sec)
            rows.append([b0, b1, b2, 1.0, a1, a2])
        elif len(sec) == 6:
            b0, b1, b2, a0, a1, a2 = (float(v) for v in sec)
            if a0 == 0.0:
                raise ValueError("SOS denominator a0 must be nonzero")
            rows.append([b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0])
        else:
            raise ValueError(f"Unsupported section length: {len(sec)}")
    return rows


def eval_sos_grid_peak(sos_rows: Sequence[Sequence[float]], n_points: int = 1024) -> tuple[float, float]:
    """Evaluate |H(e^{jw})| on a uniform FFT-style grid of n_points over [0, pi].

    Returns (max_linear_gain, freq_norm_rad).
    """
    if n_points < 2:
        raise ValueError("n_points must be >= 2")
    max_mag = 0.0
    max_omega = 0.0
    for k in range(n_points):
        omega = math.pi * k / (n_points - 1)
        c1 = math.cos(omega)
        s1 = -math.sin(omega)
        c2 = math.cos(2.0 * omega)
        s2 = -math.sin(2.0 * omega)
        mag_sq = 1.0
        for b0, b1, b2, _a0, a1, a2 in sos_rows:
            nr = b0 + b1 * c1 + b2 * c2
            ni = b1 * s1 + b2 * s2
            dr = 1.0 + a1 * c1 + a2 * c2
            di = a1 * s1 + a2 * s2
            denom = dr * dr + di * di
            if denom <= 0.0:
                return float("inf"), omega
            mag_sq *= (nr * nr + ni * ni) / denom
        mag = math.sqrt(mag_sq)
        if mag > max_mag:
            max_mag = mag
            max_omega = omega
    return max_mag, max_omega


def simulate_sos_float64(sos_rows: Sequence[Sequence[float]], signal: Sequence[float]) -> tuple[list[float], list[float]]:
    """Run exact float64 Direct Form I cascade. Returns (output, per_stage_peaks)."""
    x = list(signal)
    stage_peaks: list[float] = []
    for b0, b1, b2, _a0, a1, a2 in sos_rows:
        y = [0.0] * len(x)
        x1 = x2 = y1 = y2 = 0.0
        peak = 0.0
        for i, x0 in enumerate(x):
            y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1 = x1, x0
            y2, y1 = y1, y0
            y[i] = y0
            ay = abs(y0)
            if ay > peak:
                peak = ay
        stage_peaks.append(peak)
        x = y
    return x, stage_peaks


def _quantize_round_sat(val: float, frac_bits: int) -> tuple[float, bool]:
    """Round-to-nearest signed fixed-point quantization with [-1, 1 - 2^-B] saturation."""
    scale = float(1 << frac_bits)
    q_min = -(1 << frac_bits)
    q_max = (1 << frac_bits) - 1
    q = int(math.floor(val * scale + 0.5))
    clipped = False
    if q > q_max:
        q = q_max
        clipped = True
    elif q < q_min:
        q = q_min
        clipped = True
    return q / scale, clipped


def simulate_sos_fixed_point(
    sos_rows: Sequence[Sequence[float]],
    signal: Sequence[float],
    *,
    frac_bits: int = 15,
    quantize_coeffs: bool = True,
    quantization: str = "round",
) -> dict:
    """Simulate Direct Form I fixed-point cascade with exact integer MAC & shared postShift.

    Uses a single cascade-wide ``post_shift`` (matching Arm CMSIS-DSP ``S->postShift``)
    and exact arbitrary-precision integer accumulation before shifting and saturating to
    ``[-2^frac_bits, 2^frac_bits - 1]``.

    - ``quantization='truncate'`` matches official Arm ``arm_biquad_cascade_df1_q15/q31``
      two's-complement arithmetic right-shift (``acc >> shift``), including its ``-0.5 LSB``
      DC truncation bias.
    - ``quantization='round'`` applies round-to-nearest (``(acc + half) >> shift``) to
      isolate zero-mean quantization noise when comparing against white-noise Parseval L2.
    For ground-truth hardware verification against upstream Arm C code, run
    ``dev/tools/validation/verify_official_cmsis_dsp.py``.
    """
    if frac_bits not in (15, 31):
        raise ValueError("frac_bits must be 15 (Q15) or 31 (Q31)")
    if quantization not in ("round", "truncate"):
        raise ValueError("quantization must be 'round' or 'truncate'")

    scale = 1 << frac_bits
    max_int = scale - 1
    min_int = -scale

    def _sat_q(val: int) -> tuple[int, bool]:
        if val > max_int:
            return max_int, True
        if val < min_int:
            return min_int, True
        return val, False

    def _quant_signal(v: float) -> int:
        q = int(math.floor(v * scale + 0.5)) if quantization == "round" else int(math.floor(v * scale))
        return _sat_q(q)[0]

    # Single cascade-wide postShift shared across all stages (matches CMSIS-DSP S->postShift)
    if quantize_coeffs:
        max_c = max(
            max(abs(b0), abs(b1), abs(b2), abs(a1), abs(a2))
            for b0, b1, b2, _a0, a1, a2 in sos_rows
        )
        post_shift = 0
        limit = 1.0 - (2.0 ** (-frac_bits))
        while max_c / (1 << post_shift) > limit and post_shift < 15:
            post_shift += 1
        coeff_mult = 1 << (frac_bits - post_shift)
        shift = frac_bits - post_shift
        half = 1 << (shift - 1) if shift > 0 else 0
        int_rows = [
            (
                _sat_q(round(b0 * coeff_mult))[0],
                _sat_q(round(b1 * coeff_mult))[0],
                _sat_q(round(b2 * coeff_mult))[0],
                _sat_q(round(-a1 * coeff_mult))[0],
                _sat_q(round(-a2 * coeff_mult))[0],
            )
            for b0, b1, b2, _a0, a1, a2 in sos_rows
        ]
    else:
        post_shift = 0
        shift = frac_bits
        half = 1 << (shift - 1)
        int_rows = None

    x_int = [_quant_signal(s) for s in signal]
    stage_clips: list[int] = []
    stage_peaks: list[float] = []

    for idx, (b0, b1, b2, _a0, a1, a2) in enumerate(sos_rows):
        y_int = [0] * len(x_int)
        x1 = x2 = y1 = y2 = 0
        clips = 0
        peak_int = 0
        if int_rows is not None:
            qb0, qb1, qb2, qa1_pos, qa2_pos = int_rows[idx]
            for i, x0 in enumerate(x_int):
                acc = qb0 * x0 + qb1 * x1 + qb2 * x2 + qa1_pos * y1 + qa2_pos * y2
                shifted = (acc + half) >> shift if (quantization == "round" and shift > 0) else (acc >> shift)
                yq, clipped = _sat_q(shifted)
                if clipped:
                    clips += 1
                x2, x1 = x1, x0
                y2, y1 = y1, yq
                y_int[i] = yq
                ay = -yq if yq < 0 else yq
                if ay > peak_int:
                    peak_int = ay
        else:
            for i, x0 in enumerate(x_int):
                acc_f = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2)
                shifted = int(math.floor(acc_f + 0.5)) if quantization == "round" else int(math.floor(acc_f))
                yq, clipped = _sat_q(shifted)
                if clipped:
                    clips += 1
                x2, x1 = x1, x0
                y2, y1 = y1, yq
                y_int[i] = yq
                ay = -yq if yq < 0 else yq
                if ay > peak_int:
                    peak_int = ay
        stage_clips.append(clips)
        stage_peaks.append(peak_int / scale)
        x_int = y_int

    return {
        "output": [v / scale for v in x_int],
        "stage_clips": stage_clips,
        "total_clips": sum(stage_clips),
        "stage_peaks": stage_peaks,
        "post_shift": post_shift,
        "quantization": quantization,
    }


def compute_snr_db(reference: Sequence[float], test: Sequence[float], skip: int = 0) -> tuple[float, float]:
    """Compute (SNR_dB, rms_error_dBFS) of test relative to float64 reference."""
    ref_slice = reference[skip:]
    test_slice = test[skip:]
    sig_pow = sum(r * r for r in ref_slice) / max(1, len(ref_slice))
    err_pow = sum((r - t) ** 2 for r, t in zip(ref_slice, test_slice)) / max(1, len(ref_slice))
    rms_err = math.sqrt(max(err_pow, 1e-300))
    err_dbfs = 20.0 * math.log10(rms_err)
    snr_db = 10.0 * math.log10(max(sig_pow, 1e-300) / max(err_pow, 1e-300))
    return snr_db, err_dbfs


def db(linear: float) -> float:
    return 20.0 * math.log10(max(abs(linear), 1e-300))


def print_header(number: int, title: str) -> None:
    bar = "=" * 78
    print(f"\n{bar}")
    print(f"  EXAMPLE {number}: {title}")
    print(bar)


def print_comparison_table(rows: Sequence[tuple[str, str, str]]) -> None:
    """Print a 3-column (Metric | Before | After) ASCII comparison table."""
    col1 = max(len("Metric"), *(len(r[0]) for r in rows))
    col2 = max(len("Before (Conventional)"), *(len(r[1]) for r in rows))
    col3 = max(len("After (Dexted DSP)"), *(len(r[2]) for r in rows))
    sep = f"+-{'-' * col1}-+-{'-' * col2}-+-{'-' * col3}-+"
    print(sep)
    print(f"| {'Metric':<{col1}} | {'Before (Conventional)':<{col2}} | {'After (Dexted DSP)':<{col3}} |")
    print(sep)
    for m, b, a in rows:
        print(f"| {m:<{col1}} | {b:<{col2}} | {a:<{col3}} |")
    print(sep)
