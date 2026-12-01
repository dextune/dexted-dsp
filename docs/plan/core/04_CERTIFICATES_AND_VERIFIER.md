# 04. Certificate protocol, independent consumer, and deployment approval

[Core specification home](README.md) · [Function design](03_PYTHON_IMPLEMENTATION.md)

## 1. Versioning strategy

Preserve the meaning of `dexted-dsp/biquad/v1`, `cascade/v1`, `inspection/v1`, and `inspection/v2`. The new byte-bound production envelope has the **proposed** name `dexted-dsp/verification-envelope/v1`. Do not give the existing inspection/v2 payload a new meaning. The new parser uses an explicit compatibility adapter to read legacy payloads.

A native API result of 1 or a Python report with certified=true is not a proof. Signature or hash verification does not substitute for integer or rational mathematical verification. Conversely, even a mathematically valid proof cannot authorize deployment for an unapproved product artifact or policy.

## 2. Wire fields and canonical encoding

| Field | Representation and owner | Check |
|---|---|---|
| schema/model | Fixed strings; strict-gain/fixed-real-SOS | Block unknown versions and unsupported models |
| precision/rows_bits | 8 lowercase hex digits for f32, 16 for f64; caller supplied | Ordered 6 columns, exact bits for a0=1, finite values |
| gamma_bits | 16 raw binary64 hex digits; caller supplied | Positive, finite, strict=true; not dB |
| sample_rate_bits | binary64 or null; caller supplied | If present, positive and finite; binds scope metadata |
| artifact_sha256/policy_sha256 | Original deployment bytes and approved policy | Never trust values in the proof in place of caller policy |
| producer_build/verifier_build | Version, source/binary SHA, and algorithm revision | Check cache-reuse policy and allowlist |
| claim/witness | Typed claim and bounded exact data | Independently reconstruct and verify each |
| execution/telemetry | Stage counts, limits, and durations | Separate from mathematical evidence; cannot override deadlines |
| optional_diagnostics | bounds/region/display | Record extension ID and verification status separately |

Canonical envelope bytes use UTF-8, ASCII keys, sorted keys, compact separators, and finite integers, strings, booleans, or null. Binary floats are raw hex, not JSON numbers. Reject duplicate keys, a BOM, nonfinite constants, unknown critical fields, excessive nesting or length, and trailing garbage. This is a **project-specific encoding**; do not claim RFC canonicalization compliance without verification.

Arbitrary-precision integers inside the proof use signed hex strings in the new envelope. An integer's canonical form is `0`, nonzero hex with no sign, or `-` followed by nonzero hex. Leading zeros and negative zero are forbidden. Raw floating-point bit strings are a **different type** whose fixed width permits leading zeros. Mathematical -0 equals 0, but raw floating-point -0 remains distinct from +0 in the artifact.

## 3. Parser and verifier order

The order is: input byte cap → JSON nesting and token preflight → duplicate and type checks → integer string length checks → bounded conversion → caller identity comparison → repeat section Schur checks → independent polynomial expansion → proof certificate verification. Do not fully parse a 4MiB proof before discovering that a field contains millions of digits. Do not call `sys.set_int_max_str_digits(0)` globally. Handle legacy oversized decimal fields under default safety limits, or seek approval for a separate bounded chunk converter.

Caller Limits determine the new proof verifier's budget. A proof request for max_nodes=100000 is not itself an execution budget. The consumer retains a separate rational expansion instead of using producer helpers, and the external oracle is a third implementation.

## 4. Allowed witness types

**CERTIFIED_BIQUAD:** Recompute the rational Jury and quadratic decision on caller coefficients. A witness supplied in a new envelope must match the exact values for the same input. This differs from the legacy verify_biquad policy, which does not compare all informational witness fields.

**CERTIFIED_SOS_COVER:** A list of dyadic t-intervals specified by `(index,depth)`. Require 0≤k<2^d for every index and a depth within policy. After sorting, require the first lo=0, each next lo equal to the preceding hi, and the last hi=1. Reject gaps, overlaps, duplicates, overflowing shifts, and excessive leaf counts. Affinely map each leaf to c and check that every rational Bernstein coefficient is >0. Checking leaf positivity alone is not sufficient; also check cover topology.

**REJECTED_STABILITY:** Recheck the original section index, the number of the failed Jury expression, and its exact value. A cancelled pole does not change the original section rule.

**REJECTED_GAIN_DYADIC:** A point c=-1,0,1 or a general rational point, with an exact `P(c)≤0` witness. Equality at γ is a rejection. A point outside [-1,1] makes the witness itself invalid.

**REJECTED_GAIN_ALGEBRAIC / Future:** Use a root isolation or root count proof to demonstrate an exact P-root in the closed band. Do not retry indefinitely after rational point evaluation fails to find equality. Block unsupported witness types as `UNSUPPORTED_WITNESS` and accurately retain the existing UNKNOWN.

## 5. Deployment approval truth table

| Producer | Execution | Verifier | Bytes and policy | Deployment |
|---|---|---|---|---|
| certified | completed | valid | match | Allow only after the additional approval-policy check |
| certified | completed | invalid | match | Block: certificate inconsistency |
| certified | completed | timeout/not_run | match | Block: verification incomplete |
| certified | cancelled/error | any | any | Block: execution incomplete |
| rejected | completed | rejection valid/unsupported | any | Block; record the verification level of the violation evidence separately |
| unknown | completed/timeout | any | any | Block: unresolved |
| any | any | any | mismatch | Block: stale/tampered artifact |
| null | invalid_input | not_run | any | Block: outside the domain |

A verified base decision can remain valid when a new diagnostic is unknown. If customer policy requires certified bounds or a certified peak region, however, an incomplete diagnostic blocks deployment. A policy change from optional to mandatory requires a new hash and gate review.

## 6. Golden tests and migration verification

Freeze cases for acceptance, rejection, forgery, and precision mismatch in past v1/v2 proofs. Legacy readers retain previously supported behavior; new writers emit only the new envelope. A reader that does not know a new version must not ignore unknown fields and accept the result. When an `n+1` verifier rechecks an `n` receipt, document whether source and policy are compatible.

For each new serialized schema, golden tests must contain canonical bytes, the expected digest, and the expected consumer verdict. Schema validation does not count as mathematical proof verification. Use a separate attestation layer for publisher identity if needed; do not call a self-computed hash a signature.
