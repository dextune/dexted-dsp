#!/usr/bin/env python3
"""Run all 5 Dexted DSP performance showcase examples and print a summary scorecard."""
from __future__ import annotations

import importlib
import time

from common import print_comparison_table


MODULES = (
    "01_hidden_resonance_clipping",
    "02_stage_scaling_snr_boost",
    "03_fixed_point_noise_audit",
    "04_mask_leak_detection",
    "05_high_order_firmware_export",
)


def main() -> None:
    t0 = time.perf_counter()
    summaries = []
    for name in MODULES:
        mod = importlib.import_module(name)
        summaries.append(mod.run())
    total_s = time.perf_counter() - t0

    bar = "=" * 78
    print(f"\n{bar}")
    print(f"  FINAL SUMMARY SCORECARD (5 examples completed in {total_s:.2f} s)")
    print(bar)
    print_comparison_table([
        (s["example"], s["before"], s["after"]) for s in summaries
    ])


if __name__ == "__main__":
    main()
