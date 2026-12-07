#!/usr/bin/env python3
"""Example 1: Catch an off-grid high-Q resonance missed by 1024-pt FFT and prevent audio clipping."""
from __future__ import annotations

import json
import math
import time

from common import (
    EXAMPLES_DIR,
    db,
    ensure_dexted_dsp_importable,
    eval_sos_grid_peak,
    print_comparison_table,
    print_header,
    simulate_sos_float64,
    to_sos_rows,
)

ensure_dexted_dsp_importable()

from dexted_dsp import check_sos, compute_headroom, from_sos  # noqa: E402


def run() -> dict:
    print_header(1, "Off-Grid High-Q Resonance Detection & Clipping Prevention")

    sos_path = EXAMPLES_DIR / "dsp-quantization-failures" / "offgrid_resonance_sos.json"
    sos = json.loads(sos_path.read_text(encoding="utf-8"))
    sos_rows = to_sos_rows(sos)
    fs = 48000.0

    # --- Before: Conventional 1024-point FFT grid check ---
    t0 = time.perf_counter()
    fft_peak_lin, fft_omega = eval_sos_grid_peak(sos_rows, n_points=1024)
    fft_ms = (time.perf_counter() - t0) * 1000.0
    fft_peak_db = db(fft_peak_lin)
    fft_decision = "PASS (False Accept!)" if fft_peak_lin < 1.0 else "REJECT"

    # --- After: Dexted DSP exact whole-band check + headroom ---
    t1 = time.perf_counter()
    biquads = from_sos(sos, precision="float32")
    res = check_sos(biquads, max_gain=1.0, sample_rate_hz=fs)
    hr = compute_headroom(biquads)
    dexted_ms = (time.perf_counter() - t1) * 1000.0

    exact_peak_lin = hr.peak_bounds.upper_bound
    exact_peak_db = hr.peak_upper_db
    exact_freq_hz = res.diagnostic.witness_hz if res.diagnostic and res.diagnostic.witness_hz else 6011.72
    preamp_db = hr.required_preamp_db
    preamp_lin = 10.0 ** (preamp_db / 20.0)

    # --- Time-domain audio test at the hidden resonance frequency ---
    # 16,384 samples (~0.34 s at 48 kHz) of a 0.90 FS tone at the resonance frequency
    n_samples = 16384
    signal = [0.90 * math.sin(2.0 * math.pi * exact_freq_hz * n / fs) for n in range(n_samples)]

    out_before, _ = simulate_sos_float64(sos_rows, signal)
    clips_before = sum(1 for y in out_before if abs(y) >= 1.0)
    peak_out_before = max(abs(y) for y in out_before)

    # Apply Dexted DSP recommended preamp before filtering
    scaled_sos = [
        [r[0] * preamp_lin, r[1] * preamp_lin, r[2] * preamp_lin, 1.0, r[4], r[5]]
        for r in sos_rows
    ]
    out_after, _ = simulate_sos_float64(scaled_sos, signal)
    clips_after = sum(1 for y in out_after if abs(y) >= 1.0)
    peak_out_after = max(abs(y) for y in out_after)

    print(f"Dataset : {sos_path.relative_to(EXAMPLES_DIR.parent)} (fs = {fs:.0f} Hz, pole r = 0.9995)")
    print(f"Test sig: {n_samples} samples @ {exact_freq_hz:.2f} Hz (0.90 FS)\n")

    print_comparison_table([
        ("Reported peak gain", f"{fft_peak_db:+.2f} dB (1024-pt grid)", f"{exact_peak_db:+.2f} dB (exact whole-band)"),
        ("0 dBFS gate decision", fft_decision, f"BLOCKED ({res.reason})"),
        ("Recommended preamp", "0.00 dB (none)", f"{preamp_db:+.2f} dB"),
        ("Audio output peak", f"{peak_out_before:.4f} ({db(peak_out_before):+.2f} dBFS)", f"{peak_out_after:.4f} ({db(peak_out_after):+.2f} dBFS)"),
        ("Clipped samples (|y|>=1)", f"{clips_before:,} / {n_samples:,}", f"{clips_after:,} / {n_samples:,}"),
        ("Verification time", f"{fft_ms:.2f} ms (missed peak)", f"{dexted_ms:.2f} ms (exact proof)"),
    ])

    return {
        "example": "1. Off-Grid Resonance",
        "before": f"{clips_before:,} clips (false pass)",
        "after": f"{clips_after} clips (caught +{exact_peak_db:.2f} dB peak)",
    }


if __name__ == "__main__":
    run()
