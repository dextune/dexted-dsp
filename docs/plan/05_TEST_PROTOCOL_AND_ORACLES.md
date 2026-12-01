# 05. Layered test protocol and independent oracles

[Plan home](README.md) · [Dataset strategy](04_DATASET_AND_LONGRUN.md)

## 1. Execution order

`Verify manifest and license → freeze inputs → compute oracle truth → cross-check core and consumer → run the real DSP adapter on long inputs → inject deployment-gate faults → run operational soaks → calculate statistics → seek independent reproduction`.

Keep each stage's evidence separate. An oracle failure must not remove a case from the result data. Record plan version, fixture hash, source SHA, dependency lock, binary build, host, arithmetic settings, command, seed, UTC start/end times, raw observations, exit status, and incomplete status. For a subset, record selected IDs and the selection rule.

## 2. Coefficients and mathematical tests (A)

| ID | Case or stimulus | Expected behavior | Failure evidence |
|---|---|---|---|
| A-001 | Safe dyadic biquad, ample gain margin | Core CERTIFIED, consumer true, exact oracle PASS | All three outcomes, input, and proof |
| A-002 | Existing hidden peak and shifted peak variants | Exact FAIL or justified UNKNOWN even if a fixed grid misses it | Peak witness and grid settings |
| A-003 | Exact unity/equality and gamma ±1 ULP | Reject equality under a strict limit | Rational threshold and minimum |
| A-004 | Stability boundary `a2=±1`, Jury endpoint=0 | Reject instability, regardless of gain | Failing section and exact inequalities |
| A-005 | Cascade with compensating gains | Do not over-reject based on individual section gain | Overall gap polynomial and oracle |
| A-006 | Unstable section canceled in the total transfer function | Reject under per-section stability policy | Before/after cancellation |
| A-007 | f64 design differs from f32 export | Certify the actual export only | Raw hex and rounding recipe |
| A-008 | Nonboundary 1–16 SOS across many families | Agree with truth and assess ordinary UNKNOWN target | Denominators and unresolved counts per family |
| A-009 | 17–32 SOS, high order, or large rationals | Respect time and memory caps | UNKNOWN reason, nodes, and RSS |
| A-010 | Tampered proof cover: gaps, duplicates, depths | Consumer false | Original and mutated proof hashes |
| A-011 | Modified gamma, fs, precision, or input hash | Reject a mismatch with external expectations | Changed field and status |
| A-012 | NaN, Inf, complex, nonunit a0, or oversized input | Clear invalid status; protect worker | Resource and parser logs |
| A-013 | Interpolation, normalization, or section reordering | Detect changed artifact and recertify as needed | Transformation chain |
| A-014 | Legacy v1/v2 proofs with the same inputs | Documented compatibility or a clear unsupported status | Compatibility matrix |
| A-015 | Native f32 versus Python exact f32 | Same policy and decisions; preserve error codes | ABI, build, and coefficient hashes |

### Oracle truth and observed results

For valid cases with known truth, `truth=FAIL & verdict=CERTIFIED` is an unsafe false accept; `truth=PASS & verdict=REJECTED` is an incorrect mathematical rejection. `truth=PASS & verdict=UNKNOWN` is an incomplete decision. Block deployment for safety, but do not count this as a false rejection. Count the policy-level safe-block rate separately.

Exclude invalid inputs from the valid-filter accuracy denominator. Do not assign unresolved oracle cases to success or failure. Keep unexecuted cases as NOT_RUN. Successful subsets do not establish that all 100,000 cases passed.

## 3. Independence, regression, and fuzzing

Audit imports so the oracle does not reuse producer polynomial helpers. Keep SymPy exact QQ root counting as the primary oracle and analytically known families as secondary oracles. Floating-point grids and fixed-precision `mpmath` are diagnostic cross-checks, not final truth without interval or exact-sign evidence.

Reduce each counterexample to a minimal regression fixture and keep the original hash. Quarantine failures rather than deleting them. Separate malformed-input fuzzing from mathematical coefficient fuzzing; the initial operations target is 50,000 cases per night. Track costly high-order cases in a slow lane outside the fixed nightly budget. Do not reduce representation merely because performance looks worse.

## 4. Long-duration signal tests (B)

### 4.1 Test matrix

Process every frame of at least 24 synthetic and 20 authorized field records. Use at least one ordinary, high-Q, cascade compensation, and large-internal-state filter per record. The full Cartesian product is not always required; freeze pairwise coverage and the mandatory full runs of risky combinations in advance.

