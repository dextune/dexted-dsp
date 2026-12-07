#!/usr/bin/env python3
"""Example 2: Eliminate +18.5 dB internal stage clipping in Q15 and boost audio SNR."""
from __future__ import annotations

import json
import math
import time

from common import (
    EXAMPLES_DIR,
    compute_snr_db,
    db,
    ensure_dexted_dsp_importable,
    print_comparison_table,
    print_header,
    simulate_sos_fixed_point,
    simulate_sos_float64,
    to_sos_rows,
)

ensure_dexted_dsp_importable()

from dexted_dsp import pair_and_scale_sos  # noqa: E402


def run() -> dict:
    print_header(2, "Internal Stage Scaling & Q15 Fixed-Point SNR Boost")

    sos_path = EXAMPLES_DIR / "dsp-quantization-failures" / "interstage_clip_sos.json"
    sos = json.loads(sos_path.read_text(encoding="utf-8"))
    orig_rows = to_sos_rows(sos)
    fs = 48000.0

    # --- Apply Dexted DSP pole-zero pairing + ordering + L-infinity stage scaling ---
    t0 = time.perf_counter()
    scaled = pair_and_scale_sos(sos, target_internal_db=0.0, preserve_overall_gain=True)
    opt_ms = (time.perf_counter() - t0) * 1000.0
    opt_rows = to_sos_rows(scaled.scaled_sections)

    # --- Time-domain audio test: 1 kHz + 400 Hz + 3.2 kHz multitone (0.45 FS) ---
    n_samples = 4096
    signal = [
        0.35 * math.sin(2.0 * math.pi * 1000.0 * n / fs)
        + 0.05 * math.sin(2.0 * math.pi * 400.0 * n / fs)
        + 0.05 * math.sin(2.0 * math.pi * 3200.0 * n / fs)
        for n in range(n_samples)
    ]

    # Float64 ground-truth reference (identical transfer function for original & scaled)
    ref_orig, _ = simulate_sos_float64(orig_rows, signal)
    ref_opt, _ = simulate_sos_float64(opt_rows, signal)
    tf_diff_db = db(max(abs(a - b) for a, b in zip(ref_orig, ref_opt)))

    # Q15 fixed-point simulation: Before vs After
    q15_before = simulate_sos_fixed_point(orig_rows, signal, frac_bits=15)
    q15_after = simulate_sos_fixed_point(opt_rows, signal, frac_bits=15)

    snr_before, err_before_dbfs = compute_snr_db(ref_orig, q15_before["output"], skip=256)
    snr_after, err_after_dbfs = compute_snr_db(ref_opt, q15_after["output"], skip=256)
    snr_gain = snr_after - snr_before

    print(f"Dataset : {sos_path.relative_to(EXAMPLES_DIR.parent)} (3-stage 48 kHz EQ)")
    print(f"End-to-end float64 response difference after scaling: {tf_diff_db:.1f} dB (preserved)\n")

    print_comparison_table([
        ("Worst internal stage gain", f"{scaled.original_max_internal_db:+.2f} dB", f"{scaled.scaled_max_internal_db:+.2f} dB ({scaled.improvement_db:+.2f} dB better)"),
        ("Q15 internal stage clips", f"{q15_before['total_clips']:,} samples", f"{q15_after['total_clips']:,} samples"),
        ("Q15 stage-by-stage clips", str(q15_before["stage_clips"]), str(q15_after["stage_clips"])),
        ("Q15 output SNR vs float64", f"{snr_before:.2f} dB", f"{snr_after:.2f} dB ({snr_gain:+.2f} dB gain)"),
        ("Q15 RMS error floor", f"{err_before_dbfs:.2f} dBFS", f"{err_after_dbfs:.2f} dBFS"),
        ("Optimization time", "-", f"{opt_ms:.2f} ms"),
    ])

    return {
        "example": "2. Q15 Stage Scaling",
        "before": f"SNR {snr_before:.1f} dB ({q15_before['total_clips']:,} clips)",
        "after": f"SNR {snr_after:.1f} dB ({snr_gain:+.1f} dB, {q15_after['total_clips']} clips)",
    }


if __name__ == "__main__":
    run()
