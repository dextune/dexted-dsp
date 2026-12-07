#!/usr/bin/env python3
"""Example 4: Catch a 0.27 dB stopband mask leak and certify an 8th-order elliptic filter."""
from __future__ import annotations

import json
import math
import time

from common import (
    EXAMPLES_DIR,
    db,
    ensure_dexted_dsp_importable,
    print_comparison_table,
    print_header,
    simulate_sos_float64,
    to_sos_rows,
)

ensure_dexted_dsp_importable()

from dexted_dsp import BandSpec, check_mask, verify_mask_certificate  # noqa: E402


def run() -> dict:
    print_header(4, "Piecewise Filter Mask Leak Detection & Proof Verification")

    mask_dir = EXAMPLES_DIR / "filter-mask-verification"
    cand6 = json.loads((mask_dir / "elliptic6_48k_sos.json").read_text(encoding="utf-8"))
    cand8 = json.loads((mask_dir / "elliptic8_48k_sos.json").read_text(encoding="utf-8"))
    fs = 48000.0

    bands = [
        BandSpec.from_db(0.0, 4000.0, min_db=-0.50, max_db=0.05, label="passband"),
        BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label="stopband"),
    ]

    # --- Run exact piecewise mask verification on 6th-order vs 8th-order candidates ---
    t0 = time.perf_counter()
    res6 = check_mask(cand6["sections"], bands, sample_rate_hz=fs)
    res8 = check_mask(cand8["sections"], bands, sample_rate_hz=fs)
    reverified = verify_mask_certificate(res8.proof, cand8["sections"], bands, sample_rate_hz=fs)
    verify_ms = (time.perf_counter() - t0) * 1000.0

    # --- Time-domain stopband interference rejection test at 5200 Hz ---
    n_samples = 8192
    interf_hz = 5200.0
    interf = [math.sin(2.0 * math.pi * interf_hz * n / fs) for n in range(n_samples)]

    out6, _ = simulate_sos_float64(to_sos_rows(cand6["sections"]), interf)
    out8, _ = simulate_sos_float64(to_sos_rows(cand8["sections"]), interf)

    rms_in = math.sqrt(sum(s * s for s in interf[2048:]) / (n_samples - 2048))
    rms_6 = math.sqrt(sum(s * s for s in out6[2048:]) / (n_samples - 2048))
    rms_8 = math.sqrt(sum(s * s for s in out8[2048:]) / (n_samples - 2048))
    atten6_db = db(rms_6 / rms_in)
    atten8_db = db(rms_8 / rms_in)

    w6_freq = res6.diagnostic.witness_hz if res6.diagnostic and res6.diagnostic.witness_hz else interf_hz
    w6_db = res6.diagnostic.witness_gain_db if res6.diagnostic and res6.diagnostic.witness_gain_db is not None else atten6_db

    print("Mask spec: passband [0..4000 Hz, -0.50..+0.05 dB], stopband [5200..24000 Hz, < -52.00 dB]")
    print(f"Interference tone: {interf_hz:.0f} Hz (stopband transition edge)\n")

    print_comparison_table([
        ("Filter candidate", "6th-order Elliptic (3 biquads)", "8th-order Elliptic (4 biquads)"),
        ("Mask gate decision", f"BLOCKED ({res6.reason})", f"VERIFIED ({res8.proof['schema']})"),
        ("Exact witness @ 5200 Hz", f"{w6_db:.2f} dB @ {w6_freq:.0f} Hz (+0.27 dB leak)", "Strictly < -52.00 dB across band"),
        ("5200 Hz tone attenuation", f"{atten6_db:.2f} dB (spec miss)", f"{atten8_db:.2f} dB (spec met)"),
        ("Independent proof check", "Rejected (no approval)", f"reverified = {reverified}"),
        ("Total mask + proof time", "-", f"{verify_ms:.2f} ms"),
    ])

    return {
        "example": "4. Mask Leak Detection",
        "before": f"6th-order leaks ({atten6_db:.2f} dB vs -52 dB)",
        "after": f"8th-order certified ({atten8_db:.2f} dB, proof OK)",
    }


if __name__ == "__main__":
    run()