Cover f32/f64, original sample rates and approved resampled variants, and blocks of 1/127/128/129/255/256/257/1024/4093/65536 frames. If tiny blocks for 24 hours are too costly, define separate short boundary and long variable-block experiments. Never label short boundary evidence as 24-hour tiny-block processing.

### 4.2 What to preserve

Preserve filter state across blocks, isolate channel state, and retain the absolute sample index, clock/gap metadata, and transformed coefficient artifact hash. Separate exact initial rest from arbitrary nonzero-state tests. Log removed warmup and tail lengths and their purpose. A reported full-file count includes any warmup or tail actually processed.

### 4.3 Metrics

Record input, output, and internal state peak/RMS; NaN, Inf and overflow counts; subnormal observations; f32 versus f64 error; high-precision window error; chunk invariance; missing/duplicate frames; last frame index; and raw input/output hashes. A maximum measured over a fixed window does not estimate the whole-run maximum.

Do not apply a uniform `1e-6` tolerance arbitrarily. Predeclare appropriate ordinary/reference tolerances and distinguish relative, absolute, and energy errors for high-Q or ill-conditioned cases. Define an absolute floor before testing if near-zero reference outputs inflate relative error. Do not relax tolerances after seeing results.

The bootstrap's `3e-6` regression cap applies only to its two dyadic reference sections; it is not a general industrial accuracy standard.

### 4.4 Required negative controls

Inject defects: reset state to zero per block; share channel state; skip or duplicate one frame; mislabel precision; and use a stale coefficient hash. Passing clean inputs is not credible if the checker misses these known defects.

Pair peak dwell with an off-peak control to exercise a narrow resonance. Low output in a short sweep does not imply a small full-band maximum. If a renderer clips or is nonlinear, document what can actually be compared to the ideal LTI reference.

## 5. Operational durability tests (C)

Input duration differs from elapsed wall time. Processing 24 hours of signal in 10 minutes is 24 hours of material coverage and 10 minutes of execution. Measure worker soak with a monotonic wall clock.

| ID | Scenario | Required result |
|---|---|---|
| C-001 | Three 24-hour continuous job queues spanning several families | No hangs, leaks, or missing jobs |
| C-002 | 72-hour final release-candidate soak | No unexplained sustained growth after baseline; clean shutdown and resource recovery |
| C-003 | Kill/restart worker mid-job | Incomplete proof cannot mark a successful release |
| C-004 | Hard timeout, memory cap, or cancellation | Preserve UNKNOWN or execution error; next job runs normally |
| C-005 | Disk full, permission failure, or corrupt report | Fail atomically; do not contaminate earlier successes |
| C-006 | Parallel requests, matching names, or duplicate jobs | Enforce idempotency and collision policy; do not mix artifacts |
| C-007 | Coefficient replacement after certification or stale cache | Block on a predeployment hash mismatch |
| C-008 | Rollback, version change, or older schema | Follow the compatibility table; no silent reinterpretation |

Measure retained RSS periodically after a 30-minute warmup. A single high-water increase does not prove a leak. Examine slope, post-job steady state, allocator reuse and retained objects. The proposed gate pauses for investigation if idle-after-job growth exceeds `max(32 MiB, 5% of baseline)` or increases persistently. Document the cap and reclamation policy for justified caches.

## 6. Separate correctness from timing

Keep SymPy truth calculation, waveform generation, and tracemalloc outside timing loops. Name end-to-end timing separately when it includes startup, file reads, or conversion. The long-run tool's elapsed time includes synthesis, hashing, and three numerical lanes; it is not Dexted latency.

Thirty repetitions are a minimum microbenchmark unit, not independent cases. Nine inputs repeated 30 times yield 270 timing observations over nine unique inputs, not 270 truth decisions. Compute accuracy per unique coefficient/policy pair.

## 7. Stop and rerun rules

Keep recording independent cases after an individual failure when safe, but isolate process-level unsafe conditions. Write append-only JSONL or atomic case files and summarize expected, completed, failed, unknown, and not-run counts. Preserve the first failure even when a retry succeeds. Do not label a case flaky without investigation.

## 8. Definition of done

Link every required A/B/C case to its plan ID and evidence. Detect the injected faults and reproduce the results from the same commit. Pending external review or field-data gates preclude full industrial approval.
