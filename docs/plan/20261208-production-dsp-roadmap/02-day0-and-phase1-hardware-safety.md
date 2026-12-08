# 02 — Day-0 Hotfixes and Phase 1: Hardware Safety Hardening (`0.4.x` -> `0.5.0`)

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Previous:** [01-baseline-audit-and-invariants.md](01-baseline-audit-and-invariants.md)
- **Next:** [03-phase2-formal-verification.md](03-phase2-formal-verification.md)
- **Closes:** `D0-01`..`D0-04`, `HW-01`..`HW-07`

---

## 0. Implementation decisions for 0.5.0

- The authoritative input limits come from the external policy, including the asymmetric integer endpoint. A weaker candidate bound is rejected. The detached consumer compares the entire canonical header byte-for-byte.
- Publish a single complete file containing the header and separate transfer and scalar DF1 witness objects. Header extraction is a second verified operation. This replaces the proposed dual-file publication and optional generation pointer below.
- Apply Arm C bit/state parity to inputs within checked scalar ranges. Outside the defined C domain, use the independent integer reference to identify the first violating MAC or narrowing. Signed Q31 overflow has no portable C parity target.
- The witness checks all partial MACs and the final post-shift register with an exact impulse-prefix and pole-disk tail checker. The released contract covers the strict whole-band cap. Dedicated mask and phase constraints keep their existing proof workflows.
- The scalar synthetic pilot and the three-target QEMU suite are mandatory for this milestone. Physical board and optimized DSP/MVE evidence remain separate.

