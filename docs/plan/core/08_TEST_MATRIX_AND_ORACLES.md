# 08. Core tests, independent oracles, and adversarial validation matrix

[Core specification home](README.md) · [Machine-readable traceability](contracts/requirements.json)

## 1. Test IDs and execution status

The CT entries below are **test specifications to implement**. An existing similar test does not make an ID DONE until the evidence, environment, and assertions for that ID have been reviewed. `tooling/test_core_spec.py` checks the structure of this specification; it does not execute these core tests.

| ID | Input or stimulus | Expected result or invariant | Lane |
|---|---|---|---|
| CT-01 | 0/1/32/33 rows, row with 5/6/7 elements, oversized bytes | Accept only valid 1..32×6 inputs; consume at most limit+1 | PR |
| CT-02 | Infinite iterator, blocking next, float conversion exception | Count bound and hard worker timeout; parent survives; no PASS | isolated |
| CT-03 | ±0, min subnormal, min normal, max finite, NaN/Inf, bool/complex | Preserve finite represented semantics; classify invalid inputs separately | PR/native |
| CT-04 | f32 rounding twice, a0 mismatch, mutation of source ndarray, wrong γ bits | Certified input stays immutable; block precision mismatch | PR |
| CT-05 | Stable Jury interior and ±1 ULP around each boundary | Reject strict equality; agree with independent rational result | PR |
| CT-06 | Constant/linear/convex/concave P, interior vertex, endpoint vertex | Exact quadratic truth; no division by zero | PR |
| CT-07 | Unity γ=1 and nextafter(1), hidden peak γ=2 and nextafter(2) | Fail at equality; pass at the next representable threshold | PR |
| CT-08 | m=1/2/4/8/16/32 dyadic polynomial expansion | Every coefficient agrees with independent Q expansion | nightly |
| CT-09 | Positive common scale or gcd, zero polynomial, trailing zero | Preserve sign and ratio; zero fails the strict condition | PR |
| CT-10 | Bernstein leaf reconstruction, degree 0/1/64 | Exact affine and subdivision identities | PR/nightly |
| CT-11 | P=(3c-1)^2, P identically 0, narrow negative interval | Tangency may return unknown but the oracle fails it; identically zero fails | PR |
| CT-12 | max_depth 0/1/64, node cap boundaries, maxbits/proof cap | Exhaustion yields UNKNOWN_RESOURCE or blocked; no partial PASS | isolated |
| CT-13 | One unresolved frontier and a rejection elsewhere | Record unknown/reject differences under each policy; no false certification | PR/native |
| CT-14 | Bracket upper not found, midpoint unknown, zero gain, display overflow | Preserve valid bounds; distinguish unavailable from partial | PR |
| CT-15 | Cover gap/overlap/duplicate/outside interval/reordering | Reject invalid covers; valid unsorted legacy covers follow a separate policy | PR/fuzz |
| CT-16 | Huge integer/depth/index, duplicate JSON keys, trailing bytes | Enforce limits before conversion; invalid certificate | fuzz |
| CT-17 | Alter caller γ/precision/section order/fs/hash against a proof | Identity mismatch; block deployment | PR |
| CT-18 | Legacy biquad/cascade v1 and inspection v1/v2 golden inputs | Preserve supported legacy semantics | PR |
| CT-19 | Future critical schema, new envelope without optional diagnostics | Block unknown schema; check mandatory scope | PR |
| CT-20 | Optional bounds time out after base certification | Preserve base truth; gate according to the requested policy | PR |
| CT-21 | Payload bit flip/file replacement/concurrent rename after verification | Block mismatch immediately before deployment | integration |
| CT-22 | True-returning producer stub, verifier bypass, cancelled result, empty proof | Zero false deployment passes; detect the actual negative controls | integration |
| CT-23 | Mutable input/cache collision/stale version/cache hit for wrong policy | Recheck binding; no cross-request contamination | nightly |
| CT-24 | f32 Python/native with identical raw inputs and f64 gamma bits | Completed mathematical verdicts agree | matrix |
| CT-25 | Different Python and native early-unknown policies | Zero completed contradictions; show incomplete differences as coverage | matrix |
| CT-26 | Allocation exception, -1/-2/-3/unknown return code, canary buffers | Zero exceptions cross C boundary; only code==1 is positive | native isolated |
| CT-27 | Chunk lengths, 1/2/8 channels, state resume | Bit equality with same arithmetic; detect wrong state | longrun |
| CT-28 | f32/f64/independent runtime on identical input bytes | Apply predefined filter-specific tolerances; unknown tolerance means not evaluated | longrun |
| CT-29 | Stream all 24 records×8 valid filters | 192 terminal cases, 608 filter-hours, all frames and hashes | qualification |
| CT-30 | Inject state reset, shared channels, frame loss, and RNG reset | Demonstrate detector sensitivity and detect each mutation | longrun negative |
| CT-31 | High-Q dwell, impulse tail, nonzero state | Justify settling and tail sufficiency; do not equate H∞ with sample-peak safety | slow oracle |
| CT-32 | JSONL logging and resume through timeout, kill, or full disk | All scheduled slots terminal; no false success marker | isolated |
| CT-33 | ≥30 raw measurements per hardware, precision, and family | Include censoring; attribute setup exclusions and RSS correctly | benchmark |
| CT-34 | 24h×3 and 72h×1 wall-clock queue and worker soak | Measure real runtime and RSS trends; meet recovery targets | qualification |
| CT-35 | Package installation, legacy and new facades, docs smoke | Works without source paths; specify supported configurations | release |
| CT-36 | Audit all oracle-resolved and unresolved seeded corpus cases | False certified=0, ordinary UNKNOWN≤0.1%, missing rows=0 | qualification |
| CT-37 | SOS stationary polynomial identities, endpoints, repeated roots | Include all real roots; enforce degree ceiling; handle flat case separately | extension |
| CT-38 | Tied maxima, zero numerator, D interval crosses 0 | Keep ties; refine or mark unresolved | extension |
| CT-39 | Native proof length query, short buffer, concurrent requests | Bounds-safe output and validation by Python consumer | extension |
| CT-40 | Native proof overflow, unsupported ABI or version | Never pass on partial proof; retain legacy ABI | extension |
| CT-41 | Interval recurrence, rounding/FMA/FTZ model, state bounds | Check conservative enclosure and assumptions; mark unsupported configurations UNSUPPORTED | research |
| CT-42 | Directed acos/pi conversion, c≈±1, interval monotonicity | All Hz endpoints round outward; lack of convergence means uncertified | research |

