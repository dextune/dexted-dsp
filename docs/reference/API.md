# API reference / integration contract

## Python

`Biquad(b=(b0,b1,b2), a=(1,a1,a2))`: immutable, finite binary64 values, a0 exactly one.
`Biquad.from_coefficients(values, precision="float32"|"float64")`: five coefficients;
explicit round-to-binary32 conversion when requested; overflow is an error.
`from_sos(rows, precision=...)`: six-column SciPy layout; a0 must be one.

`certify(biquad, max_gain=1.0) -> BiquadCertificate` returns `status`, `certified`,
`denominator_stable`, the threshold, exact integer sign witnesses and `as_dict()`.
The actual H-infinity maximum, critical frequency and headroom margin are NOT returned.
All comparisons are strict. Input errors raise `ValueError` (wrong object type: `TypeError`).

`certify_cascade(sections, max_gain=1.0, max_depth=48, max_nodes=20000) -> dict`:
status is `certified`, `condition_failed`, `unknown`, or `denominator_not_schur`.
The producer accepts up to 64 sections with depth up to 128 and at most 100,000 nodes.
The v1 consumer independently verifies at most 32 sections. For 33–64 sections,
use `check_filter(sections, engine="auto")` or `check_partitioned_sos` for a verifiable result.
`condition_failed` identifies an exact nonpositive value of the strict-gain gap.
`unknown` is a resource-limited lack of proof. Neither is a general instability claim.

`verify_biquad(report, expected_biquad, max_gain=1.0) -> bool` independently redoes the
exact-rational decision. It checks input/threshold binding; informative integer witness
strings are not used as a trust anchor.
`verify_cascade(report, expected_sections, max_gain=1.0) -> bool` rebuilds and verifies
the dyadic cover with rational arithmetic. Only a claimed PASS can be verified.
The proof's fixed-LTI scope is part of the checked metadata.

### Prepared and hybrid SOS verification

The opt-in `cascade/v2` engine adds a factor bound, normalized Bernstein cover and
bounded exact Sturm fallback. It retains the original section stability and
strict-gain requirements. An exact equality or tangency is a rejection.

```python
from dexted_dsp import (Biquad, prepare_cascade, check_hybrid_sos,
                       certify_hybrid_cascade, verify_hybrid_rejection)

rows = [Biquad.from_coefficients([.25, 0, 0, -.5, 0], precision='float64')]
prepared = prepare_cascade(rows, precision='float64')
decision = check_hybrid_sos(prepared, max_gain=1.0)
assert decision.verified
updated = prepared.with_section(0, rows[0])
```

`PreparedCascade` is immutable and binds precision, coefficient order and exact
represented bits. Threshold changes reuse products; `with_section` builds a new
object and shares unaffected product-tree nodes. O(log m) updated nodes does not
mean O(log m) arithmetic cost. Preparation is reported separately in benchmarks.

`certify_hybrid_cascade(..., max_depth=12, max_nodes=255,
max_sturm_steps=100000, max_integer_bits=262144)` returns a v2 proof.
`verify_hybrid_cascade(proof, expected_sections, gamma, precision=...)` verifies
only PASS. `verify_hybrid_rejection(...)` independently checks a rejection
witness; **a verified rejection is not a successful gain check**. Resource
exhaustion returns UNKNOWN and both acceptance paths remain false.

`check_biquad`, `check_sos` and `check_hybrid_sos` return a typed `CheckResult`.
Use `.verified` explicitly; implicit truth conversion raises `TypeError`.
They serialize and reparse successful proof bytes before independent checking.
Their `deployment_allowed` property remains false because mathematical approval
alone does not certify physical runtime behavior.

### Input semantics

Decimal source literals are first converted to binary64 by Python/JSON parsing.
That resulting value is certified exactly. `precision="float32"` explicitly rounds
it again before certification. Tiny nonzero values may become zero during that
requested deployment conversion. Signed zero has the same mathematical value, but
hex bindings retain its sign to detect serialization changes.
The threshold stays binary64, even for binary32 coefficients.
No automatic gain correction, normalization or double-to-float32 conversion is hidden.

