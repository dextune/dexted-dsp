# Practical EQ, Quantization & Inter-Stage Overflow Audit

> **Reproduce in < 5 seconds (zero external dependencies):**
> ```bash
> PYTHONPATH=src/python python dev/tools/validation/audit_practical_eq.py
> ```

This report measures **five realistic audio & embedded IIR/SOS filter chains** (representative offline designs—not proprietary vendor exports) using Dexted DSP's exact integer Bernstein engine. It demonstrates four failure modes that standard `freqz` grid plots silently miss, and how `dexted-dsp headroom` and `dexted-dsp optimize-stages` catch and resolve them.

## Summary Results (Measured with `dexted-dsp v0.1.0`)

| Practical Scenario | Grid (1024-pt) | Exact `float64` | Grid Under-Estimate | `Q15` Export Result | Internal Stage Peak (Orig → Opt) | Stage Gain Saved | BIBO $\ell_1$ Transient Bound |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Harman Over-Ear EQ (6-band, 48 kHz)** | `-0.20 dB` | `-0.20 dB` | `+0.002 dB` | **`+0.01 dB` (crosses 0 dB)** | `-0.20 → -0.19 dB` | `0.00 dB` | `+3.52 dB` |
| **Studio Room-Mode EQ (High-Q, 48 kHz)** | `-0.73 dB` | **`-0.29 dB`** | **`+0.44 dB`** | **UNSTABLE (pole ≥ 1)** | `0.00 → 0.01 dB` | `0.00 dB` | `+4.18 dB` |
| **Smart Speaker Bass + Subsonic (48 kHz)** | `+6.44 dB` | **`+6.95 dB`** | **`+0.52 dB`** | **UNSTABLE (pole ≥ 1)** | **`+12.63 → +6.96 dB`** | **`-5.68 dB`** | `+11.40 dB` |
| **Telecom / VoIP Narrowband EQ (16 kHz)** | `+1.38 dB` | `+1.39 dB` | `+0.003 dB` | `+1.39 dB` | `+2.00 → +1.39 dB` | **`-0.61 dB`** | `+7.56 dB` |
| **Boost-First Mastering Cascade (48 kHz)** | `0.00 dB` | `0.00 dB` | `+0.002 dB` | **`+2.29 dB` (+2.3 dB drift)** | **`+13.77 → +0.01 dB`** | **`-13.77 dB`** | `+3.05 dB` |

*(Exact bounds reported at `peak_bits=12` for headroom and `peak_bits=10` for stage optimization; slight upper-bound enclosure widths ~0.006 dB are mathematically conservative.)*

---

## Key Practical Takeaways

### 1. Uniform Frequency Grids Underestimate Low-Frequency High-Q Peaks
In **Studio Room-Mode EQ** (`48 Hz`, `Q = 6.0` and `63 Hz`, `Q = 12.0` at `48 kHz`) and **Smart Speaker Bass + Subsonic**, a 1,024-point uniform grid misses the true continuous-band peak by **0.44 dB to 0.52 dB**. On a preset tuned right up to `0 dBFS`, a 0.5 dB underestimation guarantees audible digital clipping.

### 2. `float64 → Q15` Fixed-Point Export Silently Breaks Stability & Headroom
- **Two of five realistic chains became mathematically unstable** (`pole radius ≥ 1.0`) when quantized to CMSIS-DSP `Q15` (`post_shift=1`)—meaning the filter would oscillate or blow up on an ARM Cortex-M MCU even though it looked completely stable in `float64`.
- **Boost-First Mastering Cascade** stayed stable in `Q15` but suffered a **+2.29 dB peak gain blowup** from coefficient quantization alone.
- **Harman Over-Ear EQ** crossed the `0 dBFS` ceiling (`-0.20 dB → +0.01 dB`) after `Q15` quantization.

### 3. Hidden Inter-Stage Overflow & One-Command Recovery (`optimize-stages`)
- **Boost-First Mastering Cascade** has a `0.00 dB` overall output peak—yet its intermediate stage hits **`+13.77 dB`**, which clips any fixed-point or bounded-headroom intermediate buffer. Running `dexted-dsp optimize-stages` reorders `[0, 1, 2, 3] → [2, 3, 0, 1]`, keeping the exact same overall transfer function while cutting the worst internal peak by **13.77 dB** (`+13.77 dB → +0.01 dB`).
- **Smart Speaker Bass + Subsonic** drops its worst internal stage peak from **`+12.63 dB` to `+6.96 dB`** (**5.68 dB saved** — nearly 1 full bit of fixed-point headroom recovered for free).

### 4. Frequency-Domain `0 dBFS` Does Not Prevent Time-Domain Transient Overshoot
Even when a cascade is certified at `≤ 0 dBFS` across all frequencies (e.g., **Harman Over-Ear EQ** at `-0.20 dB`), its time-domain BIBO $\ell_1$ impulse-response norm reaches **`+3.52 dB`** (and **`+4.18 dB`** for **Studio Room-Mode EQ**). For step/impulse-heavy signals or strict DAC/limiter budgets, `--bibo-l1` exposes worst-case transient headroom before hardware testing.