See the [implemented schema and CLI](../../reference/cmsis-deployment.md) and the [execution ledger](README.md#4-execution-status-ledger).

## 1. Day-0 Immediate Hotfixes (`Order 00`, Pre-`0.5.0`)

Before introducing new schemas or breaking defaults, close four concrete correctness and credibility defects already present at commit `50f4ed4`:

1. **`D0-01` — Fix `INT_MIN` feedback sign asymmetry in `wcpg.py`:**
   - In Arm CMSIS-DSP DF1 (`formats.py:46-55` and `cmsis.py:91`), feedback coefficients are stored negated as `(-a1, -a2)` inside `[-2^F, 2^F - 1]`.
   - Update `_is_grid_aligned` (`wcpg.py:179-187`) and `_quantize_coeff_rows` (`wcpg.py:577-589`) so `b0, b1, b2` are checked/quantized in `[-(1 << F), (1 << F) - 1]` while `a1, a2` are checked/quantized on `-a1, -a2` in `[-(1 << F), (1 << F) - 1]` (equivalently `a1, a2` in `[-(1 << F) + 1, (1 << F)]` after scaling by `2^(F - post_shift)`).
   - Add regression tests verifying that `from_cmsis_q([(8192, 0, 0, 0, -32768, -16384)], fmt='q15', post_shift=0)` reports `coefficients_grid_aligned == True` with zero 1-LSB clamping, and that unrepresentable `a1 = -1.0` at `post_shift = 0` (`-a1 = +32768`) reports `coefficients_grid_aligned == False`.
2. **`D0-02` — Link `biquadDenEval` and repair Lean theorem names:**
   - In [DextedVerifier.lean](../../../dev/tools/validation/lean4_verifier/DextedVerifier.lean), prove `biquadDenEval_eq_sosForm : Q.eqv (biquadDenEval a1 a2 c) (biquadDenSosForm a1 a2 c)` and expose `schurStable_den_pos` concluding `Q.lt Q.zero (biquadDenEval a1 a2 c)` directly from `schurStable a1 a2`.
   - Ensure every theorem name cited in `README.md`, `dev/tools/validation/lean4_verifier/README.md`, and `docs/research/proofs/lean4-kernel.md` matches the exact Lean identifier.
3. **`D0-03` — Remove `[Q.one]` Bernstein stub from `export_lean_vectors.py`:**
   - Stop emitting fabricated `[Q.one]` Bernstein points for `cascade/v1` (`export_lean_vectors.py:135-137`). Until Phase 2A adds in-Lean Bernstein reconstruction, rename the exported check unambiguously to `cascadeCompCoverTilingOnly` and document that Lean checks cover completeness only on `cascade/v1` while full polynomial positivity is checked on `biquad/v1` and `rational-sos/v1`.
4. **`D0-04` — Align `README.md` with unpublished PyPI state and honest scope:**
   - Remove `python -m pip install dexted-dsp` until PyPI Trusted Publishing is explicitly authorized (replace with `git clone` / `pip install .` per [RELEASING.md](../../project/RELEASING.md#L71-L77)).
   - Qualify landing-page headlines so transfer-only $H_\infty$ checks, WCPG finite-word guarantees, host scalar CMSIS-DSP replays, and rational-domain Lean checks are never conflated.

---

## 2. Target-Locked Execution Profiles (`HW-01`, `HW-02`, `HW-07`)

**Code targets:** Create `src/python/dexted_dsp/io/cmsis_profiles.py` and `src/python/dexted_dsp/certification/verify_cmsis.py`; update `io/cmsis.py`, `io/cli.py`, `action.yml`, and API reference docs.

Do not certify against generic labels such as `"Arm"` or `"Q31"`. Pin the exact upstream implementation revision (`d5717e454fec0337bef114a21f1d2d01d74f2701`, CMSIS-DSP `v1.16.2`), entrypoint symbol, build flags selecting the scalar path, coefficient row layout (including Q15 zero padding), data/state/accumulator widths, intermediate pre-saturation register width, MAC execution order, output conversion, allowed `postShift` set, block-state semantics, and endianness. Re-verify every field directly from upstream C source and compile probes; never infer DSP-extension, Fast, or MVE/Helium behavior from scalar documentation.

| Profile ID (proposed) | Format / Kernel | Exact Numeric & Narrowing Contract | Initial Support |
| --- | --- | --- | --- |
| `cmsis-v1.16.2-df1-q15-scalar` | Q15 DF1, 6-entry padded row (`b0, 0, b1, b2, -a1, -a2`) | 16-bit data, 64-bit `34.30` signed accumulator (`33` guard bits), arithmetic right-shift truncation (`acc >> (15 - postShift)`), **32-bit `int32_t` narrowing into `__SSAT(..., 16)`** (`[-2^31, 2^31 - 1]` pre-saturation check!), then Q15 saturation (`[-32768, 32767]`). Allowed `postShift`: `0..15`. | **Required at `0.5.0`** |
| `cmsis-v1.16.2-df1-q31-scalar` | Q31 DF1, 5-entry row (`b0, b1, b2, -a1, -a2`) | 32-bit data, 64-bit `2.62` signed accumulator (`1` guard bit; wraparound at `\|acc\| >= 2^63` is a hard failure), truncation + wrapping 32-bit narrowing via `uShift = postShift + 1`, `lShift = 32 - uShift`. Allowed `postShift`: `0..30` (`31` excluded: `uShift=32` C UB). | **Required at `0.5.0`** |
| `cmsis-v1.16.2-df1-q15-dsp` | Arm DSP-extension variant (`__SMLALD` / packed MAC) | Pin grouped MAC order and shift/saturate semantics directly from upstream `#if defined(ARM_MATH_DSP)` source; prove those exact operations. | `0.6.x` or later |
| Fast Q15/Q31, Q31 32x64, MVE/Helium | Distinct vendor kernels | Independent arithmetic profiles; **zero** inherited scalar approval. | Research until explicitly qualified |
| F32/F64 DF1/DF2T | Floating-point kernels | Ideal transfer certificate only; FMA contraction, subnormals, FTZ, and compiler flags remain outside finite-word proof until explicitly formalized. | `TRANSFER_ONLY` at `0.5.0` |

Upstream source pins:
- [arm_biquad_cascade_df1_q15.c (`d5717e45`)](https://github.com/ARM-software/CMSIS-DSP/blob/d5717e454fec0337bef114a21f1d2d01d74f2701/Source/FilteringFunctions/arm_biquad_cascade_df1_q15.c)
- [arm_biquad_cascade_df1_q31.c (`d5717e45`)](https://github.com/ARM-software/CMSIS-DSP/blob/d5717e454fec0337bef114a21f1d2d01d74f2701/Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c)

```python
@dataclass(frozen=True, slots=True)
class HardwareProfile:
    profile_id: str
    upstream_commit: str
    entrypoint: str
    coefficient_bits: int
    fractional_bits: int
    accumulator_bits: int
    accumulator_fractional_bits: int
    pre_output_narrowing_bits: int      # 32 for Q15 (__SSAT int32_t arg) and Q31
    quantization: str                   # "truncate" for scalar v1.16.2
    output_overflow_mode: str           # "saturate" (q15) or "wrap" (q31)
    mac_execution_order: tuple[int, ...]
    allowed_post_shifts: tuple[int, ...]
    build_contract: str
```

**Registry & validation rules:**
- Maintain an internal immutable registry (`MappingProxyType`). Never allow user-supplied physical widths or rounding modes under a registered `profile_id`.
- A caller may request a *stricter* limit (e.g., tighter `max_input`, narrower headroom cap) only when it strictly strengthens the profile contract.
- Reject `quantization='round'` for truncating scalar profiles, reject Q31 requested guard bits `> 1`, reject Q15 requested guard bits `> 33`, and reject booleans (`isinstance(x, bool)`), non-finite scalars, empty SOS cascades, out-of-range coefficients, non-zero Q15 padding, and unsupported `postShift` values before calling any solver.
- Keep arbitrary arithmetic exploration (`round`, custom guard bits, `df2`/`df2t`) strictly inside `dexted_dsp.advanced.check_wcpg` under an abstract model that **cannot** produce a `HARDWARE_SAFE` deployment manifest.

---

## 3. Strict Deployment API, Q31 `postShift` Escalation, CLI, and Action (`HW-01`, `HW-06`)

### 3.1 API & Compatibility Migration

Keep `check_filter` and transfer certificates intact for filter design analysis. Never silently reinterpret the legacy transfer-only `verified` flag as physical firmware safety. Introduce an explicit deployment API and level enum:

```python
class VerificationLevel(Enum):
    TRANSFER_ONLY = "transfer_only"
    HARDWARE_SAFE = "hardware_safe"
    HARDWARE_REPLAYED = "hardware_replayed"

@dataclass(frozen=True, slots=True)
class DeploymentResult:
    transfer_verified: bool
    wcpg_verified: bool
    accumulator_verified: bool
    profile_verified: bool
    artifact_verified: bool
    deployment_approved: bool
    verification_level: VerificationLevel
    post_shift: int
    reason: str
    transfer_proof: dict | None = None
    wcpg_proof: dict | None = None
    accumulator_proof: dict | None = None
    manifest: dict | None = None
```

**Strict conjunction rule:** `deployment_approved` is `True` if and only if *all* of the following hold:
1. Supported immutable `HardwareProfile` matches the external policy.
2. Exact represented coefficients pass strict Schur stability and required transfer/mask bounds.
3. Independent WCPG consumer accepts register non-overflow for the bound `max_input` and zero-state contract.
4. Independent accumulator/pre-narrowing consumer accepts all intermediate MAC partial sums and pre-output conversions.
5. Generated header bytes and manifest pass independent round-trip artifact verification.

**Defaults and migration path (`0.4.x -> 0.5.0`):**
- For fixed-point formats (`q15`, `q31`), `export_cmsis_c_header` defaults to `verification_level=VerificationLevel.HARDWARE_SAFE` (requiring an explicit `hardware_profile` or deterministic default scalar profile for that format).
- Requesting `verification_level=VerificationLevel.TRANSFER_ONLY` is explicit, sets `deployment_approved=False`, omits `*_DEPLOYMENT_APPROVED` / `*_WCPG_VERIFIED` macros, emits a clear comment banner stating transfer-only scope, and cannot satisfy `verify-deployment` for hardware release.
- Document the `0.4.x` -> `0.5.0` transition in `docs/project/CHANGELOG.md` and update `verify_official_cmsis_dsp.py` and integration tests so intentional transfer-only comparison fixtures pass `verification_level=VerificationLevel.TRANSFER_ONLY` explicitly rather than relying on silent opt-out.

### 3.2 Automatic `postShift` Escalation for Q31 `2.62` (`HW-06`)

Empirical testing at `50f4ed4` proved that picking only the smallest coefficient-fitting `postShift` causes Q31 to fail accumulator partial-MAC checks (`wcpg_accumulator_wraparound_risk`) on standard scaled EQs (e.g., `eq_scaled` at `max_input=0.5`, `postShift=1`) where lower-precision Q15 passes.

When `post_shift is None` and `verification_level == VerificationLevel.HARDWARE_SAFE`:
1. Start from the minimal coefficient-fitting shift $s_{\min}$ allowed by the profile.
2. Quantize, decode via `from_cmsis_q`, and run transfer + WCPG + exact partial-MAC verification.
3. If Q31 fails *only* the `2.62` accumulator partial-sum bound while register output stays safe, escalate $s \leftarrow s + 1$ (up to a bounded policy cap, e.g., $s_{\min} + 4$, trading 1 bit of coefficient precision per shift for 2x accumulator headroom) and re-run **all** checks (Schur stability, transfer gain, WCPG, and partial-MAC) on the newly quantized coefficients.
4. Record the chosen `post_shift` and escalation rationale in the manifest. If a caller pins an explicit `post_shift`, never silently override it; fail closed.

### 3.3 CLI & GitHub Action Contract

Proposed CLI commands (new `0.5.0` interface, not current commands):

```bash
dexted-dsp export-cmsis preset.json --policy expected_policy.json --manifest main_eq.deployment.json
dexted-dsp verify-deployment main_eq.deployment.json --policy expected_policy.json --output main_eq.h
```

| Outcome | CLI Exit | Output Contract |
| --- | ---: | --- |
| Required proof(s) independently valid at requested level | `0` | Atomically publish approved header and manifest only after re-read verification. |
| Proven violation or candidate fails sufficient safety condition | `1` | No approved artifact; preserve previous generation; distinguish witnessed violation from unproved sufficient bound in `reason`. |
| Invalid request, unsupported policy, disallowed override, or invalid/tampered proof | `2` | No approval; preserve previous generation; diagnostic with exact failure field. |
| Budget/resource exhaustion or unresolved proof | `3` | `UNKNOWN`, fail closed; preserve previous generation. |

**`action.yml` hardening:**
- Expose `hardware-profile`, `wcpg-max-input`, `verification-level`, and `manifest-output`.
- For fixed-point `export-cmsis`, default `verification-level` to `hardware_safe` and reject invalid/boolean-like downgrade strings before invoking any solver.
- Render separate Step Summary fields for `Transfer`, `WCPG/Accumulator`, `Replay` (if run), and `Deployment Approved`.
- Document pinning the action by commit SHA (not mutable `@main`) in downstream firmware pipelines.

---

## 4. Unified Deployment Manifest Built on `io/artifact.py` (`HW-03`, `HW-05`, `HW-07`)

**Architectural unification rule:** Do **not** build a parallel canonical-JSON, hashing, and atomic-publication stack from scratch. Refactor and extend existing primitives in [artifact.py](../../../src/python/dexted_dsp/io/artifact.py) (`_wire.py` canonical JSON, `envelope.py` bounded duplicate-key-rejecting JSON parser, SHA-256 domain separation, and atomic file/bundle publication) inside a new `src/python/dexted_dsp/io/cmsis_manifest.py` + `src/python/dexted_dsp/certification/verify_cmsis.py`.

Define the normative schema `dexted-dsp/deployment/v1` in `docs/reference/`. Retain existing `dexted-dsp/wcpg/v1` readers unchanged for historical proof verification; introduce `dexted-dsp/wcpg/v2` (or a versioned `dexted-dsp/accumulator/v1` certificate) for the new partial-MAC and pre-narrowing obligations.

Illustrative canonical manifest structure:

```json
{
  "schema": "dexted-dsp/deployment/v1",
  "verification_level": "hardware_safe",
  "hardware_profile": "cmsis-v1.16.2-df1-q31-scalar",
  "upstream_commit": "d5717e454fec0337bef114a21f1d2d01d74f2701",
  "sample_rate_hz": 48000,
  "fractional_bits": 31,
  "accumulator_bits": 64,
  "accumulator_fractional_bits": 62,
  "pre_output_narrowing_bits": 32,
  "max_input_integer": 1073741824,
  "allow_int_min_input": false,
  "initial_state": "zero",
  "post_shift": 1,
  "quantization": "truncate",
  "stage_count": 3,
  "coefficient_sha256": "<digest>",
  "policy_sha256": "<digest>",
  "transfer_proof_sha256": "<digest>",
  "wcpg_proof_sha256": "<digest>",
  "accumulator_proof_sha256": "<digest>",
  "header_sha256": "<digest>"
}
```

**Canonical encoding & exact input-bound contract:**
- Deterministic UTF-8 canonical JSON via `_wire.canonical_json_bytes`, explicit key ordering, exact rational strings or bounded integers, domain-separated SHA-256 prefixes, no `NaN`/`Infinity`, no duplicate keys, no silent float-string coercion.
- Represent `max_gain` and `max_input` exactly. Derive the exact signed interval by intersecting the cap `floor(max_input_rational * 2^F)` with the format range with an explicit boolean policy for asymmetric two's-complement `INT_MIN` (`-2^F` vs `-(2^F - 1)`).
- Include stage order, raw coefficient bytes (including Q15 zero padding), shared `post_shift`, sample rate, and any frequency-mask or phase/delay constraints.

**Strict 6-step independent verification order (`verify_cmsis.py`):**
1. Parse the **externally supplied** expected policy first; bound and strictly parse the candidate manifest and attached/referenced proofs before expensive arithmetic.
2. Resolve the immutable `HardwareProfile` and upstream commit; validate `post_shift`, raw coefficient integer bounds, and Q15 padding; independently decode raw coefficients into exact `Biquad` / `Fraction` rows.
3. Recompute domain-separated SHA-256 digests for policy, coefficients, and every proof; confirm every proof binds the identical final represented coefficients, gain cap, input integer bound, profile, initial state, and sample rate.
4. Independently verify transfer, WCPG, and accumulator/pre-narrowing certificates without invoking any producer routine; recompute every required bound and reject missing/reordered/truncated node lists.
5. Reconstruct the canonical C header and compare every byte against the supplied header and its digest. Only then return `deployment_approved=True`.
6. Stage one bundle containing both proofs and header, re-read and independently verify, then atomically replace that one file.

**Hash-cycle & authenticity rules:** The manifest hashes the final header bytes; the header embeds `POLICY_SHA256` and `PROOF_SHA256`, never its own hash or the manifest hash. Document clearly that SHA-256 hashes provide integrity and binding, **not** publisher authenticity (which requires detached signatures or a separately trusted digest).

**Generated C header & optional runtime wrapper contract:**

```c
#define EQ_INPUT_ABS_MAX_INT (1073741824LL)
#define EQ_ALLOW_INT_MIN_INPUT (0)
#define EQ_FRACTIONAL_BITS (31U)
#define EQ_ACCUMULATOR_BITS (64U)
#define EQ_HARDWARE_PROFILE "cmsis-v1.16.2-df1-q31-scalar"
#define EQ_REQUIRES_ZERO_STATE (1)
#define EQ_POLICY_SHA256 "<digest>"
#define EQ_PROOF_SHA256 "<digest>"
#define EQ_DEPLOYMENT_APPROVED (1)
```

Provide an optional, allocation-free C99/C++20 integration header wrapper that zero-initializes state, validates every input integer sample safely (checking `x < -max_int || x > max_int` in `int64_t` so `INT32_MIN` never causes signed `-x` UB), binds the expected profile macro, rejects violating blocks *before* mutating filter state, preserves state across blocks, and requires explicit reset or recertification on coefficient updates. Nonzero initial states never inherit a zero-state certificate.

---

## 5. Profile-Exact Integer Engine and Witness Replay (`HW-04`)

**Code targets:** Create `src/python/dexted_dsp/runtime/fixed_point.py` (and after semantics freeze, `src/cpp/include/dexted_dsp/fixed_point.hpp` + C ABI). Migrate `wcpg.py` witness synthesis and `examples/performance-showcase/common.py` onto the shared engine; keep an explicitly named `unbounded_ideal` mode separate from registered hardware profiles. Keep `verify_cmsis.py` independent from the simulator implementation.

For raw signed coefficients $c_j$ (already stored in profile sign convention: `b0, b1, b2, -a1, -a2`) and signed state/input integers $v_j$:
- Initialize $a_0 = 0$ and step sequentially in `profile.mac_execution_order`:
  $$a_j = a_{j-1} + c_j v_j, \quad j = 1, \dots, 5.$$
- At every step $j$, check the exact mathematical sum $a_j$ against $[-2^{A-1}, 2^{A-1}-1]$ (accumulator width $A = 64$). Flag any excursion as an **accumulator overflow/wrap event** and model finite-width two's-complement wrap via `wrap_signed(a_j, A)` (using checked unsigned arithmetic in C++20 to avoid signed-overflow UB).
- Apply profile shift/conversion:
  - **Q15 scalar:** shift right by `15 - post_shift`, check pre-narrowing value against `[-2^31, 2^31 - 1]` (recording any 32-bit pre-`__SSAT` wrap event!), then apply `__SSAT(..., 16)` to `[-32768, 32767]`.
  - **Q31 scalar:** apply exact `uShift = post_shift + 1`, `lShift = 32 - uShift` bit-merge narrowing into `[-2^31, 2^31 - 1]`, recording any pre-narrowing out-of-range wrap event.

```python
def wrap_signed(value: int, bits: int) -> int:
    mask = (1 << bits) - 1
    sign = 1 << (bits - 1)
    return ((value + sign) & mask) - sign
```

Every execution trace must optionally record per-step exact products, unbounded partial sums, finite-width accumulator values, post-shift raw values, pre-narrowing wrap events, saturation events, and updated states. Every overflow witness must carry stage, sample index, MAC step, exact raw value, allowed interval, input integer sequence, initial state, and `profile_id`, and must be independently checked in the exact integer model. Replay against unmodified upstream CMSIS-DSP C kernels across block splits (including `blockSize = 1`) requires that the arithmetic stays within the defined C domain.

---

## 6. Mathematical Non-Overflow Obligation (`HW-05`, `HW-06`)

Let normalized represented coefficients be $q_i = \text{raw}_i \cdot 2^{s - F}$ with `postShift` $s$ and fractional bits $F$, and let $U_k, Y_k$ be independently certified exact rational upper bounds on stage-$k$ input and output magnitudes ($U_0 = \bar{u}$, $U_k = Y_{k-1}$).

### 6.1 Triangle vs. Exact Per-Partial-Sum Accumulator Bounds

1. **Fast conservative triangle sufficient bound** (sound, cheap, used as fast-path screen):
   $$B_k^{\triangle} = 2^{-s}\left(\sum_{i=0}^{2} |b_{i,k}|\,U_k + \sum_{i=1}^{2} |a_{i,k}|\,Y_k\right).$$
2. **Tighter exact per-partial-MAC WCPG bound** (required when $B_k^{\triangle}$ exceeds the `2.62` limit `2.0`, eliminating unnecessary false rejections on resonant EQs):
   For each sequential MAC index $m \in \{1, 2, 3, 4, 5\}$ in `profile.mac_execution_order`, the partial sum $a_{k,m}[n]$ is itself a linear combination of delayed stage inputs $u_k[n - r]$ and stage outputs $y_k[n - r]$. Compute its exact rational impulse response from $u$ and all upstream/local error sources $e_p$, yielding an independently verifiable bound $B_{k,m}$ strictly tighter than $B_k^{\triangle}$ whenever feedforward/feedback terms cancel in time.
3. **Accumulator & pre-narrowing inequalities (exact rational):**
   - Require $\max_{m=1..5} B_{k,m} < 2^{A - 1 - A_f}$ (strict `< 2` for Q31 `2.62`, guaranteeing integer `|a_j| <= 2^63 - 1`; strict `< 2^33` for Q15 `34.30`).
   - Require the pre-narrowing shifted output magnitude to fit strictly inside `[-2^(N-1), 2^(N-1) - 1]` (guaranteeing zero 32-bit narrowing wrap before Q15 `__SSAT` and zero 32-bit wrap in Q31).
   - Optionally exploit **one-sided truncation error** $e_p[n] \in (-2^{-F}, 0]$ (decomposing impulse response into positive and negative parts $h^+[m], h^-[m]$) to tighten worst-case error enclosures by up to 2x while remaining 100% sound.

### 6.2 Non-Circular Inductive Proof Structure

Prove hardware non-overflow without circularity:
1. Define the **ideal unbounded integer recurrence** with the profile's exact quantizer (`floor` right-shift).
2. In the unbounded model, prove by exact arithmetic that every quantization error satisfies $|e_p[n]| < 2^{-F}$ unconditionally (no overflow assumption needed because the accumulator is unbounded).
3. Compute certified rational WCPG upper bounds for every register, every partial MAC $a_{k,m}$, and every pre-narrowing conversion in the unbounded model.
4. Verify every bound fits strictly within the finite-width hardware intervals.
5. By strong induction on sample index $n \ge 0$ from zero initial state ($x_0 = 0$), prove that every finite-width step produces bit-identical integers to the unbounded model — hence zero accumulator wraparound, zero pre-narrowing wrap, and zero register saturation for all $n \ge 0$ and all admissible inputs.

Distinguish clearly in all outputs: failing a sufficient bound ($B_{k,m} \ge \text{limit}$) reports `condition_failed (sufficient_bound_exceeded)`, **never** claiming a concrete overflow wrap unless an independently replayed witness triggers an actual hardware overflow.

---

## 7. P0 Adversarial Regression Matrix & Acceptance Criteria

Add independent test suites under `dev/tests/integration/`: update `test_cmsis_wcpg_gate.py` and create `test_hardware_profiles.py`, `test_deployment_manifest.py`, `test_fixed_point_profiles.py`, plus CLI and `action.yml` tests.

| Test Family | Required Cases & Expected Outcome |
| --- | --- |
| `INT_MIN` sign asymmetry (`D0-01`) | Valid CMSIS Q15/Q31 with `-a1 = INT_MIN` passes grid alignment and bit-exact witness replay; unrepresentable `-a1 = +2^F` (`a1 = -1.0`, `ps=0`) rejected. |
| Transfer vs. BIBO | Scaled all-pass $H(z) = 0.9(-0.6 + z^{-1})/(1 - 0.6 z^{-1})$: $H_\infty$ passes; full-scale WCPG fails; `max_input=0.4` passes only under explicitly bound policy; C wrapper rejects out-of-policy block before mutating state. |
| Profile immutability (`HW-02`) | Q31 guard bits `> 1`, Q15 `> 33`, `quantization='round'` on scalar profile, unknown profile ID, boolean inputs, `postShift=31` on Q31: all rejected with exit `2` before solver execution. |
| Partial MAC & Q31 escalation (`HW-05`, `HW-06`) | Cancellation fixture `(0.9, 0.855, 0.81, 0.95, 0.9)`: fails full-scale Q31 `ps=0`, passes at reduced input or escalated `postShift`; `eq_scaled` Q31 at `u=0.5` resolves cleanly via `postShift` escalation or per-partial-MAC WCPG; concrete intermediate-MAC range violation confirmed by the integer reference. |
| Q15 `__SSAT` 32-bit boundary (`HW-07`) | Q15 `postShift=15` (`shift=0`) overflow fixture reaching `acc >= 2^31`: reference identifies the first out-of-range narrowing before saturation. |
| Fixed-point endpoints | `INT_MIN`, `INT_MAX`, `postShift=0`, max `postShift`, negative products, intermediate cancellation, nonzero Q15 padding rejection, off-grid rejection. |
| State & block continuity | Zero initial state, nonzero initial state rejected unless separately certified, reset, block sizes `1, 3, 7, 64, 4096` identical to single-pass execution, coefficient mutation rejected without recertification. |
| Manifest & tamper resistance (`HW-03`) | Mutate 1 coefficient bit, stage order, `post_shift`, format, `max_input_integer`, `allow_int_min_input`, profile ID, sample rate, proof node, header byte, or digest; inject duplicate JSON keys or unknown schema version; all rejected; failed publish leaves previous approved generation untouched. |
| Resource & CLI/Action safety | Deep proofs, oversized rationals, NaN/Inf, timeouts, missing policy, invalid action strings, stale header detection, exit codes `0/1/2/3`, and isolated wheel execution. |

**P0 Exit Criterion (`0.5.0`):** Every adversarial family above passes with zero false approvals, sample-for-sample and state-for-state parity against pinned `ARM-software/CMSIS-DSP v1.16.2` scalar Q15/Q31 kernels on all replayed fixtures, unified `artifact.py` manifest binding, and zero paths by which `TRANSFER_ONLY` can emit `deployment_approved=True`.