For PyTorch or FLAMO, export the final constant coefficients and construct `Biquad`
objects yourself. No autograd/graph adapter is shipped. For SciPy, `coerce_sos` and
`from_sos` require no SciPy import. The CLI accepts canonical Dexted JSON, raw SciPy
SOS JSON, AutoEq / Room EQ Wizard `.txt`, and CamillaDSP `.yml`/`.yaml` (`[camilladsp]`).

### High-level DSP verification, masks, scaling and fixed-point analysis

- `check_filter(source, max_gain=1.0, *, precision='float64', sample_rate_hz=None, engine='auto') -> CheckResult`:
  verifies 1–64 sections (`cascade/v1` up to 32, `cascade-partitioned/v1` up to 64) and populates
  `CheckResult.diagnostic` (`DiagnosticWitness` with Hz and dB values) on gain rejections.
- `BandSpec`, `certify_mask`, `check_mask`, `verify_mask_certificate` (`dexted-dsp/mask/v1`):
  certify piecewise passband floors (`> min_gain`) and passband/stopband ceilings (`< max_gain`)
  over `[low_hz, high_hz]` using certified outward rational Taylor cosine enclosures.
- `pair_and_scale_sos`, `balance_cascade_gains`, `analyze_fixed_point`:
  Jackson/Oppenheim pole-zero proximity pairing, inter-stage $L_\infty$ gain scaling, and exact
  rational Åström/Jury Parseval $L_2$ Q15/Q31 quantization noise, guard-bit, and limit-cycle analysis.

### Scalar CMSIS-DSP deployment in 0.7.0

| Operation | Consumer decision |
| --- | --- |
| `export_cmsis_c_header(sections, fmt=..., deployment_policy=..., expected_coefficients_sha256=...)` | For hardware-safe Q15/Q31, require `deployment_approved` before passing on `deployment_bundle`. |
| `verify_cmsis_deployment(payload, expected_policy, ...)` | Require `deployment_approved` and use the returned `header` bytes. Supply `header=` to compare an existing file. |
| `measure_cmsis_quality(payload, policy, reference, ...)` | `quality_passed` is true or false with limits and null without limits. This is a sampled measurement. |

