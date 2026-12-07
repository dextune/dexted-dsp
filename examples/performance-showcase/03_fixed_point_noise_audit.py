#!/usr/bin/env python3
"""Example 3: Exact Parseval L2 fixed-point roundoff noise audit (Q15 vs Q31) validated against simulation."""
from __future__ import annotations

import json
import math
import random
import time

from common import (
    DATA_DIR,
    compute_snr_db,
    ensure_dexted_dsp_importable,
    print_comparison_table,
    print_header,
    simulate_sos_fixed_point,
    simulate_sos_float64,
    to_sos_rows,
)

ensure_dexted_dsp_importable()

from dexted_dsp import analyze_fixed_point  # noqa: E402


def run() -> dict:
    print_header(3, "Fixed-Point Roundoff Noise Audit (Q15 vs Q31)")

    data_path = DATA_DIR / "lowfreq_room_eq_48k.json"
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    sos = payload["sections"]
    sos_rows = to_sos_rows(sos)
    fs = payload["sample_rate_hz"]

    # --- Dexted DSP exact rational Parseval L2 noise & limit-cycle analysis ---
    t0 = time.perf_counter()
    fp_q15 = analyze_fixed_point(sos, fmt="q15")
    fp_q31 = analyze_fixed_point(sos, fmt="q31")
    audit_ms = (time.perf_counter() - t0) * 1000.0

    # --- Time-domain verification with deterministic low-level audio (-18 dBFS) ---
    rng = random.Random(2026)
    n_samples = 16384
    signal = [
        0.10 * math.sin(2.0 * math.pi * 440.0 * n / fs) + rng.uniform(-0.02, 0.02)
        for n in range(n_samples)
    ]

    ref_f64, _ = simulate_sos_float64(sos_rows, signal)
    # Keep exact coefficients in this check to isolate post-accumulator roundoff noise
    sim_q15 = simulate_sos_fixed_point(sos_rows, signal, frac_bits=15, quantize_coeffs=False)
    sim_q31 = simulate_sos_fixed_point(sos_rows, signal, frac_bits=31, quantize_coeffs=False)

    snr_q15, sim_noise_q15 = compute_snr_db(ref_f64, sim_q15["output"], skip=1024)
    snr_q31, sim_noise_q31 = compute_snr_db(ref_f64, sim_q31["output"], skip=1024)

    pred_vs_sim_q15 = abs(fp_q15.rounding_noise_dbfs - sim_noise_q15)
    noise_drop_db = sim_noise_q15 - sim_noise_q31

    print(f"Dataset : {data_path.name} (48 kHz 2-section low-frequency room EQ)")
    print(f"Parseval L2 prediction vs Q15 simulation error: {pred_vs_sim_q15:.2f} dB\n")

    print_comparison_table([
        ("Predicted roundoff noise", f"{fp_q15.rounding_noise_dbfs:.2f} dBFS (Q15)", f"{fp_q31.rounding_noise_dbfs:.2f} dBFS (Q31)"),
        ("Measured sim noise floor", f"{sim_noise_q15:.2f} dBFS (Q15)", f"{sim_noise_q31:.2f} dBFS (Q31, -{noise_drop_db:.1f} dB)"),
        ("Measured audio SNR", f"{snr_q15:.2f} dB", f"{snr_q31:.2f} dB ({snr_q31 - snr_q15:+.2f} dB)"),
        ("Worst limit-cycle bound", f"{fp_q15.worst_limit_cycle_lsb} LSB ({fp_q15.worst_limit_cycle_dbfs:.1f} dBFS)", f"{fp_q31.worst_limit_cycle_lsb} LSB ({fp_q31.worst_limit_cycle_dbfs:.1f} dBFS)"),
        ("Required guard bits", f"{fp_q15.max_required_guard_bits} bits", f"{fp_q31.max_required_guard_bits} bits"),
        ("Exact L2 audit time", "-", f"{audit_ms:.2f} ms"),
    ])

    return {
        "example": "3. Q15 vs Q31 Noise Audit",
        "before": f"Q15 noise {sim_noise_q15:.1f} dBFS (SNR {snr_q15:.1f} dB)",
        "after": f"Q31 noise {sim_noise_q31:.1f} dBFS (-{noise_drop_db:.1f} dB)",
    }


if __name__ == "__main__":
    run()
