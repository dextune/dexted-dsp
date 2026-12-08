# Adversarial engineering plan: achieving >= 9.5 / 10 production DSP library quality

Baseline reviewed 2026-12-08 at commit `50f4ed4aff7e125f7b60758d0f3cf967e4685f99` (`0.4.0`, cold adversarial score: **7.4 / 10**; previous review: 6.8 / 10).
Target releases: **`0.5.0` -> `0.6.0` -> `0.9.0` -> `1.0.0`**. Mandatory final exit threshold: **cold adversarial score >= 9.5 / 10**, all mandatory safety gates closed, no unresolved critical correctness findings, and no unsupported public claims.

**Status: proposed, not executed.** This plan is an implementation specification, not a certification result or a statement that the target algorithms already work. The baseline is a source/commit inspection; it does not establish an independent build, CI pass, physical Arm replay, or external reproduction. Performance targets, new schema names and score targets below are acceptance criteria to be validated, not measured results. Keep the earlier [9.3 engineering roadmap](ROADMAP_TO_93_LIBRARY.md), [adoption plan](ADOPTION_READINESS_PLAN.md) and [mathematics-first program](MATHEMATICS_FIRST_RESEARCH_PROGRAM.md) as historical and complementary records; do not rewrite their evidence.

## 1. Cold adversarial baseline audit (why 0.4.0 scored 7.4 / 10)

The reviewed changes add Arm truncation defaults, 64-bit accumulator limits, a conservative partial-MAC bound, an integer MAC demonstration, an official CMSIS-DSP v1.16.2 C-kernel replay harness, a tiered Python API, and an executable Lean Rational-SOS soundness theorem. These are substantial improvements over the preceding revision. They do not close all deployment, formal-equivalence, performance or independent-evidence gaps.

| Dimension (equal weight, 12.5% each) | Previous review | 0.4.0 | Concrete remaining gap | 1.0.0 target |
| --- | ---: | ---: | --- | ---: |
| Mathematical rigor | 8.2 | 8.8 | Rational-domain checker theorem exists; general Bernstein reconstruction, real-domain strictness, fixed-point induction and deployed-parser correspondence remain open. | 9.8 |
| Technical originality | 6.9 | 6.9 | Useful integration of classical methods, but no demonstrated novel competitive WCPG or Crouzeix engine. | 9.5 |
| Software architecture | 8.1 | 8.6 | Separate core/advanced API; hardware policy, proof transport and deployment verdict still need explicit boundaries. | 9.5 |
| Verification and tests | 7.5 | 8.4 | Official C harness and more regressions; adversarial coverage, independent oracles and reproducible current-revision CI evidence need strengthening. | 9.8 |
| Competitive advantage | 6.2 | 6.2 | Historical FLINT rational Sturm decision comparison is 0.227x median case speed ratio under different proof-transport contracts. | 9.3 |
| Hardware safety | 5.8 | 7.4 | WCPG opt-in, overridable hardware limits, incomplete binding of input/state assumptions, scalar-versus-SIMD semantics and witness-model gaps. | 9.8 |
| Product readiness | 6.5 | 7.7 | OIDC publication workflow exists; actual release availability, reproducibility, fail-closed defaults and migration need confirmation. | 9.5 |
| External validation and ecosystem | 5.2 | 5.2 | No demonstrated independent target-device reproduction or independent adoption in this review. | 8.8 |
| **Equal-weight total** | **6.8** | **7.4** | **All hard gates apply independently of the numerical score.** | **9.5** |

### 1.1 Blocking findings and source anchors

| ID | Severity | Finding at the baseline | Required closure |
| --- | --- | --- | --- |
| HW-01 | P0 | `src/python/dexted_dsp/io/cmsis.py` defaults `verify_wcpg=False`; `action.yml` also defaults the WCPG flag to false. A fixed-point export can report `verified=True` for a transfer-only contract. | A distinct strict deployment policy must be the default for Q15/Q31 firmware export; a transfer-only artifact must never carry a hardware approval. |
| HW-02 | P0 | `wcpg_quantization` and `wcpg_accumulator_guard_bits` can be overridden; a requested guard width can exceed the physical kernel's width. | Reject unsupported or weaker physical settings before any solver call; separate abstract arithmetic experiments from concrete target approvals. |
| HW-03 | P0 | The coefficient digest includes format, shift and coefficient bytes, but the header does not bind the exact input amplitude, initial-state contract, target implementation and complete checked policy. | Bind the externally supplied policy, represented coefficient image, target profile, proofs and final header bytes in a portable deployment manifest; verify all before build staging. |
| HW-04 | P0 | `wcpg.py` and the showcase simulator use unbounded integer MACs; an output clamp alone cannot reproduce Q31 accumulator wrap or narrowing. `certify_wcpg` records grid alignment as a diagnostic rather than a mandatory hardware input contract. | Implement profile-specific integer execution and exact coefficient decoding; prove every accumulator/output boundary and replay concrete failure witnesses. |
| HW-05 | P0 | The partial-sum triangle bound in `cmsis.py` is applied after the WCPG consumer. It is useful but does not have a portable independently verified hardware certificate. | Move the partial-MAC proof obligation into a versioned producer/consumer contract. Distinguish a failed sufficient bound from a proved overflow witness. |
| FM-01 | P1 | `verifyRationalSos_sound` establishes positivity for rational points; `verifyDyadicCover` checks tiling and positivity without reconstructing the target polynomial's Bernstein coefficients. | Prove complete checker-to-specification soundness with strict real-domain margins and bind the parsed input. |
| FM-02 | P1 | The baseline CI defines official-CMSIS replay but no mandatory Lean build job. WCPG, FDN and TV-SVF proofs are not formalized end-to-end. | Add Lean build, axiom audit, golden vectors, tamper tests and traceable equivalence obligations in CI. |
| BEN-01 | P1 | The official C harness uses a small set of designed filters and deterministic 4,096-sample signals. Q31 headline SNR comparison uses transfer-only export and endpoint counts do not detect wraparound. | Separate measurement claims from proof claims; use integer oracle, stage instrumentation, strong DSP baselines, diverse held-out inputs and raw evidence. |
| BEN-02 | P1 | Q15-to-Q31 noise comparisons change precision and historical FLINT/SymPy comparisons use differing work contracts. | Compare same precision, coefficients/specification, input, oracle, execution limits and required proof outputs; disclose all alternative contracts. |
| RES-01 | P1 | Crouzeix is a research reference, not a validated production algorithm; the existing exact WCPG tail can be conservative or costly near repeated and clustered poles. | Develop and independently check candidate block/state-space bounds; retain a safe fallback; demonstrate useful superiority before promotion. |
| PROD-01 | P1 | Release workflow is present but latest push-run status and release availability were not established by the review. | Require current-source CI, installed consumer checks, immutable tagged artifacts and explicit maintainer publication authorization. |

