# Catch DSP quantization, pole-crowding, and stage-ordering failures

**Tested library:** Dexted DSP `0.08` on Windows x86-64 (Python 3.10.4, SciPy 1.15.3, SymPy 1.14.0).

Standard frequency-grid checks evaluate end-to-end gain at a finite list of frequencies before target quantization. In audio and embedded DSP pipelines, three distinct failure modes slip past that check or break fixed-point deployment:

1. **Off-grid high-Q resonance:** A narrow peak falls strictly between FFT frequency bins.
2. **Low-frequency pole crowding at 96 kHz:** A stable floating-point room-correction preset loses strict Schur stability when quantized to Q15, while Q31 and CMSIS-DSP Direct Form II Transposed (`df2t_f32`, `df2t_f64`) remain strictly stable and within the gain policy.
3. **Internal stage clipping under a safe overall ceiling:** The end-to-end cascade stays below 0 dB, yet an early boost section drives an intermediate node above +18 dB before a later cut restores the output level.

All three fixtures in this folder are deterministic synthetic DSP configurations cross-checked against an independent SymPy exact rational root-counting oracle.

## 1. Off-grid resonance missed by 512-point and 1,024-point SciPy grids

[`offgrid_resonance_sos.json`](offgrid_resonance_sos.json) stores a single binary32 resonator centered at 6,011.72 Hz (`sample_rate = 48000 Hz`, pole radius `r = 0.9995`).

| Check | Reported peak (linear) | Decision at strict ceiling `1.0` |
| --- | ---: | --- |
| `scipy.signal.freqz_sos(sos, worN=512)` | `0.38717` (−8.24 dB) | False pass |
| `scipy.signal.freqz_sos(sos, worN=1024)` | `0.38776` (−8.23 dB) | False pass |
| Dexted DSP exact check (`--precision float32 --max-gain 1.0`) | `1.25000` (+1.94 dB) | **Rejected (`exit 1`, `condition_failed`)** |

```bash
python -m dexted_dsp check examples/20261206-dsp-quantization-failures/offgrid_resonance_sos.json \
  --precision float32 --max-gain 1.0
```

Expected result: exit code `1` with `"status": "condition_failed"`.

## 2. 96 kHz REW sub-bass preset: Q15 Schur breakdown vs verified Q31 and DF2T

[`subbass_96k_rew.txt`](subbass_96k_rew.txt) is a Room EQ Wizard (`Room EQ V5.31.3`) preset at 96 kHz combining a 28 Hz room-mode cut (`PEQ`, `Q = 8.0`), a 45 Hz fill (`PEQ`, `Q = 4.5`), a 60 Hz hum notch (`NO`, `Q = 12.0`), an unused `None` slot, and a `−6.50 dB` preamp.

At 96 kHz, 28 Hz places poles at angle `ω₀ = 0.00183 rad` near `z = 1`. Rounding feedback coefficients to signed 16-bit Q15 pushes the quantized denominator outside the strict Schur triangle, whereas Q31 and floating-point DF2T (`df2t_f32`, `df2t_f64`) preserve stability and verify under `max_gain = 1.0`.

| CMSIS-DSP target | Stability | Verification | Peak upper bound | State length macro |
| --- | --- | --- | ---: | --- |
| `q15` (DF1) | Unstable (`denominator_not_schur`) | **Blocked (`exit 1`)** | `None` (no header written) | Suppressed |
| `q31` (DF1, `postShift = 1`) | Stable | **Verified (`exit 0`)** | `−1.2525 dB` | `ROOM_EQ_STATE_LEN (12U)` |
| `df2t_f32` (DF2T) | Stable | **Verified (`exit 0`)** | `−1.3407 dB` | `ROOM_EQ_STATE_LEN (6U)` |
| `df2t_f64` (DF2T) | Stable | **Verified (`exit 0`)** | `−1.2525 dB` | `ROOM_EQ_STATE_LEN (6U)` |

```bash
# Q15 fails closed (exit 1) and does not emit an unsafe header:
python -m dexted_dsp export-cmsis examples/20261206-dsp-quantization-failures/subbass_96k_rew.txt \
  --sample-rate 96000 --fmt q15 --symbol room_eq --max-gain 1.0

# Cortex-M4F/M7 Direct Form II Transposed float32 passes (exit 0):
python -m dexted_dsp export-cmsis examples/20261206-dsp-quantization-failures/subbass_96k_rew.txt \
  --sample-rate 96000 --fmt df2t_f32 --symbol room_eq --max-gain 1.0
```

## 3. Eliminate +18.5 dB internal stage clipping via section reordering

[`interstage_clip_sos.json`](interstage_clip_sos.json) contains three 48 kHz sections whose end-to-end peak gain is `−0.50 dB` (`< 1.0`), so output-only checks pass. Inspecting cumulative internal stages reveals that Stage 1 boosts 1 kHz to **`+18.51 dB` (`8.42×`)** before Stage 2 attenuates it—enough to saturate fixed-point state registers without sufficient guard bits.

```bash
python -m dexted_dsp headroom examples/20261206-dsp-quantization-failures/interstage_clip_sos.json \
  --check-stages --bibo-l1
python -m dexted_dsp optimize-stages examples/20261206-dsp-quantization-failures/interstage_clip_sos.json
```

| Section ordering | Overall cascade peak | Worst-case internal stage peak | Improvement |
| --- | ---: | ---: | ---: |
| Original `[0, 1, 2]` | `−0.50 dB` | `+18.51 dB` (Stage 1) | Baseline |
| Optimized `[2, 1, 0]` | `−0.50 dB` | `−0.49 dB` (Stage 3) | **`19.00 dB`** |

## Scope and boundaries

- `check`, `headroom`, `optimize-stages`, and `export-cmsis` certify mathematical properties of the represented transfer functions and quantized coefficients.
- Accumulator bit growth, saturation instructions, and limit cycles during target execution still require target-kernel validation on the deployed processor.
