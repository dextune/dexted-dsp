# Phase/group-delay certification, interval Sturm masks, and WCPG-gated CMSIS export

**Tested library:** Dexted DSP `0.7.0`

A filter can pass a whole-band gain check while an internal fixed-point state exceeds its register range. This example checks phase and delay, localizes a narrow peak, and shows how topology and the allowed input level affect a Q15 decision.

This runnable showcase demonstrates five proof-carrying verification workflows in a single zero-dependency script:

1. **Minimum-phase (`strict` vs `weak`) and group-delay ripple certification** (`dexted-dsp/phase-delay/v1`), including rejecting bands that contain a unit-circle transmission zero.
2. **Tight non-dyadic peak mask resolution** via the exact **interval Sturm fallback** (`dexted-dsp/mask/v1`) when dyadic quadratic-Bernstein subdivision hits its node budget.
3. **State-space WCPG fixed-point non-overflow** (`dexted-dsp/wcpg/v1`): comparing a `DF1` pass against a `DF2` internal state (`state_w`) overflow, then synthesizing a concrete bit-true `Q15` integer input sequence witness with `synthesize_fixed_point_witness`.
4. **WCPG-gated CMSIS-DSP C header export** (`export_cmsis_c_header(..., verify_wcpg=True)`), failing closed on a filter whose `H-infinity` gain is `< 1.0` yet whose time-domain `l1` / WCPG peak overflows `Q15` at full scale, and emitting `#define <SYMBOL>_WCPG_VERIFIED (1)` once input headroom is safe.
5. **FDN small-gain (`dexted-dsp/fdn/v1`), time-varying TPT-SVF parameter-box (`dexted-dsp/tv-svf/v1`), and Rational SOS (`dexted-dsp/rational-sos/v1`)** proof-carrying certification.

## Files in this folder

- [run_demo.py](run_demo.py) — Zero-dependency Python script that runs all five workflows.

## Running the showcase

From the repository root with Python 3.10 or later, run the following command. The script loads the local source when available.

```bash
python examples/phase-wcpg-and-fdn/run_demo.py
```

In the Q15 all-pass example the transfer-only check succeeds. The scalar deployment check refuses full-scale input and approves a 0.4 FS limit. That limit is a requirement on the samples the application supplies. The exporter does not attenuate the signal.

The example retains the legacy `verify_wcpg` argument for comparison. In 0.7.0, Q15 and Q31 default to hardware-safe verification. Use [a trusted policy and detached replay](../../docs/reference/cmsis-deployment.md#policy-export-and-replay) for a firmware release.

## Highlights from the Python API

```python
import math
from dexted_dsp import (
    BandSpec,
    Biquad,
    PhaseDelayBandSpec,
    check_mask,
    check_minimum_phase,
    check_phase_delay,
    check_wcpg,
    export_cmsis_c_header,
    synthesize_fixed_point_witness,
)

# 1. Minimum-phase (weak vs strict) and passband group-delay ripple
butter_lp = [
    Biquad.from_coefficients((
        0.04953299635725993,
        0.09906599271451986,
        0.04953299635725993,
        -1.3072850288491234,
        0.5054170142781631,
    ))
]
assert check_minimum_phase(butter_lp, mode="weak").passed
assert not check_minimum_phase(butter_lp, mode="strict").passed

gd = check_phase_delay(
    butter_lp,
    [PhaseDelayBandSpec(0.0, 3000.0, min_group_delay_samples=1.0, max_group_delay_samples=6.0, max_group_delay_ripple_samples=2.0)],
    sample_rate_hz=48_000.0,
    minimum_phase="weak",
)
assert gd.verified

# 2. Exact interval Sturm fallback on a 1e-11 margin above a non-dyadic resonant peak
resonator = [Biquad.from_coefficients((0.25, 0.0, 0.0, -0.8, 0.64))]
tight_cap = math.sqrt(625.0 / 972.0) + 1e-11
mask_res = check_mask(resonator, [BandSpec(4000.0, 12000.0, max_gain=tight_cap)], sample_rate_hz=48_000.0, max_nodes=16)
assert mask_res.verified and mask_res.proof["bands"][0]["proof_kind"] == "sturm"

# 3. DF1 pass vs DF2 internal state overflow + bit-true Q15 overflow witness
resonant_lp = [Biquad.from_coefficients((0.04, 0.08, 0.04, -1.5, 0.75))]
assert check_wcpg(resonant_lp, fmt="q15", topology="df1", max_input=0.5).verified
assert not check_wcpg(resonant_lp, fmt="q15", topology="df2", max_input=0.5).verified
witness = synthesize_fixed_point_witness(resonant_lp, fmt="q15", topology="df2", max_input=0.5)
assert witness.overflow_witness is not None

# 4. WCPG-gated CMSIS-DSP Q15 C header export (fail-closed on overflow risk)
allpass_09 = [Biquad.from_coefficients((-0.54, 0.9, 0.0, -0.6, 0.0))]
blocked = export_cmsis_c_header(allpass_09, fmt="q15", symbol="ap_demo", max_gain=1.0, verify_wcpg=True, wcpg_max_input=1.0)
assert not blocked.verified and blocked.header_text == "" and blocked.verification_status == "wcpg_overflow_risk"
passed = export_cmsis_c_header(allpass_09, fmt="q15", symbol="ap_demo", max_gain=1.0, verify_wcpg=True, wcpg_max_input=0.4)
assert passed.deployment_approved and "#define AP_DEMO_WCPG_VERIFIED (1)" in passed.header_text
```

## Mathematical background

- [Minimum-phase, additive group-delay, and interval Sturm proofs](../../docs/research/proofs/phase-delay.md)
- [State-space WCPG fixed-point verification and overflow witnesses](../../docs/research/proofs/wcpg.md)
- [FDN small-gain and time-varying TPT-SVF proofs](../../docs/research/proofs/fdn-svf.md)
- [Chebyshev Rational Sum-of-Squares positivity certificates](../../docs/research/proofs/rational-sos.md)
