# Certificate representation and trust

Certificates bind the exact decoded input coefficients and the strict gain threshold. Save them as JSON with `dexted-dsp check ... --output certificate.json` and recheck them with `dexted-dsp verify <input.json> <certificate.json>`.

- For biquads, exact-integer sign witnesses support a universal gain-condition decision. The verifier recomputes the rational decision; witness strings are **not** blindly trusted.
- For cascades, the verifier reconstructs the frequency-gap polynomial, threshold, and rational dyadic cover. A budget exhaustion may yield `unknown`, which **must not be treated as a pass**.
- Input binary32 conversion is explicit; raw decimal text is parsed to binary64 first.
- Certificates cover the modeled constant-coefficient filter, **not** finite-word-length processor overflow, all realtime states, or physical safety.

[Canonical schema and API specification](API.md) · [Mathematical derivation](../research/README.md)

## Partitioned 1–64 section (`dexted-dsp/cascade-partitioned/v1`) and frequency-mask (`dexted-dsp/mask/v1`) schemas

- `dexted-dsp/cascade-partitioned/v1` certifies 1–64 SOS sections over a shared dyadic cover of `[-1, 1]` using per-section degree-2 Bernstein upper/lower bounds (`verify_partitioned_cascade`, native `dexted_dsp_verify_partitioned_cover_*`).
- `dexted-dsp/mask/v1` certifies piecewise frequency-response masks (`BandSpec`: strict `> min_gain` and `< max_gain` over `[low_hz, high_hz]`), using dyadic quadratic-Bernstein covers with an exact interval Sturm fallback for tight 1–32 section bands. Its independent consumer (`verify_mask_certificate`) recomputes outward rational Taylor cosine enclosures from `(low_hz, high_hz, sample_rate_hz)` so a certificate cannot narrow a band inward.

## Phase-delay (`dexted-dsp/phase-delay/v1`) and state-space WCPG (`dexted-dsp/wcpg/v1`) schemas

- `dexted-dsp/phase-delay/v1` certifies strict (`|z_i| < 1`, $b_0 \neq 0$) or weak (`|z_i| <= 1`, $b_0 \neq 0$) minimum-phase numerators together with piecewise group-delay bounds (`min_group_delay_samples`, `max_group_delay_samples`, and `max_group_delay_ripple_samples`) for 1–64 sections via the exact affine-over-quadratic reduction ([phase-delay.md](../research/proofs/phase-delay.md)), rechecked by `verify_phase_delay_certificate`.
- `dexted-dsp/deployment/v1` binds canonical header bytes and independently replayed transfer and scalar DF1 bounds witnesses to [trusted deployment policy](cmsis-deployment.md).
- `dexted-dsp/wcpg/v1` certifies multi-topology (`df1`, `df2`, `df2t`) fixed-point (`q15`, `q31`) Worst-Case Peak Gain bounds across all internal states, pre-shift accumulators, and stage outputs under coupled quantization-error feedback ([wcpg.md](../research/proofs/wcpg.md)), rechecked independently via explicit state-space difference equations by `verify_wcpg_certificate`.

## FDN (`dexted-dsp/fdn/v1`), time-varying SVF (`dexted-dsp/tv-svf/v1`), and Rational SOS (`dexted-dsp/rational-sos/v1`) schemas

- `dexted-dsp/fdn/v1` certifies delay-independent BIBO stability of $N$-channel Feedback Delay Networks ($1 \le N \le 16$) via an exact rational `LDL*` Euclidean norm bound on the feedback matrix $U$ combined with independently verified per-channel absorption SOS proofs ([fdn-svf.md](../research/proofs/fdn-svf.md)), rechecked by `verify_fdn_certificate`.
- `dexted-dsp/tv-svf/v1` certifies time-varying stability of Cytomic/Zavalishin TPT State-Variable Filters via either exact $\mu$-step state-matrix product contraction (`mode="trajectory"`) or a 2D bivariate Bernstein common quadratic Lyapunov certificate over a continuous $(g, k)$ modulation rectangle (`mode="parameter_box"`), rechecked by `verify_tv_svf_certificate`.
- `dexted-dsp/rational-sos/v1` certifies whole-band positivity on $[-1, 1]$ via a single exact Markov–Lukács Chebyshev `LDL*` weighted Sum-of-Squares polynomial identity ([rational-sos.md](../research/proofs/rational-sos.md)), rechecked in monomial `Fraction` arithmetic by `verify_rational_sos_certificate`.

## Versioned inspection envelope

`dexted-dsp/inspection/v1` wraps an existing `biquad/v1` or `cascade/v1` certificate and binds final hex coefficients, precision, threshold and optional sample rate via SHA-256. New gain bound rational strings are rechecked at verification, never promoted from unknown. SHA-256 is not a digital signature. [Detailed contract](../product/inspection.md).


## Inspection v2

New `dexted-dsp/inspection/v2` envelopes carry a `peak_region` (biquads) and `region_bits`; the verifier redoes exact rational stationary-point isolation for the caller-supplied coefficients. Existing `dexted-dsp/inspection/v1` envelopes remain verifiable without an implied peak-location claim. `frequency_hz_approx` is explicitly **non-certified**. Neither an SHA-256 digest nor this exact model guarantees finite-precision runtime/device safety. [Proof derivation](../research/proofs/peak-localization.md).

## F04 legacy witness canonicality and coverage accounting

A v1 biquad certificate's integer witness decimal strings retain their
canonical wire form even under a caller's stricter CPython integer-string
digit setting. For finite binary64 inputs, a common coefficient denominator
is at most 2^1074 and the scaled coefficient magnitude is below 2^2098.
The quadratic magnitude is below 2^4200; the gain-gap coefficients below
2^6350; the vertex expression below 2^12704. A 16,384-bit witness cap is
therefore conservative. The encoder uses bounded base-10^9 chunks only
when ordinary conversion fails and never changes the interpreter setting.
The verifier compares every canonical field and scalar type, so integer
1/0 cannot substitute for a JSON boolean.

For a certified legacy SOS cover with L leaves, a complete binary
subdivision tree has exactly 2L-1 visited nodes and maximum depth equal
to the deepest leaf. Python and native Python consumers enforce these
identities before checking the exact positivity proof. The v1 cover
remains order-independent. The C ABI cover verifier's wire layout and
mathematical contract are unchanged. Malformed resource metadata is not
a valid certificate even when a supplied cover happens to be positive.