Pinned baseline: [reviewed commit](https://github.com/dextune/dexted-dsp/commit/50f4ed4aff7e125f7b60758d0f3cf967e4685f99). Relevant existing contracts: [repository rules](../../AGENTS.md), [mathematics](../research/MATHEMATICS.md), [WCPG derivation](../research/proofs/wcpg.md), [Lean kernel](../research/proofs/lean4-kernel.md), [competitive protocols](../../benchmarks/competitive/README.md), [validation index](../../validation/README.md).

## 2. Non-negotiable engineering invariants

1. Preserve strict Schur stability for every section, even under exact pole-zero cancellation, and strict whole-band gain inequalities. Never silently round coefficients in core verification primitives. All deployment decisions apply to the actual represented coefficient image.
2. Separate mathematical transfer properties, zero-state BIBO bounds, bounded-input finite-word non-overflow, finite-trace replay and regulatory certification. An H-infinity ceiling alone does not guarantee sample-wise clipping freedom. A replay is evidence for its tested inputs, not a universal theorem.
3. Every positive deployment decision must pass an independently implemented serialized-proof consumer against an independently supplied expected policy. Never trust a producer's boolean, a header macro, or a certificate-supplied policy as authority.
4. Resource exhaustion, unrecognized target, malformed data, invalid proof, an unsupported execution mode, or an unresolved sufficient condition must never approve deployment. Preserve the last verified artifact on any non-approval. No relaxed tolerance or hidden fallback may convert UNKNOWN into PASS.
5. Keep Python 3.10+ and standard C++20 runtime dependencies at zero; optional external oracles, Lean/Mathlib, target compilers and benchmark packages are development dependencies. Preserve documented C ABI and existing imports unless a versioned migration is explicitly documented.
6. Record a prospective benchmark protocol, fixed fixture hashes, failures, timeouts, resource limits, complete timings, and the code/target revisions before making speed, safety or scientific claims. Never manufacture external data or successful runs.
7. Keep English documentation, comments and commit messages; use the existing directory layout and SemVer conventions. Do not publish to PyPI, create a release, or alter deployment infrastructure without the maintainer's authorization.

## 3. Execution phases and release gates

| Phase | Proposed milestone | Work | Completion criterion |
| --- | --- | --- | --- |
| **P0 / Phase 1** | 0.5.0 | Hardware profiles, strict deployment gate, certificate/manifest binding, exact scalar simulator and adversarial regressions. | HW-01 through HW-05 closed for explicitly supported scalar Q15/Q31 kernels; no unverified firmware approval; official C replay and independent policy-verifier tests pass. |
| **P1 / Phase 2** | 0.5.x | Lean modularization, real-domain soundness, Bernstein reconstruction, proof decoding, finite-word induction and Lean CI. | Core checker soundness and scalar deployment proof obligations are linked; any unformalized path remains explicitly scoped. |
| **P1 / Phase 3** | 0.6.0 | Adaptive Block WCPG, exact state-space contracts, Crouzeix/numerical-range research and hybrid certified bounds. | Independent checkers accept sound bounds; frozen held-out evidence demonstrates useful performance/tightness on a named workload. Failed candidates stay research-only. |
| **P1 / Phase 4** | 0.6.x | Exact arithmetic optimization, native parity, equal-contract FLINT/SymPy benchmarks. | Zero observed false approvals, no regression in resolved decisions, specified latency/RSS gates met, all competitor losses published. |
| **P1 / Phase 5** | 0.9.0 | Target-specific profiles, real Cortex-M replay, large mixed-provenance corpus, long-run and integration validation. | All advertised targets have matching execution evidence and explicit limits; holdouts and independent reproductions have receipts. |
| **P2 / Phase 6** | 1.0.0 | Stable contracts, packaging, release, independent review and adoption qualification. | All mandatory gates pass; cold adversarial review >= 9.5, reproducible versioned evidence, authorization before public release. |

Milestones are dependency-ordered, not calendar promises. Commit small reviewable changes with tests; do not bump versions on internal commits. If a proposed target proves infeasible, document the negative result and retain the earlier safe path rather than weakening a gate.

## 4. Phase 1 — Hardware safety hardening

### 4.1 Target-locked execution profiles (HW-01, HW-02)

Modify `src/python/dexted_dsp/io/cmsis.py`, `io/cli.py`, `action.yml` and public API documentation. Add `io/cmsis_profiles.py`, `certification/verify_cmsis.py` and profile-specific tests in `dev/tests/integration/`. File names in this roadmap are proposed relative to `src/python/dexted_dsp/` unless otherwise stated.

Start with exactly the pinned scalar implementation, not a generic label such as "Arm". Pin the upstream revision `d5717e454fec0337bef114a21f1d2d01d74f2701` (CMSIS-DSP v1.16.2, as used by the existing harness), entrypoint, build flags selecting the scalar path, coefficient layout, data/state widths, multiplication/accumulation order, output conversion, allowed postShift values, block-state semantics and endianness where relevant. Re-check those properties from upstream source and compile probes; do not infer MVE or fast-kernel behavior from scalar documentation.

| Profile ID (proposed) | Format / kernel | Numeric contract | Initial support |
| --- | --- | --- | --- |
| `cmsis-v1.16.2-df1-q15-scalar` | Q15 DF1, padded coefficient row | 16-bit data, 64-bit 34.30 accumulator, arithmetic truncation and Q15 saturation | Required at 0.5.0 |
| `cmsis-v1.16.2-df1-q31-scalar` | Q31 DF1 | 32-bit data, 64-bit 2.62 accumulator, truncation/narrowing; accumulator wrap is a failure | Required at 0.5.0 |
| `cmsis-v1.16.2-df1-q15-dsp` | Arm DSP-extension variant | Pin grouped MAC and shift/saturate operations from source; prove those exact operations | 0.6.x or later |
| Fast Q15/Q31, Q31 32x64, MVE/Helium | Distinct vendor kernels | Independent arithmetic profiles; no inherited scalar approval | Research until explicitly qualified |
| F32/F64 DF1/DF2T | Floating-point kernels | Separate ideal transfer certificate and finite floating-point model; FMA, subnormals, FTZ and compiler flags are material | Transfer-only until finite-word obligations are met |

Upstream references: [Q15 scalar/DSP/MVE source](https://github.com/ARM-software/CMSIS-DSP/blob/d5717e454fec0337bef114a21f1d2d01d74f2701/Source/FilteringFunctions/arm_biquad_cascade_df1_q15.c), [Q31 scalar/MVE source](https://github.com/ARM-software/CMSIS-DSP/blob/d5717e454fec0337bef114a21f1d2d01d74f2701/Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c).

```python
@dataclass(frozen=True)
class HardwareProfile:
    profile_id: str
    upstream_commit: str
    entrypoint: str
    coefficient_bits: int
    fractional_bits: int
    accumulator_bits: int
    accumulator_fractional_bits: int
    quantization: str
    output_overflow_mode: str
    mac_execution_order: tuple[int, ...]
    allowed_post_shifts: tuple[int, ...]
    build_contract: str
```

Use an internal immutable registry; do not accept user-defined physical widths under a registered profile ID. A stricter optional limit may be accepted only if it cannot loosen any profile rule. Reject round-to-nearest for a truncating scalar kernel; reject Q31 requested guard bits > 1 and Q15 requested guard bits > 33. For research on arbitrary arithmetic, use a separately named abstract model that cannot produce a target approval. Validate plain integer types (reject booleans), finite scalars, nonempty SOS, coefficient ranges and padding; reject values outside the actual supported postShift contract rather than saturating coefficients silently.

### 4.2 Strict deployment API, state machine and CLI

Keep `check_filter` and the existing transfer certificates usable for design analysis. Add an explicit deployment result; never silently reinterpret the old `verified` field as physical safety. Prefer a migration to `deployment_approved` with a deprecation path and clear compatibility semantics.

```python
class VerificationLevel(Enum):
    TRANSFER_ONLY = "transfer_only"
    HARDWARE_SAFE = "hardware_safe"
    HARDWARE_REPLAYED = "hardware_replayed"

@dataclass(frozen=True)
class DeploymentResult:
    transfer_verified: bool
    wcpg_verified: bool
    accumulator_verified: bool
    profile_verified: bool
    artifact_verified: bool
    deployment_approved: bool
    verification_level: VerificationLevel
    reason: str
```

The exact deployment predicate is a conjunction of supported profile, matching expected policy, represented coefficients, strict stability, required transfer/mask constraints, valid independent WCPG proof, independent accumulator/output-conversion proof, and artifact validation. Replay is a separate evidence dimension: never imply all hardware is certified because one trace ran. A hardware-safe model is conditional on its profile, input and state contract. Set the fixed-point export default to strict hardware safety; transfer-only is explicit and cannot generate a deployment approval macro or replace a deployment path. For floating formats, make the transfer-only scope explicit until a supported arithmetic proof exists.

Proposed CLI (new flags, not current commands):

```bash
dexted-dsp export-cmsis preset.json --fmt q31 \
  --hardware-profile cmsis-v1.16.2-df1-q31-scalar \
  --wcpg-max-input 0.5 --sample-rate 48000 \
  --output main_eq.h --manifest main_eq.deployment.json

dexted-dsp verify-deployment main_eq.deployment.json \
  --policy expected_policy.json --header main_eq.h
```

Update composite action inputs to expose the target profile, exact max input, verification level, and manifest output. A fixed-point action must not accept a string flag that downgrades strict deployment silently. Validate options before invoking the solver. The action summary must distinguish verified transfer, hardware model, replay and final deployment approval. A downstream build must consume a pinned approved manifest, not trust the last run's stale header or a mutable `@main` action in release builds.

| Outcome | CLI exit | Output contract |
| --- | ---: | --- |
| Required proof(s) independently valid | 0 | Publish approved artifact and manifest only at requested level. |
| Proven violation or candidate does not satisfy sufficient safety condition | 1 | No approved artifact; distinguish demonstrated violation from unproved safety in structured reason. |
| Invalid request, unsupported policy or invalid proof | 2 | No approval; diagnostic with exact cause. |
| Budget/resource exhaustion or unresolved proof | 3 | UNKNOWN, fail closed; no approved artifact. |

Preserve existing exit conventions where the old API already makes a stronger distinction. A passing transfer-only inspection is not a passing hardware-deployment command.

### 4.3 Exact deployment manifest and independent verification (HW-03, HW-05)

Add `io/cmsis_manifest.py` and `certification/verify_cmsis.py`. Define a normative schema document in `docs/reference/`; propose `dexted-dsp/deployment/v1`. Keep existing `wcpg/v1` readers for historical proof inspection, but introduce `wcpg/v2` or a separate hardware certificate for the new obligations. Never change an existing schema's meaning silently.

Minimum canonical policy and certificate fields:

```json
{
  "schema": "dexted-dsp/deployment/v1",
  "hardware_profile": "cmsis-v1.16.2-df1-q31-scalar",
  "upstream_commit": "d5717e454fec0337bef114a21f1d2d01d74f2701",
  "sample_rate_hz": 48000,
  "fractional_bits": 31,
  "accumulator_bits": 64,
  "accumulator_fractional_bits": 62,
  "max_input_integer": 1073741824,
  "initial_state": "zero",
  "post_shift": 1,
  "quantization": "truncate",
  "coefficient_sha256": "<digest>",
  "policy_sha256": "<digest>",
  "transfer_proof_sha256": "<digest>",
  "wcpg_proof_sha256": "<digest>",
  "accumulator_proof_sha256": "<digest>",
  "header_sha256": "<digest>"
}
```

The example is illustrative, not a valid proof. Define deterministic UTF-8 canonical JSON with explicit key ordering, exact rationals or bounded integer fields, domain-separated hashes, versioned encodings and no NaN, infinity, duplicate keys or ambiguous coercions. Represent the gain bound and input amplitude exactly; the deployed max integer must be at most floor of the certified real input bound times 2^F, with a documented policy for asymmetric two's-complement endpoints. Include stage order, raw coefficient bytes (including Q15 padding), shared postShift, sample rate and any application mask/phase constraints. Do not hash only a pretty-printed float.

Verification order:

1. Read an externally provided expected policy. Strictly parse and bound the candidate manifest and all proof resources before expensive arithmetic.
2. Resolve the immutable profile and upstream implementation identity; validate target configuration and raw coefficient ranges; independently decode the final coefficient image.
3. Recompute policy, coefficient and proof digests. Check that every proof references the same final representation, requested gain, input bound, target, initial state and relevant sample rate.
4. Verify transfer, WCPG and accumulator certificates without invoking the producer. Recompute every required bound; do not trust claimed status, optional nodes or truncated proof lists.
5. Independently compare header literals/macros against decoded coefficients and policy. Check the external header hash. Only then produce `deployment_approved=True`.
6. Stage output in temporary files or a content-addressed generation directory; re-read, verify, and atomically publish a manifest/pointer last. Failures preserve the last approved generation. Do not claim two unrelated file renames form one atomic transaction.

Avoid a hash cycle: the manifest binds the final header bytes; the header may embed policy and proof digests but not its own hash or the hash of a manifest that contains the header hash. Hashes provide integrity and binding, not publisher authenticity; use signed provenance or a separately trusted digest for that property.

Generated header requirements (example):

```c
#define EQ_INPUT_ABS_MAX_INT (1073741824LL)
#define EQ_FRACTIONAL_BITS (31U)
#define EQ_ACCUMULATOR_BITS (64U)
#define EQ_HARDWARE_PROFILE "cmsis-v1.16.2-df1-q31-scalar"
#define EQ_REQUIRES_ZERO_STATE (1)
#define EQ_POLICY_SHA256 "<digest>"
#define EQ_PROOF_SHA256 "<digest>"
#define EQ_DEPLOYMENT_APPROVED (1)
```

Provide an optional allocation-free C/C++ integration wrapper that initializes all state, checks the runtime input integer interval safely (including INT_MIN, without signed absolute-value overflow), binds the expected profile, and rejects a violating block before state mutation. Offer clipping/attenuation only as an explicitly selected signal transformation with its own documented behavior. Preserve state continuity across blocks; reset or recertify when coefficients change. Nonzero initial states require a separate proved invariant and must not inherit a zero-state certificate.

### 4.4 Profile-exact integer engine and replay (HW-04)

Add `runtime/fixed_point.py` and, after semantics stabilize, `src/cpp/include/dexted_dsp/fixed_point.hpp` plus C ABI bindings if needed. Replace the demonstration's implicit unbounded-MAC semantics with explicit modes; retain a clearly named ideal/unbounded oracle for proof development. Migrate `wcpg.py` witness synthesis and `examples/performance-showcase/common.py` to use the relevant engine. Keep the independent consumer separate from the simulator implementation.

For raw signed coefficients c_i and signed state/input integers v_i, the accumulator sequence is a_0 = 0, a_j = a_(j-1) + c_j v_j in the profile's actual execution order (or grouped operations). Check each unbounded intermediate against [-2^(A-1), 2^(A-1)-1] for accumulator width A. Model the kernel's defined bit operations and distinguish C-language signed-overflow/implementation-defined behavior from a two's-complement mathematical model. Use unsigned/checked arithmetic in the portable C++ oracle; do not rely on signed UB. Convert the accumulator according to the pinned kernel, check its pre-narrowing result against the actual register interval, then update state. Q15 saturation and Q31 narrowing/wrap are not interchangeable.

```python
def wrap_signed(value: int, bits: int) -> int:
    mask = (1 << bits) - 1
    sign = 1 << (bits - 1)
    return ((value + sign) & mask) - sign
```

For each operation return exact products, unbounded partial sums, finite-width results, post-shift raw value, saturation/wrap events and updated states. A witness must identify stage, sample, operation, raw value, allowed interval, input sequence, initial state and profile. Independently replay a witness against the same raw coefficient image. For vendor C code, instrument intermediate states where possible and compare the unmodified kernel outputs as well. Test several block splits and exact state continuity.

### 4.5 Mathematical non-overflow obligation

Let normalized represented coefficients be q_i = raw_i * 2^(s-F), with postShift s and fractional bits F. For the scalar DF1 model, the pre-shift accumulator in normalized product units is 2^(-s) times the unquantized recurrence. Use exact represented coefficients, not requested floating designs. A sufficient absolute bound for every partial MAC sum is

$$
B_k = 2^{-s}\left( \sum_{i=0}^{2}|b_{i,k}|U_k
       + \sum_{i=1}^{2}|a_{i,k}|Y_k \right).
$$

Here U_k and Y_k are independently certified input/output history bounds for stage k; all arithmetic is rational. Compare the bound to the exact signed accumulator interval (a conservative symmetric bound is acceptable). A partial-sum bound failure is not proof of an actual wrap; report it as an uncertified safety condition unless a replayable counterexample is found. A tighter version should certify each partial sum using its own impulse response and error paths, not merely the triangle bound.

Prove non-overflow without circularity: construct an ideal unbounded integer recurrence with the specified quantizer, derive bounded error injections for that recurrence, prove all pre-narrowing and accumulator values fit, and inductively show equality to the finite-width execution. The current output's error bound must not assume the very absence of overflow being proved. Preserve exact coefficient-grid alignment; refuse an abstract off-grid coefficient set for physical approval.

### 4.6 P0 adversarial regression matrix

| Test family | Required cases and expected result |
| --- | --- |
| Transfer versus BIBO | Scaled all-pass H(z)=0.9(-0.6+z^-1)/(1-0.6z^-1): H-infinity passes; full-scale WCPG fails; input bound 0.4 may pass only under an explicitly bound policy. Replay opposite-sign near-full-scale inputs; wrapper rejects out-of-policy input. |
| Scalar limits | Q31 guard width > 1, Q15 > 33, wrong rounding or unknown upstream/profile: reject; narrower explicitly allowed profile limit must never loosen approval. |
| Partial MAC | Existing cancellation fixture (0.9,0.855,0.81,0.95,0.9): conservative Q31 full-scale partial bound fails; reduced headroom may pass. Do not label bound failure a concrete wrap without witness. Add an actual intermediate-overflow sequence verified with integer oracle. |
| Fixed-point endpoints | INT_MIN, INT_MAX, negative right shifts, tie behavior, zero shift, max allowed postShift, signed products, intermediate cancellation, shared shift, invalid padding and off-grid raw conversion. |
| State and block behavior | Zero state, nonzero state rejected unless certified, reset, multiple block sizes including 1, streaming continuity, coefficient mutation and input bound violation. |
| Tampering | Alter one coefficient bit, stage order, shift, format, input integer, policy, proof node, kernel identity, sample rate, header byte, proof hash, duplicate JSON keys or unsupported version; all invalid approvals rejected. |
| Resource safety | Deep proofs, huge rationals, large input arrays, timeouts, canceled workers, invalid dimensions, NaN/Inf; no approval and no output overwrite. |
| Policy/CLI/Action | Missing policy, transfer-only versus strict default, false flags, bad strings, mismatched manifest, stale header, nonzero exit code and clean installation. |

Required P0 acceptance: all predeclared adversarial cases pass; zero observed false approvals; profile scalar Q15/Q31 sample-for-sample and state-for-state parity for every replayed fixture; all safety-affecting fields are independently checked; no hardware approval can be produced by a transfer-only path. Add independent tests in `dev/tests/integration/test_cmsis_wcpg_gate.py` and new `test_deployment_manifest.py`, `test_hardware_profiles.py`, `test_fixed_point_profiles.py`, plus CLI/action tests. Preserve the existing five-format C compilation checks, but label floating-point results accurately.

## 5. Phase 2 — Formal verification and trusted computing base (FM-01, FM-02)

Refactor `dev/tools/validation/lean4_verifier/DextedVerifier.lean` into modules only after preserving the current theorem and vector behavior. Proposed modules under `Dexted/`: `Rational.lean`, `Polynomial.lean`, `Schur.lean`, `Bernstein.lean`, `DyadicCover.lean`, `RationalSOS.lean`, `BIBO.lean`, `FixedPoint.lean`, `WCPG.lean`, `FDN.lean`, `TVSVF.lean` and `Deployment.lean`. Retain a stable executable entrypoint and separately audit any parser/serialization code.

| Proof obligation | Required theorem / bridge | Negative test |
| --- | --- | --- |
| Exact coefficients and Schur | Checker acceptance implies strict denominator stability and positivity for the original represented SOS. Connect coefficient decoding and transfer polynomial construction. | Boundary pole, zero denominator, pole-zero cancellation hiding unstable section. |
| Quadratic and Rational SOS | Connect executable acceptance to positive polynomial on the complete real interval; construct a strictly positive margin (or prove via real algebra). | Rational-positive but real-zero counterexample; altered target or Gram witness. |
| Bernstein cover | Reconstruct coefficients from the original polynomial on every exact dyadic interval, prove basis weights, complete nonoverlapping cover and positive margin. | Gaps/overlap, fabricated positive controls, wrong interval or degree. |
| BIBO and tail | Prove rational tail bounds, including repeated/clustered poles and cascade zero-input natural-response propagation. | Incorrect radius, invalid repeated-pole bound, truncated tail. |
| WCPG | Prove the convolution bound and bounded quantization error for the stated execution model; combine all source paths and induction. | Missing error injection, wrong initial state, false register or accumulator interval. |
| Fixed-point and deployment | Prove unbounded model equals finite-bit target for every admissible sample; bind raw coefficients, profile and policy to the parsed certificate and header contract. | Wrong truncation, modified coefficient, nonzero state, out-of-contract input. |
| FDN | Exact LDL/PSD and small-gain condition implies stability under named delay and LTI assumptions. | Singular or non-PSD witness, violating absorption channel. |
| TV-SVF | Common SPD Lyapunov witness implies contraction on the entire parameter box; finite trajectory claims remain finite. | Invalid P, uncovered cell, unstable point, wrong horizon. |

The core scalar deployment theorem should have the semantic shape

$$
\operatorname{Verify}(C,P,H)=\mathrm{true}
\land \|u\|_\infty\le U
\land x_0=0
\Longrightarrow
\forall n\ge 0,\ \operatorname{SafeStep}(P,H,u,n).
$$

It must prove representability of all intermediate accumulator operations and output conversions, absence of saturation/wrap under the contract, and equality of target-model state transitions. It does not establish absence of external DMA faults, compiler defects, unknown hardware behavior or arbitrary changing coefficients.

A rational-domain positivity theorem does not by itself establish strict positivity at every real point. Prove a quantitative positive lower margin over the interval or explicitly bridge into the reals via polynomial/ordered-field theory. Using a pinned Mathlib dependency for proof development is acceptable; keep shipping Python/C++ runtime dependencies zero. Do not claim a theorem about the Python/C++ executable merely from an analogous Lean checker: formalize decoding and the trusted boundary; if executable equivalence cannot yet be proved, identify differential vector checking as evidence rather than a theorem.

Add a mandatory Lean CI job in `.github/workflows/ci.yml`: install pinned toolchain (and pinned Mathlib only if selected), execute `lake build`, `lake exe dexted_verifier`, regenerate live vectors with `export_lean_vectors.py` and machine-check them. Add theorem-specific `#print axioms` checks with a documented allowlist for normal Lean foundations and reject `sorryAx` or unapproved axioms. No textual search alone is sufficient. Preserve build output, toolchain version, theorem names, axiom reports and failed vector cases in versioned evidence. A missing Lean toolchain is an unmet gate, not a skip counted as a pass.

## 6. Phase 3 — Mathematics-first research and original algorithms (RES-01)

### 6.1 Candidate A: Dexted Adaptive Block WCPG

Research goal: a tighter and/or cheaper independently verifiable infinite-tail enclosure for high-order, near-unit-pole, repeated-pole and nonnormal cascades. This is a proposed name and algorithmic direction, not a novelty or priority claim. Perform a prior-art review of WCPG/state-space methods before claiming novelty; compare against the current `_cascade_l1_upper_rational` implementation and published methods.

Add `certification/state_space.py`, `certification/wcpg_block.py`, `certification/verify_wcpg_block.py` and `docs/research/proofs/adaptive-block-wcpg.md`. Keep the producer free to use untrusted search heuristics; the consumer must verify every witness exactly.

For one impulse path, represent an LTI realization x_(n+1)=Ax_n+Bu_n, y_n=Cx_n+Du_n. Define K so x_K is the exact post-prefix state for the zero-input tail. Let ||.|| be a specified vector norm, its induced matrix norm and dual row norm. For block length L and a certified rational q satisfying ||A^L|| <= q < 1,

$$
\sum_{n=K}^{\infty}|h[n]|
\le
\frac{\|x_K\|}{1-q}
\sum_{j=0}^{L-1}\|CA^j\|_* .
$$

Derive this by splitting the tail into blocks, submultiplicativity and a geometric series. Include D in the prefix; define the indexing explicitly and test K=0/1 boundaries. For similarity S, evaluate S A S^-1, S x_K and C S^-1 consistently; prove S is invertible. Start with weighted infinity norms and exact rational diagonal scaling, then test quadratic norms with an exact positive-definite matrix witness. Every accepted q and row-norm bound is recomputed or proved by the independent checker. Avoid computing dense state matrices on all workloads if a sparse block/SOS representation is cheaper.

Algorithm development steps:

1. Freeze the baseline WCPG corpus and profile hot paths: prefix steps, repeated error-path computation, Fraction bit growth, GCD time, matrix memory and verifier cost.
2. Derive exact state-space maps from represented SOS for input, each independent error source and monitored register/accumulator path. Differentially compare each path with the recurrence oracle.
3. Search K, L, a diagonal scaling and norm; verify q<1 and each dual norm outward. The search cannot approve anything on floating estimates alone.
4. Compute exact prefix plus certified tail. Retain the old verified bound as an independent candidate; the minimum of two independently valid upper bounds is valid. Do not combine an unchecked bound with a checked one.
5. Share exact prefix/power work across paths, use sparse/block structure and resource caps; adaptively refine only the undecided nodes. On resource exhaustion, return the previous independently verified result if it satisfies the requested policy, otherwise UNKNOWN.
6. Serialize a proposed `dexted-dsp/wcpg-block/v1` witness: input representation digest, realization ID, path identities, prefix length/state/sum, L, norm/scaling, q and exact row-norm bounds, tail and total upper. Reject missing or reordered paths, invalid scales, wrong powers and claims below the verified bound.
7. Validate on repeated poles, nearly cancelling SOS, nonnormal transients, 1..64 sections, tight margins and adversarial rational values. Add an independent direct recurrence prefix and high-precision/outward interval oracle. Report unresolved references separately.

Research acceptance targets (not current measurements): at least 3x median end-to-end WCPG speed on a predeclared difficult cohort, at least 50% reduction in p95 for high-order cases, at least 20% smaller median upper bounds on a separately defined loose-bound cohort, zero observed false approvals, no loss of resolved baseline approvals with the fallback. Report absolute bounds, lower witnesses, gaps, UNKNOWN rates, certificate bytes, peak RSS and all cases where the new algorithm loses. Do not ship an algorithm that merely wins on easy or hand-selected fixtures.

### 6.2 Candidate B: Crouzeix-based certified matrix power and tail bounds

Use the established complete Crouzeix-Palencia constant 1+sqrt(2) and an outward rational upper enclosure for computations. Do not use constant 2 as a production theorem unless independently established and reviewed. Preserve the conditional provenance in [MATHEMATICS.md](../research/MATHEMATICS.md). The existing runtime does not gain a new mathematical property merely by citing Crouzeix.

For polynomial p and numerical range W(A), evaluate

$$
\|p(A)\|_2 \le C\max_{z\in W(A)}|p(z)|.
$$

Investigate a disk/ellipse/polygon enclosure with exact Hermitian PSD/LDL witnesses for support directions; use outward polynomial bounds on the resulting enclosing domain. A disk inside the unit disk yields a usable power-decay bound only when its certified radius/maximum modulus supplies strict contraction. Stable nonnormal A may have W(A) outside the unit disk: report the method inconclusive and try a certified similarity, Lyapunov/block-power method or the existing bound. Do not infer stability from an insufficient enclosure.

| Subtask | Deliverable | Independent check |
| --- | --- | --- |
| Numerical range | Rational support halfplanes, disk/ellipse enclosures and exact witness schema. | PSD and geometry inclusion; verify every support inequality, not just a sampled angle plot. |
| Power bound | `p(z)=z^L` and later polynomial norms; safe outward arithmetic and strict contraction test. | Recompute upper bound and compare to direct matrix norm enclosure. |
| Similarity scaling | Exact invertibility, transform and conditioning factors. | Verify transformation and induced-norm conversion; include condition-number costs. |
| Hybrid integration | Candidate bound for block WCPG, named FDN/state-space workloads. | Same acceptance policy and fallback; no assumption of commutation or arbitrary switching. |
| Scientific comparison | Compare direct rational PSD/LDL, Lyapunov, FLINT, existing modal tail and block alternatives on frozen nonnormal workloads. | Publish wins, losses, looseness and unresolved cases with raw evidence and prior-art context. |

Keep this track research-only until an independent reviewer checks the derivation and an independently verified implementation demonstrates a nontrivial gain in bound tightness, proof size or total execution time. A failed research hypothesis is a valid recorded outcome. Do not replace working exact methods to force a Crouzeix connection.

## 7. Phase 4 — Performance engineering and native parity (BEN-02)

### 7.1 Optimization worklist

Profile before optimizing. Use exact dyadic arithmetic for binary coefficient paths, delayed normalization where safe, fraction-free elimination/primitive integer polynomials, subresultant PRS for Sturm, degree-only Bernstein transform caching, sparse polynomial and block operations, and independently checked modular filters for screening. Modular/float heuristics cannot issue an exact approval. Incremental verification may reuse a cache only when the full input, policy, algorithm version and affected proof dependencies are bound. Bound cache sizes and avoid cross-request contamination.

Prioritize `certification/_exact_poly.py`, `partitioned.py`, `verify_partitioned.py`, `wcpg.py`, `verify_wcpg.py`, `src/cpp/include/dexted_dsp/bigint.hpp` and the existing C ABI/native bridge. Maintain Python as a readable exact reference and C++20 as an independently tested accelerated path. Add native WCPG/FDN/TV-SVF implementations only once each proof contract is stable; use separate C++ producer/consumer tests and cross-language certificate interchange. Preserve ABI major and installed CMake consumers; add symbols/versioned entrypoints rather than changing layout silently.

### 7.2 Equal-contract competitive benchmark

The archived [competitive benchmark](../../benchmarks/competitive/README.md) reports median case speed ratios 2.205x vs SymPy Python-ground, 0.227x vs FLINT rational Sturm, and 2.757x vs a SymPy+FLINT recomputation workflow; the required work differs. Keep those historical results unchanged and do not use 0.227x as a measured baseline for a new equal-contract comparison without re-running it.

Pre-register separate lanes:

| Lane | Required work and comparator |
| --- | --- |
| Decision only | Same coefficient bits, strict inequality, stability policy, thresholds, budget and exact verdict; FLINT/SymPy rational Sturm and current Dexted decision. |
| Producer | Same mathematical guarantee and comparable proof object; include proof construction/normalization. |
| Consumer | Independently verify the same proof or equivalent explicitly specified witness; include parsing and binding. |
| End-to-end | Parse, produce, serialize, independently verify, return final decision; state if a comparator lacks portable proof transport. |
| DSP optimization | Same target format, gain/mask tolerance, input corpus and hardware; compare conventional SOS ordering/scaling, Dexted, and available established alternatives. |

Lock train/holdout fixtures by hash and family, use one CPU core and fixed versions/threads, document CPU frequency policy, compiler flags and allocation/RSS instrumentation, randomize paired order deterministically, include warm and cold runs. Measure at least 30 untrimmed repetitions per timing fixture, approved-only and outcome-stratified p50/p95/p99, CPU time, RSS, proof bytes and solver operation counters. Publish timeouts and losing cases; do not pool unknowns or compare best-of-N. Use paired confidence intervals and report the actual cohort and method coverage.

Proposed acceptance targets: parity (>=1x) against a strong comparator in an equivalent lane first, then >=2x, stretch >=3x median end-to-end speed on the predeclared target cohort with p95 no worse than baseline and zero accuracy regression. If equivalent proof transport does not exist, report the separate decision and proof overhead, not a general superiority headline. Establish a comparable-hardware CLI p95 budget (initial target 0.5 s for the documented starter) and 10-section verified approval p95 target (initial 10 ms) using the [adoption plan](ADOPTION_READINESS_PLAN.md). Freeze revised targets before optimization trials. A performance regression >5% in a protected, statistically stable lane requires investigation and documented justification or revert; correctness regressions are never accepted.

### 7.3 Honest audio/quantization benchmarks

Keep Q15 and Q31 comparisons separate. For SNR, use the same reference transfer function, frequency/mask constraints, quantization and input for both algorithms; report output gain differences, raw error, AC error after bias removal, DC bias, clipping/wrap events and every stage's peak. Clearly separate coefficient quantization error from runtime roundoff. Parseval L2 white-noise predictions are model-based, not deterministic worst-case guarantees. Compare input-level sweeps, broadband and low-frequency/high-Q signals, not just one deliberately poor ordering. The current +91.7 dB Q31 result is a specific upstream C replay, not a general speed or safety guarantee; do not label an endpoint-count metric as wraparound detection.

## 8. Phase 5 — Industrial validation and reproducibility

### 8.1 Frozen corpus plan (proposed scale)

Target 100,000 unique cases across release stages; first qualify a 1,000-case stratified pilot, then 10,000 and finally the larger corpus as resources and licenses permit. Repeated trials, signal samples and mutations are counted separately from unique filters. Group holdouts by originating design/preset family and prevent training or benchmark tuning against the locked test families. At least 20% of each feasible cohort is held out; publish exceptions.

| Cohort | Target unique cases | Required diversity |
| --- | ---: | --- |
| Ordinary IIR/SOS | 25,000 | Butterworth, Chebyshev, elliptic, EQ, crossovers; 1, 5, 10, 20, 32, 48, 64 stages; 8-192 kHz. |
| High-order / high-Q | 20,000 | Off-grid resonances, close and repeated poles, cancellations, extreme bandwidth, strict-boundary fixtures. |
| Public/permitted application filters | 20,000 | Actual preset/export provenance, license and independent family labels; report shortfall rather than substitute synthetic data. |
| Fixed-point adversarial | 15,000 | Q15/Q31 shift, near-unstable quantization, accumulator and register overflow, worst-case bounded inputs, limit cycles. |
| FDN and TV-SVF | 10,000 | Mixing matrices/delay families, stable/unstable contraction, continuous parameter boxes and finite trajectories. |
| Boundary and malformed input | 10,000 | Invalid types/ranges, exact thresholds, tampered certs, resource attacks, nonfinite floats and parser/version errors. |

Store generator revision, seed, source/license, exact coefficient bits, expected policy, family split, oracle version and digest in a machine-readable manifest. Do not commit restricted data. Use independently implemented exact root counting (SymPy/FLINT), MPFR or other outward-rounded reference enclosures where appropriate, exact integer oracles and upstream CMSIS-DSP. Oracle disagreement is unresolved until investigated; no reference result is fabricated from a Dexted answer. Track TP/TN, false approvals, false rejections, UNKNOWN, invalid requests, oracle unresolved, proof tamper rejection, and coverage by cohort. Zero observed false approvals is a finite-corpus finding, not a global probability guarantee. Do not report a percentage without denominator and unresolved counts.

### 8.2 Real target qualification

| Platform | Required evidence |
| --- | --- |
| x86-64 Linux/Windows/macOS | Scalar upstream C differential replay, sanitizers and native C++ compiler matrix; host results labeled host-only. |
| Cortex-M4 / M7 | Actual board execution for qualified Q15/Q31 scalar and DSP profiles; compiler/version/flags, board and firmware hashes, state and output traces. |
| Cortex-M55 | MVE/Helium-specific instruction semantics and real-device replay; no reuse of scalar approval. |
| Arm64 | Native portability and separate SIMD profiles only when supported. |
| RISC-V | Portable integer oracle/ABI smoke; do not label it CMSIS Arm hardware certification. |

For each qualified profile, compare every output sample and state against the integer reference; record initial/reset state, input hashes, postShift, raw coefficients and block-size schedule. Instrument or otherwise establish intermediate accumulator behavior. Test impulse, step, multitone, noise, full-range alternating inputs, matched-sign WCPG witnesses, long streams and boundaries. Include repeated 30-minute long-run sessions where practical and collect maximum error and runtime resource use; longer runs do not replace universal proofs. QEMU/emulators are an intermediate check, not physical target evidence. Record an unavailable board as a blocker. Do not advertise a target as qualified until the hardware-specific evidence exists.

### 8.3 Independent evidence and integration

Request independent DSP/mathematical review of the new proof specification and at least one independent current-source reproduction on a different environment. Obtain permission before recording external feedback; distinguish project-maintainer tests from external validation. Provide runnable example workflows for embedded EQ, digital crossover, hearing-aid-style low-precision signal processing, FDN reverb, time-varying synthesizer SVF, ANC-style delay constraints, automotive-style and industrial-control-style fixed-point filters. These are representative workloads, not medical, automotive or regulatory approval claims.

Each workflow must include known input, exact policy, accepted and rejected cases, independent proof replay, recovery to last approved generation and final artifact hashes. Ensure the advertised starter works from an isolated installed wheel without repository-relative data unless explicitly cloning examples.

## 9. Phase 6 — Release engineering and adoption gates (PROD-01)

Keep the current root limited to repository role directories and standard metadata, as required by [AGENTS.md](../../AGENTS.md). Preserve the concise README and use the canonical docs hub for detailed reports. Maintain a versioned schema specification and migration notes for transfer-only exports, new deployment flags and proof compatibility. Keep `pyproject.toml`, `src/python/pyproject.toml`, `src/python/dexted_dsp/__init__.py`, `src/cpp/CMakeLists.txt`, citation/release documentation and README version badge consistent at release preparation.

Release candidates must build wheel/sdist and standalone installed CMake consumers on supported platforms. Add pinned build inputs, hash manifests, license/NOTICE checks, SBOM, artifact provenance, isolated installation and proof replay, ABI symbol/version checks, strict metadata validation and source/package version agreement. Establish reproducibility on a second environment and record any nondeterminism instead of claiming bit-for-bit reproduction without evidence. Tag only an identified commit with successful mandatory checks. OIDC trusted publishing and GitHub release creation require explicit authorization under AGENTS.md; do not publish just because the workflow exists. See [release rules](../project/RELEASING.md).

No release headline may claim "zero silent clipping" without the exact deployment profile, bounded-input/state assumptions and applicable proof. Distinguish a fail-closed mathematical gate, a verified model and a measured device replay. Publish competitor losses, unsupported formats, UNKNOWN behavior, and limits on all headline figures.

## 10. Execution backlog and dependency order

| Order / ID | Primary code targets (new paths proposed) | Deliverable and stop condition |
| --- | --- | --- |
| 01 / HW-02 | `io/cmsis_profiles.py`, `io/cmsis.py` | Immutable scalar profiles, rejection of mismatched widths and rounding; tests pass. |
| 02 / HW-01 | `io/cmsis.py`, `io/cli.py`, `action.yml` | Strict default deployment and explicit transfer-only API/action; no downgrade path. |
| 03 / HW-03 | `io/cmsis_manifest.py`, `certification/verify_cmsis.py` | Canonical deployment schema, policy/proof/header binding, safe publication, tamper tests. |
| 04 / HW-04/HW-05 | `runtime/fixed_point.py`, `certification/wcpg.py`, `certification/verify_wcpg.py` | Exact finite-word execution/witness and independent partial-MAC/non-narrowing verification. |
| 05 / BEN-01 | `dev/tests/integration/`, `dev/tools/validation/verify_official_cmsis_dsp.py` | Regressions, stage trace replay, strict official C differential tests and scope-correct README. |
| 06 / FM-01/FM-02 | `dev/tools/validation/lean4_verifier/`, CI | Complete scalar proof obligations, Lean build/axiom audits and explicit runtime bridge. |
| 07 / RES-01A | `certification/state_space.py`, `wcpg_block.py`, `verify_wcpg_block.py` | Derived, independently verified adaptive block-tail algorithm and locked research report. |
| 08 / BEN-02 | `_exact_poly.py`, partitioned/WCPG producer-consumer, C++ BigInt | Profiled exact arithmetic and same-contract benchmarks; protect baseline. |
| 09 / RES-01B | New numerical-range and matrix-bound research modules | Conditional-to-verified integration only if soundness and competitive utility are established. |
| 10 / PROD-01 | `validation/`, `benchmarks/`, `examples/`, native tests, CI | Target matrix, independent review/reproduction, stable package/ABI and release gates. |

Items 01-05 are the immediate critical path. Formal proof work can begin after the profile and deployment contract is frozen; performance work must not modify the trusted semantics. Hardware procurement and independent reviews can be arranged separately when authorized.

## 11. Repeated engineering cycle and evidence contract

For each task, record a prospective specification and acceptance matrix before implementation. Run baseline, derive the math and implementation contract, implement a small scoped change, independently recheck, run adversarial and competitive tests, inspect regressions, then accept or revert. Never tune a holdout after seeing it. If an experiment fails, preserve its outcome and try a new hypothesis; do not relabel an unfinished run as passing.

Use the existing validation run convention, `validation/runs/<suite>/YYYYMMDD-HHMMSS-<title>/` with the actual UTC start and a lowercase slug. Example contents:

```text
README.md              # purpose, baseline, protocol, verdict, limits, reproduction
manifest.json          # commit, tool versions, CPU/target, source/fixture/artifact hashes
benchmark.json         # all raw trials, outcomes, resource counters, units
regression.json        # test/oracle matrix, failures, skips, unknowns
artifacts/             # concise proof bundles or reproducible external references
```

Follow the existing launcher/evidence rules; do not dump routine logs, overwrite historical files or commit build products. A manifest must distinguish success, failure and incomplete execution. Raw evidence may be content-addressed and referenced when large, with immutable hashes and reproducible generation. Track a checkpoint by task ID, baseline, implementation commit, independently verified obligations, command and exit code, evidence path, open blockers and next action. Maintain a concise status table in a subsequent plan checkpoint, not fabricated status in this initial roadmap.

### 11.1 Existing baseline commands

From the repository root, run the applicable checks in AGENTS.md. The following are existing commands at the reviewed baseline; the new proof/profile suites must be added before using them as release evidence.

```bash
python -m pip install -e ".[camilladsp,audit]"
python -m unittest discover -s dev/tests -v
python dev/tools/documentation/documentation_smoke.py
python dev/tools/validation/sympy_oracle_audit.py --count 64 --split holdout --check-reference validation/oracle/reference_holdout_64.json
python dev/tools/validation/multidomain_sympy_audit.py
python dev/tools/validation/verify_official_cmsis_dsp.py --cmsis-dir /tmp/cmsis-dsp-v1.16.2
python dev/tools/validation/lean4_verifier/export_lean_vectors.py --check
(cd dev/tools/validation/lean4_verifier && lake build && lake exe dexted_verifier)
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
python dev/tools/documentation/check_repository_layout.py
python dev/tools/documentation/check_documentation.py
python dev/tools/documentation/check_links.py
git diff --check
```

Record actual exit codes and the tested revision. If a dependency, device or CI runner is unavailable, explicitly mark that gate BLOCKED. Add the clean wheel/sdist, installed CMake, sanitizer, profile-specific, independent Lean and performance commands in their relevant implementation checkpoints.

## 12. Mandatory final qualification and cold re-grade

| Gate | Minimum evidence | Hard failure |
| --- | --- | --- |
| G0 Safety | All P0 policies enforced in API, CLI and action; independent artifact/policy check; exact scalar non-overflow contract. | Any false deployment approval, unbound input/state/target, or unsafe override. |
| G1 Formal | Checker soundness, real-domain positivity, Bernstein reconstruction and scalar fixed-point induction; pinned Lean CI and trusted-boundary audit. | Missing theorem presented as complete, sorryAx/unapproved axioms, or unlinked semantics. |
| G2 Accuracy | Locked independent corpus with zero observed false approvals on resolved references; all failures, false rejections and unknowns visible. | Hidden/removed cases, oracle disagreement ignored, or known correctness regression. |
| G3 Performance | Same-contract comparisons, p50/p95/p99/RSS/proof bytes; verified block WCPG value and no material unapproved regression. | Selective measurements, relaxed semantics, or unsupported superiority claim. |
| G4 Physical evidence | Exact profile replay on advertised hardware with immutable source, firmware, compiler and trace hashes. | Host/emulated replay marketed as physical target certification. |
| G5 Original research | Independent derivation review, prior-art analysis and prospective competitive evidence for at least one genuinely useful new method. | Novelty claimed solely from applying existing mathematics. |
| G6 Release/adoption | Clean installed artifacts, ABI migration, current CI, external review and reproduction, authorized publication. | Missing evidence, false release availability or unauthorized publication. |

The target score is the equal-weight arithmetic mean of the eight dimensions in Section 1, with each score justified by current-source evidence and an adversarial review. The numeric target cannot compensate for a hard failure. Do not award an external-validation score based solely on internal corpus size or a self-authored review.

**Executed verification evidence and cold re-audit:** pending. Populate a new dated checkpoint after each phase with the actual baseline and implementation revisions, raw evidence links, achieved metrics versus the predeclared targets, unresolved issues and a revised cold score. The final 9.5 target is earned by evidence, not by completing a checklist or increasing version numbers.

The project's central differentiation should be a proof-carrying DSP deployment pipeline with independently checkable, profile-exact safety contracts and a demonstrably useful certified state-space/WCPG engine. New features are secondary to completing that contract.
