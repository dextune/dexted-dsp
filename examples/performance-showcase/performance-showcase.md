# Runnable 5-example performance showcase

**Tested library:** Dexted DSP `0.3.0` on Windows x86-64 (Python 3.10.4, zero third-party runtime dependencies).

This showcase runs five self-contained, deterministic DSP scenarios that contrast conventional workflows (sampled FFT grids, unscaled Q15 cascades, unverified C exports) against Dexted DSP's exact verification, stage scaling, fixed-point noise auditing, mask checking, and fail-closed CMSIS-DSP header generation.

All five scripts run end-to-end in under 1 second with no external dependencies beyond Python 3.10+ and Dexted DSP.

## Quick run

```bash
# Run all 5 examples and print the summary scorecard:
python examples/performance-showcase/run_all.py

# Or run any individual example:
python examples/performance-showcase/01_hidden_resonance_clipping.py
python examples/performance-showcase/02_stage_scaling_snr_boost.py
python examples/performance-showcase/03_fixed_point_noise_audit.py
python examples/performance-showcase/04_mask_leak_detection.py
python examples/performance-showcase/05_high_order_firmware_export.py
```

## Measured Before vs After summary

| # | Scenario | Script & Data | Before (Conventional) | After (Dexted DSP) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Off-grid high-Q resonance | [01_hidden_resonance_clipping.py](01_hidden_resonance_clipping.py) | 1024-pt grid reports `-3.31 dB` (false pass) -> **3,291 clipped samples** | Exact `+1.94 dB` peak caught in `2.0 ms`, `-1.95 dB` preamp -> **0 clips** |
| 2 | Q15 internal stage clipping & SNR | [02_stage_scaling_snr_boost.py](02_stage_scaling_snr_boost.py) | Stage 1 hits `+18.50 dB` -> **340 clips**, Q15 SNR **`1.65 dB`** | `pair_and_scale_sos` compresses internal peak to `0.00 dB` -> **0 clips**, Q15 SNR **`34.71 dB` (`+33.06 dB`)** |
| 3 | Fixed-point roundoff noise audit | [03_fixed_point_noise_audit.py](03_fixed_point_noise_audit.py) + [lowfreq_room_eq_48k.json](data/lowfreq_room_eq_48k.json) | Q15 noise floor `-40.93 dBFS` (predicted `-41.54 dBFS`, `0.60 dB` error), SNR `15.85 dB` | Q31 noise floor `-139.01 dBFS` (**`-98.1 dB`**), SNR **`113.93 dB` (`+98.07 dB`)** |
| 4 | Piecewise filter mask leak | [04_mask_leak_detection.py](04_mask_leak_detection.py) | 6th-order elliptic leaks `+0.27 dB` at `5200 Hz` (`-51.73 dB` vs `-52.00 dB` spec) | Blocked with exact `5200 Hz` witness; 8th-order certified (`-55.09 dB`, `mask/v1` proof reverified) |
| 5 | 48-section proof & CMSIS export | [05_high_order_firmware_export.py](05_high_order_firmware_export.py) | Unverified manual C array + silent Q15 pole instability at 96 kHz | 48-section (`96`-state) cascade proved in `~300 ms` + Q15 blocked fail-closed + SHA-256 `df2t_f32` header |

## Scope

- All time-domain simulations in [common.py](common.py) use pure-Python Direct Form I `float64` and `Q15`/`Q31` arithmetic so the showcase runs offline without NumPy or SciPy.
- Mathematical certificates (`check_sos`, `check_mask`, `check_partitioned_sos`, `export_cmsis_c_header`) certify the exact represented transfer functions and quantized coefficients; target-processor verification remains recommended for hardware-specific saturation modes.