## 2. Correctness denominators and verdict comparisons

For each case, record `oracle_truth`, `producer_math`, `producer_execution`, `consumer`, `deployment`, and `expected_control` separately. Distinguish valid oracle passes and failures, expected invalid inputs, unresolved oracles, producer unknowns, timeouts, and not-run cases. The dataset ledger must retain every scheduled ID even when a mismatch assertion terminates the program.

Evaluate zero false certifications and 100% verifiable positives together. Classifying every ordinary case as unknown may preserve correctness safety, but it fails the availability target. Show stress unknowns in a separate table rather than hiding them in ordinary-cohort statistics.

## 3. Independence levels

L1: The producer and a separate Fraction consumer use different representations within the same project. L2: A separate QQ root-count oracle uses a different algorithm without importing shipping helpers. L3: An outside organization checks source and input digests, reproduces results, and reviews the mathematics. Internal logs alone do not establish L3.

Numerical f64 lanes and very dense frequency grids are reference values. Even at high precision, do not call them exact truth without enclosures and complete root accounting. Record ORACLE_UNRESOLVED if the oracle exceeds its budget; a required unresolved case prevents the release gate from passing.

## 4. Metamorphic and counterexample axes

Test addition of an identity section, section permutation, exact positive common scaling, safe gain scaling, precision-explicit round trips, true identity cascades, and exact cancellation. Permuting sections preserves ideal transfer gain but changes runtime state and serialized identity. Exact cancellation of an unstable pole still fails under the section-stability rule.

Positive coefficient-gcd normalization preserves the sign of P. Independently scaling N and D can change the ratio; include it as a negative mutation. Do not assume increasing the number of bisections always produces a stronger verdict under a time limit. A previously proven positive turning negative under the same deterministic resource model is a defect.

## 5. Separate CI from formal validation

PR: Small analytic boundary, golden, parser, and coverage fixtures. Nightly: 50,000 seeded cases, bounded fuzzing, and m≤16 differential tests, starting with parts that need no external data. Weekly: m=32, a core-linked 6×30-minute pilot, and the full native matrix. Release: accounting for resolved and unresolved cases in the 100,000-coefficient plan, 192 full runs, real data, wall-clock soak, and external audit.

Do not flatten these results into a filter count or a “total tests passed” number. A green plan audit does not mean CT-29 or CT-34 ran. Disabled, skipped, and unsupported tests are not passes; the release approver must block release if a mandatory lane is missing.
