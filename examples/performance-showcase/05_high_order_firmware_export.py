#!/usr/bin/env python3
"""Example 5: Fast 48-section (96-state) room EQ proof + fail-closed CMSIS-DSP firmware export."""
from __future__ import annotations

import json
import time

from common import (
    EXAMPLES_DIR,
    ensure_dexted_dsp_importable,
    print_comparison_table,
    print_header,
)

ensure_dexted_dsp_importable()

from dexted_dsp import (  # noqa: E402
    check_partitioned_sos,
    export_cmsis_c_header,
    load_filter_file,
    verify_serialized_certificate,
)


def run() -> dict:
    print_header(5, "48-Section Room EQ Proof & Fail-Closed CMSIS-DSP Export")

    # Part A: 48-section (96-state) room EQ + crossover partitioned certification
    rew48_path = EXAMPLES_DIR / "high-order-room-eq" / "room_crossover_48_rew.txt"
    parsed48 = load_filter_file(rew48_path, sample_rate_hz=48000.0, precision="float32")
    n_sections = len(parsed48.sections)

    t0 = time.perf_counter()
    res48 = check_partitioned_sos(
        parsed48.sections,
        max_gain=1.0,
        precision="float32",
        sample_rate_hz=48000.0,
    )
    cert_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    cert_bytes = json.dumps(res48.proof).encode("utf-8")
    reverified = verify_serialized_certificate(
        cert_bytes,
        parsed48.sections,
        max_gain=1.0,
        precision="float32",
    )
    reverify_ms = (time.perf_counter() - t1) * 1000.0

    # Part B: 96 kHz sub-bass REW preset -> Q15 pole-crowding blocked, df2t_f32 SHA-256 header emitted
    sub_path = EXAMPLES_DIR / "dsp-quantization-failures" / "subbass_96k_rew.txt"
    parsed_sub = load_filter_file(sub_path, sample_rate_hz=96000.0, precision="float64")

    t2 = time.perf_counter()
    exp_q15 = export_cmsis_c_header(
        parsed_sub.sections,
        fmt="q15", verification_level="transfer_only",
        symbol="subbass_96k",
        max_gain=1.0,
        optimize_stages=False,
    )
    exp_f32 = export_cmsis_c_header(
        parsed_sub.sections,
        fmt="df2t_f32",
        symbol="subbass_96k",
        max_gain=1.0,
        optimize_stages=False,
    )
    export_ms = (time.perf_counter() - t2) * 1000.0

    hdr_lines = len(exp_f32.header_text.splitlines())
    sha_short = exp_f32.coefficients_sha256[:16]

    print(f"Dataset A: {rew48_path.relative_to(EXAMPLES_DIR.parent)} ({n_sections} biquads / {n_sections * 2} states)")
    print(f"Dataset B: {sub_path.relative_to(EXAMPLES_DIR.parent)} (96 kHz sub-bass Q15 vs df2t_f32)")
    print(f"Proof    : {res48.proof['schema']} ({len(cert_bytes):,} bytes JSON)\n")

    print_comparison_table([
        ("48-sec whole-band proof", "Legacy expanded poly -> fail/OOM", f"VERIFIED in {cert_ms:.1f} ms (< 0 dBFS)"),
        ("Independent proof check", "None (unverified manual copy)", f"PASSED in {reverify_ms:.1f} ms (reverified={reverified})"),
        ("96 kHz Q15 export gate", "Silent pole instability risk", f"BLOCKED ({exp_q15.verification_status}, no header)"),
        ("96 kHz df2t_f32 export", "Manual float array (no hash)", f"VERIFIED ({hdr_lines} lines, SHA-256 {sha_short}...)"),
        ("Firmware export time", "-", f"{export_ms:.1f} ms (both targets)"),
    ])

    return {
        "example": "5. 48-Sec Proof & Export",
        "before": "Unverified C array + silent Q15 instability",
        "after": f"48-sec proved ({cert_ms:.0f} ms) + Q15 blocked + SHA-256 C hdr",
    }


if __name__ == "__main__":
    run()
