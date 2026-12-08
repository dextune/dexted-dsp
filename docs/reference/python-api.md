# Python interface

Install with `python -m pip install .` at the repository root. The public import is `dexted_dsp`.

```python
from dexted_dsp import (
    BandSpec,
    Biquad,
    analyze_fixed_point,
    certify,
    check_filter,
    check_mask,
    export_cmsis_c_header,
    pair_and_scale_sos,
    verify_biquad,
)

b = Biquad.from_coefficients([0.25, 0.0, 0.0, -0.5, 0.0], precision='float32')
r = certify(b, max_gain=1.0)
assert r.certified and verify_biquad(r.as_dict(), b, max_gain=1.0)

res = check_filter([[0.25, 0.0, 0.0, 1.0, -0.5, 0.0]], max_gain=1.0, sample_rate_hz=48000.0)
assert res.verified
```

- `Biquad` supports finite binary64 inputs. `from_coefficients(..., precision='float32')` rounds coefficients explicitly before analysis.
- `certify(biquad, max_gain=...)` tests strict denominator stability and strict peak-gain limit.
- `certify_cascade(sections, ..., max_depth=48, max_nodes=20000)` uses a resource-bounded dyadic positivity cover and may report `unknown`.
- `verify_biquad` and `verify_cascade` independently validate a claimed successful certificate against the given input.
- The API does **not** return an exact peak-gain value or audio signal; the `max_gain` argument is a user-supplied threshold.

[Full API semantics](API.md) · [Usage guide](../guides/USER_GUIDE.md) · [Tests](../guides/TESTING.md)

## New offline user-facing inspection

[Precise API semantics, strict thresholds, gain enclosures, certificate verification and examples](../product/inspection.md).


## Peak-localization API

`from dexted_dsp import localize_peak, PeakRegion`. Certified output is `PeakRegion.cosine_intervals` as rational strings. Optional `frequency_hz_approx` must never be treated as an outward-rounded certified Hz interval. [Exact derivation](../research/proofs/peak-localization.md).

## Phase-delay (`dexted-dsp/phase-delay/v1`) and State-Space WCPG (`dexted-dsp/wcpg/v1`) APIs

- `check_minimum_phase(source, *, mode='strict')` classifies strict (`|z_i| < 1`, $b_0 \neq 0$) and weak (`|z_i| <= 1`, $b_0 \neq 0$) minimum-phase numerators across 1–64 sections.
- `check_phase_delay(source, bands, *, sample_rate_hz=..., minimum_phase='none')` and `PhaseDelayBandSpec` certify piecewise group-delay floors, ceilings, and ripple (phase-linearity dispersion) via the exact affine-over-quadratic reduction, rechecked by `verify_phase_delay_certificate`. [Derivation](../research/proofs/phase-delay.md).
- `check_wcpg(source, *, fmt='q31', topology='df1', quantization='round', post_shift=None, max_input=1.0, accumulator_guard_bits=None)` certifies inductive fixed-point register non-overflow and worst-case roundoff feedback error across `df1`, `df2`, and `df2t`, rechecked independently by `verify_wcpg_certificate`; `synthesize_fixed_point_witness` generates bit-true integer overflow and zero-input deadband limit-cycle counterexamples. [Derivation](../research/proofs/wcpg.md).
- `cos_to_hz_enclosure(cos_lo, cos_hi, sample_rate_hz)` converts exact rational cosine intervals into certified outward binary64 `[low_hz, high_hz]` enclosures via monotone bisection.

## FDN (`dexted-dsp/fdn/v1`), Time-Varying SVF (`dexted-dsp/tv-svf/v1`), and Rational SOS (`dexted-dsp/rational-sos/v1`) APIs

- `check_fdn(mixing_matrix, absorption_channels, *, precision='float64')` certifies delay-independent BIBO stability of 1–16 channel FDNs via exact rational `LDL*` mixing-matrix bounds and per-channel absorption proofs, rechecked by `verify_fdn_certificate`. [Derivation](../research/proofs/fdn-svf.md).
- `check_tv_svf_trajectory(trajectory, *, horizon=2, max_contraction=0.999999)` and `check_tv_svf_box(g_min, g_max, k_min, k_max, *, contraction=0.9999)` certify time-varying Cytomic/Zavalishin TPT-SVF stability, rechecked by `verify_tv_svf_certificate`.
- `check_rational_sos(source, max_gain=1.0, *, precision='float64')` certifies whole-band positivity via a compact Chebyshev `LDL*` Markov–Lukács identity, rechecked independently in monomial `Fraction` arithmetic by `verify_rational_sos_certificate`. [Derivation](../research/proofs/rational-sos.md).