Specify `fmt="q15"` explicitly for a Q15 policy. The Python exporter defaults
to Q31. A whole-band transfer certificate alone provides no authorization for
fixed-point firmware. The [runnable Python example](python-api.md#verify-a-q31-candidate-in-python)
and [deployment contract](cmsis-deployment.md) cover trusted inputs, stage
order, postShift and runtime restrictions.

## CLI

The commands below use placeholder input paths. For included presets and their expected results, see the [CLI examples](cli.md).

```bash
dexted-dsp check input.json --output proof.json
dexted-dsp check cascade.json --max-depth 48 --max-nodes 20000
dexted-dsp check cascade.json --engine hybrid --output hybrid-proof.json
dexted-dsp check cascade.json --engine hybrid --isolated --timeout 5
dexted-dsp verify input.json proof.json
```

Both legacy and hybrid `check` commands independently check the serialized PASS
before returning zero. A consumer rejection produces a non-certified error report.
Binary coefficient release and bundle rechecking use the separate
[`artifact-check` / `artifact-verify` contract](artifact.md).

`--output` rejects the input path and existing hard-link/symlink aliases. Filter
requests are limited to 128 KiB; certificate JSON is limited to 4 MiB. Reads stop
at the byte bound. Duplicate keys, nonfinite values and excessive JSON nesting or
numeric tokens are rejected. Every command uses one immutable parsed snapshot.
No file is executed, compiled or sent over the network by the CLI.
Exit 0: certified/verified; 1: not certified/invalid certificate;
2: malformed input/error; 3: unknown. Shell/CI must accept ONLY zero.

## C++

`dexted_dsp::certify_biquad_f32(const float*, double gamma) -> int`
is a header API for binary32 coefficients, gamma binary64.
Returns 1 (both conditions hold), 0 (one or both conditions fail), -1 (invalid input).
It does not provide a detailed failure classification or proof metadata.
The C++ header may throw allocation exceptions. Do not compile with fast-math,
which can invalidate finite-value checks.

`dexted_dsp_biquad_f32`, `dexted_dsp_batch_f32` are the C ABI; they catch internal exceptions
and return/store -2. Batch callers own adequately sized buffers. Check errors explicitly;
**never convert the raw int to bool** because negative error codes are truthy in C/C++.

Corresponding `_f64` biquad, batch and cascade functions preserve exact binary64
coefficients. Both ABIs retain a binary64 threshold. Additive
`dexted_dsp_cascade_proof_f32/f64` exports a bounded dyadic cover, with versioned
metadata and `-4` for insufficient output capacity. It never exports a partial
cover as complete. `dexted_dsp_verify_cascade_cover_f32/f64` checks that cover with
an independently implemented rational consumer. See the [complete native
contract](cpp-api.md) for buffer ownership, return codes and resource limits.

### CMake consumer

```bash
cmake --install build --prefix "$PWD/local-install"
```

```cmake
find_package(DextedDSP CONFIG REQUIRED)
add_executable(my_check main.cpp)
target_link_libraries(my_check PRIVATE DextedDSP::dexted_dsp)
```

Pass `-DCMAKE_PREFIX_PATH=/path/to/local-install` when configuring the consumer.
Zero external headers or third-party C++ packages are required.

### Optional Python native loading

```python
from pathlib import Path
from dexted_dsp import Biquad
from dexted_dsp.native import NativeBiquad
engine = NativeBiquad(Path("build/libdexted_dsp.so").resolve())  # Linux example
f = Biquad.from_coefficients([.25, 0, 0, -.5, 0], precision="float32")
assert engine.certify(f, 1.0)
```

Library filename differs on macOS/Windows and multi-configuration generators.
The loader requires an explicit existing absolute trusted path and never downloads
binaries. It refuses coefficients that would require implicit float32 conversion.

`NativeCascade(path, precision='float32'|'float64').certify_bytes(...)` exports
canonical v1 JSON. Parse the bytes with `parse_certificate_json` and pass the
result plus original inputs and threshold to `NativeCascadeVerifier.verify`.
The Python Fraction `verify_cascade` also accepts these portable proofs. The
producer's `check(...)` string alone is not an independently verified proof.

## Resource and safety boundaries

Arbitrary-precision code can allocate significant memory for adversarial values.
Certificate checks are not a hardened network sandbox. No sound is played and no
hardware is controlled. `CERTIFIED` applies only to the documented mathematical model.

`run_isolated(request_bytes, limits=WorkerLimits(...))` supervises parsing,
production, serialization and verification in a fresh subprocess. The default
deadline is five seconds and the default Linux address-space cap is 256 MiB.
The parent accepts a result only after successful worker exit before the
deadline; timeout/crash cleanup and later-request recovery are exercised.

Linux `RLIMIT_AS` limits address space, **not RSS**. A requested hard RSS quota
returns `unsupported`. On other platforms explicitly setting
`address_space_bytes=None` selects wall-deadline-only supervision. This is not
a filesystem/network sandbox, and the end-to-end 24/72-hour soak gate remains
open. Worker policy belongs to the caller and cannot be overridden by input JSON.

## High-level inspection and peak intervals (unreleased)

See [the detailed inspection contract](../product/inspection.md). New functions `inspect_biquad`, `inspect_sos`, `inspect_cascade`, `verify_inspection`, `bound_peak_gain`, `bound_sos_peak_gain` preserve existing `certify`/`verify_biquad`/v1 semantics. `GainBounds.lower_ratio` and `.upper_ratio` are proven rational enclosures; `frequency_region_hz` is currently null. New `dexted-dsp inspect ... --report report.md` and `demo hidden-peak` commands are available in source. Native `dexted_dsp_cascade_f32/f64` remain predicate-only; the separate `cascade_proof` ABI exports proofs.

## Compact certificate transport

For optional bounded binary transport of existing v1/v2 SOS proofs, see
[compact certificate transport](compact.md). It preserves the original JSON
bytes and still requires independent verification against caller inputs.
Compression and a matching digest alone do not approve a filter.

## Experimental matrix certificates

`dexted_dsp.experimental` contains exact represented real/complex matrix support
enclosures for dimensions 1-4, matrix-polynomial norm bounds and fixed zero-input
transient bounds, with separate independent certificate consumers. The current
symbol bound is a conservative radial triangle bound; no competitiveness claim
over direct powers, verified SVD or Lyapunov analysis is established.

The supported theorem is Crouzeix-Palencia's complete bound with a rational upper
enclosure of `1 + sqrt(2)`. The proposed constant 2 remains disabled pending its
independent theorem/formal-artifact review. See [proof and scope](../research/proofs/matrix-enclosure.md).


## Source inspection/v2 — rigorous cosine peak region

`localize_peak(Biquad, isolation_bits=24, fs=None) -> PeakRegion | None` returns **closed rational `cos(ω)` intervals** including *every* ideal global maximizer for a strictly stable real biquad. `PeakRegion.frequency_hz_approx` is for visual orientation only; use `cos_to_hz_enclosure(cos_lo, cos_hi, sample_rate_hz)` (or native `dexted_dsp_cos_to_hz_enclosure` / `dexted_dsp_biquad_peak_hz_f32/f64`) for certified outward rational Hz enclosures. `inspect_biquad(..., region_bits=24)` adds the `peak_region` proof field to `dexted-dsp/inspection/v2`; `verify_inspection` recomputes it and continues to verify old `inspection/v1` reports. The CLI accepts `--region-bits` and optional JSON `sample_rate_hz`. Details: [mathematical derivation](../research/proofs/peak-localization.md) and [API guide](../product/inspection.md).

## Phase/delay, state-space WCPG, FDN, TV-SVF, and Rational SOS

- `check_minimum_phase`, `certify_phase_delay`, `check_phase_delay`, `verify_phase_delay_certificate` (`dexted-dsp/phase-delay/v1`): numerator Schur minimum-phase (`strict`/`weak`) and additive per-section affine-over-quadratic group-delay certification with C++20 native parity (`phase_delay.hpp`).
- `certify_wcpg`, `check_wcpg`, `verify_wcpg_certificate`, `synthesize_fixed_point_witness` (`dexted-dsp/wcpg/v1`): multi-topology (`df1`/`df2`/`df2t`) fixed-point state-space WCPG non-overflow + rounding-error certificates, bit-true `Q15`/`Q31` overflow/deadband witnesses, and optional `verify_wcpg=True` gate in `export_cmsis_c_header`.
- `certify_fdn`, `check_fdn`, `verify_fdn_certificate` (`dexted-dsp/fdn/v1`): exact rational `LDL^T` small-gain certification for $N \times N$ Feedback Delay Networks ($N \in [1, 16]$).
- `certify_tv_svf_trajectory`, `check_tv_svf_trajectory`, `certify_tv_svf_box`, `check_tv_svf_box`, `verify_tv_svf_certificate` (`dexted-dsp/tv-svf/v1`): multi-step trajectory contraction and common-Lyapunov 2D quadtree Bernstein parameter-box stability certificates for time-varying TPT-SVF filters.
- `certify_rational_sos`, `check_rational_sos`, `verify_rational_sos_certificate` (`dexted-dsp/rational-sos/v1`): zero-dependency Chebyshev `LDL^T` Markov–Lukács Rational Sum-of-Squares positivity certificates.
