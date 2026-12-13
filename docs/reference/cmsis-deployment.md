# Scalar CMSIS-DSP deployment

Dexted DSP applies hardware-safe verification by default for Q15 and Q31 Direct Form I exports. The two supported profiles pin the scalar, non-unrolled upstream CMSIS-DSP v1.16.2 kernels at commit `d5717e454fec0337bef114a21f1d2d01d74f2701`. They use 64-bit sequential MACs and arithmetic right shift. Q15 uses a padded six-tap storage row and a signed 32-bit conversion before saturation. Q31 uses five stored taps and narrows the shifted accumulator to signed 32 bits. The output must fit the register in both profiles. The Q15/Q31 allowed `postShift` ranges are 0–15 and 0–30 respectively.

## Fixed Q31 and vector kernels

The [0.7.0 board example](../../examples/cmsis-realtime/cmsis-realtime.md#optimize-scalar-q31)
uses the same approved Q31 taps, postShift and persistent state while exposing
the immutable parameters to the compiler. Compiler loop unrolling is distinct
from selecting the `ARM_MATH_LOOPUNROLL` implementation in CMSIS-DSP.

Check the kernel translation unit as well as the caller. A scalar certificate
does not cover the intrinsic MVE implementation. For the single-tap test with
raw `b0 = 536870913`, input `-4`, postShift 0 and zero history, the scalar
output is `-2`. The upstream MVE implementation produced `-1`. The
[firmware audit](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) records the instruction
checks and per-block differences. The optional vector input check keeps
the scalar recurrence.

## Policy, export, and replay

Create the policy from the downstream firmware's requirements. Keep and supply that policy independently when checking a candidate generation.

```python
from fractions import Fraction
from pathlib import Path
from dexted_dsp import CmsisDeploymentPolicy

policy = CmsisDeploymentPolicy(
    "cmsis-v1.16.2-df1-q15-scalar",
    sample_rate_hz=48000,
    max_gain=1.0,
    max_input=Fraction(1, 2),
    symbol="main_eq",
)
Path("policy.json").write_bytes(policy.to_bytes())
```

This Q15 template assumes a local `preset.json` and a reviewed digest in
`EXPECTED_COEFFICIENTS_SHA256`. For a complete example with a supplied preset,
policy and digest, use the [Q31 walkthrough](cli.md#deploy-scalar-q31-and-check-quality).

```bash
set -eu
dexted-dsp export-cmsis preset.json --policy policy.json \
  --expected-coefficients-sha256 "$EXPECTED_COEFFICIENTS_SHA256" --manifest main_eq.deployment.json
dexted-dsp verify-deployment main_eq.deployment.json --policy policy.json \
  --expected-coefficients-sha256 "$EXPECTED_COEFFICIENTS_SHA256" --output main_eq.h
dexted-dsp verify-deployment main_eq.deployment.json --policy policy.json \
  --expected-coefficients-sha256 "$EXPECTED_COEFFICIENTS_SHA256" --header main_eq.h
```

Supply `--policy` to fix the format, symbol, gain, sample rate, input cap, optional pinned shift, and optional tighter accumulator limit for the export. With individual arguments instead, `--wcpg-max-input` accepts exact decimal or rational text. The Python API accepts a `CmsisDeploymentPolicy` via `deployment_policy` and returns its serialized candidate in `deployment_bundle`. Pass those bytes and a trusted policy to `verify_cmsis_deployment`, and use the header bytes returned by that consumer.

Supply the expected represented-coefficient SHA-256 from the independently reviewed firmware configuration. An otherwise valid candidate with different coefficients is refused. Python callers can pass `expected_coefficients_sha256` to `verify_cmsis_deployment`. The format and existing transport stay compatible with 0.5.0. The [firmware workflow](../../examples/cmsis-scalar-release/cmsis-scalar-release.md) illustrates the digest and linked ELF receipt.

`export-cmsis` skips descriptive peak scans unless `--diagnostics` is selected. Python callers can pass `diagnostics=False`. Given the same represented coefficients, this option leaves the strict bundle and verdict invariant. Preparation options such as stage reordering and preamp calculation have their own costs and can change the represented coefficients.

The accepted integer input interval comes directly from the independent cap. If `F` is the profile's fractional width, the magnitude limit is `floor(max_input * 2**F)`, intersected with the signed format interval. `allow_int_min=False` excludes the negative endpoint at full scale. A producer cannot substitute a smaller certified input interval. A lower cap becomes effective when the downstream caller changes its policy and checks the new generation.

The scaler rounds prospective coefficients to nearest with ties to even. The kernel's per-sample quantizer truncates by arithmetic shift. With no pinned Q31 shift, the exporter can retry up to four larger shifts after an accumulator-bound refusal. Each candidate is requantized and independently checked against the same transfer and input policies.

A successful manifest publication stages, flushes, rereads, and verifies one complete file before same-directory atomic replacement. The header, represented coefficients, proofs, and policy bindings are all in that file. A failed check preserves the previous generation. The verifier compares every header byte with the canonical encoding of the checked inputs. The header is extracted in a separate command, and consumers can replay the bundle with their detached header before compilation. Filesystem durability of the directory entry after power loss depends on the host filesystem.

## Order, identity and compatibility

An explicit sample rate or gain limit in canonical JSON must agree with an external policy. With no external policy, export and check inherit the request's gain limit and allow an explicitly tighter limit. A conflict returns exit 2 before replacing any output. The Action accepts a `mask-file` for `check-mask` or `check-phase-delay`, and `minimum-phase` for the latter. An unrecognized mode fails.

Use `--stage-order input` or `--no-optimize-stages` to preserve tap order. A pinned `--expected-coefficients-sha256` enforces that order and rejects any mismatch before publication. If a prior build used peak sorting, supply the previously reviewed ordered rows and shift. Never learn the expected digest from the candidate being checked.

The default for multi-stage scalar Q31 first tests the input order. If its hardware bound is inconclusive, it may try ascending pole radius and the existing peak optimizer. `--stage-order radius` and `--stage-order peak` select explicit strategies. An explicit preamp or gain balancing request, Q15 and transfer-only exports retain peak sorting in auto mode. Use `stage_strategy` and `expected_coefficients_sha256` in Python. Multi-stage Q31 deployment now defaults to skipping descriptive peak scans in Python. Pass `diagnostics=True` to request them.

0.7 accepts historical scalar bundles. Upgrade the Python consumer before producing new bundles. The [simple-pole witness and paired Bernstein method](../research/proofs/cmsis-modal.md) require the new Python consumer. The standalone C++ partitioned verifier accepts the original product method. The header ABI and pinned kernel are unchanged.

## Quality measurement

`measure_cmsis_quality(payload, policy, reference, ...)` rechecks the deployment and compares it with supplied reference sections. The [CLI example](../../examples/cmsis-realtime/cmsis-realtime.md) uses a separately pinned digest and the original preset with preamp applied. Keep the reference source under independent control. The response includes any gain changes made while preparing the filter.

- The default response scan uses 8,192 logarithmic points from 20 Hz to the smaller of 20 kHz and Nyquist. An unmatched exact zero returns a null dB difference and fails a requested response limit. These samples carry no whole-band guarantee.
- The default stimulus sums 64, 251, 997 and 5,003 Hz tones below Nyquist at a combined 96% of the integer input cap. It runs for one second followed by one second of zeros. `--samples` sets the length of each phase. The float64 reference gets exactly the same quantized input.
- SNR compares signal energy with error energy during the active phase. AC SNR removes each mean first. Null SNR has explicit zero-signal and zero-error flags. Silent-tail RMS, peak and signed mean use the last quarter of the zero phase. A zero residual is encoded as null dBFS and zero LSB.
- A nonzero state repeated during the final 256 zero samples (or fewer for a short phase) witnesses a cycle. Period one includes a constant bias. A null period leaves longer cycles and other inputs unresolved.
- `--max-response-error-db`, `--min-snr-db` and `--max-silence-dbfs` apply to measured response, full SNR and silent-tail RMS respectively. Exit 1 indicates a failed requested limit. With no thresholds, `quality_passed` is null. These limits never grant a deployment approval.

The separate `fixed-point-audit` estimates noise on the supplied coefficients. Use the represented sections for deployed comparisons. The periodic-state bound sums all error paths using less than one LSB per arithmetic shift or at most half an LSB for nearest rounding. It does not bound the transient immediately after the input stops.

## Arithmetic and runtime contract

The verifier checks strict Schur stability and the full-band strict gain cap using the existing V1/partitioned transfer proof consumer. The scalar DF1 bounds witness supplies scaled Schur pole disks and a bounded impulse prefix length. The independent consumer recomputes exact rational paths from the external input and every stage's quantization error to every stage output and every MAC prefix. Its pole-disk tail follows from the two geometric factors of the denominator, including coincident poles. The exact unbounded floor contributes less than one register LSB of error per stage and per sample. Fit of every checked unbounded output and partial sum gives equality with the modeled finite-width kernel by induction from zero state.

The [C integration example](../guides/DSP_INTEGRATION.md#scalar-q31-firmware) shows the block interface. The canonical C header exposes a `<symbol>_deployment` object and allocation-free `<symbol>_reset` and `<symbol>_process` functions. Reset the object before processing, keep its address and coefficient storage fixed, use identical or disjoint buffers, and serialize calls to each instance. A rejected block leaves state and output untouched. The firmware build must link the pinned scalar translation units under the same profile. Header preprocessor guards catch conflicting configuration in the including translation unit. The bundle records a whole-band transfer cap. Frequency-specific masks and phase or delay contracts use their own certificate workflows.

| Exit | Outcome |
| --- | --- |
| 0 | Requested verification passed. For deployment, require `deployment_approved=true`. |
| 1 | Transfer or hardware condition refused. The `decision` field distinguishes a witnessed or exact violation from `bound_inconclusive` and `transfer_not_proved`. A hardware witness includes the first fault and its input prefix when an exact probe finds one. |
| 2 | Invalid input, profile, invocation, proof, or bound artifact. |
| 3 | Insufficient proof resources. Preserve the last approved generation. |

For transfer-only Q15/Q31 workflows, explicitly select `--verification-level transfer_only` or `verification_level="transfer_only"`. Floating-point formats continue to produce transfer certificates. Read `_DEPLOYMENT_APPROVED` or the detached consumer's verdict for a fixed-point release. The legacy `_VERIFIED` macro can mean transfer verification alone.

## Evidence boundary

The host C harness, [Cortex-M QEMU harness](../../dev/tools/validation/verify_cortex_m_cmsis.py), and scalar corpus check different obligations. Vendor C parity is evaluated inside the defined safe arithmetic domain. The integer reference detects the first out-of-range MAC, narrowing, or register operation for refused traces. DSP-extension and Helium kernels require separate profiles. Limit cycles, board timing, DMA, power, and physical qualification have separate evidence requirements.
