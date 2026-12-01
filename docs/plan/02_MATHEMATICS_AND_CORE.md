# 02. Mathematical correctness, core engineering, and independent verification

[Plan home](README.md) · [Test protocol](05_TEST_PROTOCOL_AND_ORACLES.md)

## 1. Exact certification proposition

For a fixed real-coefficient SISO transfer function, verify strict Schur stability of every SOS denominator and `sup_{ω∈[0,π]} |H(e^{jω})| < γ`. Require `γ>0` and interpret the supplied binary32 or binary64 coefficients as exact real values. This does not certify the safety of every output computed with float32 arithmetic.

The supremum is frequency-response gain. Under appropriate stability and zero-initial-state conditions it is related to energy gain, not a sample-peak clipping limit for arbitrary input. A gain below 1 does not imply that every output sample is smaller than the original peak. Nonzero-state transients, internal-state overflow, and inter-section gain need separate analysis.

## 2. Current implementation and proof obligations

Use the [biquad proof](../research/proofs/biquad.md), [cascade proof](../research/proofs/cascade.md), [coefficient model](../../src/python/dexted_dsp/filters/model.py), and [cascade code](../../src/python/dexted_dsp/filters/cascade.py) as regression references.

| ID | Obligation | Check | Evidence |
|---|---|---|---|
| M-01 | Certify actual bits after precision conversion | Hex and binary dumps; round-trip at each precision | Coefficient-binding tests |
| M-02 | Preserve strict denominator-stability inequalities | Exact Jury criteria; independent boundary and pole checks | Sign and equality test matrix |
| M-03 | Expand the squared-response polynomial exactly | Compare every coefficient to an alternate expansion | Property regression |
| M-04 | Decide biquad polynomial positivity completely | Endpoints, interior vertex, multiple roots, constants | Rational reference comparison |
| M-05 | Use a sufficient condition for every SOS Bernstein leaf | Check the dyadic interval transform and coefficient positivity | Verifiable cover |
| M-06 | Cover the whole interval with the leaves | Tamper with gaps, overlaps, depths, and endpoints | Independent verifier rejection tests |
| M-07 | Never promote UNKNOWN to CERTIFIED | Zero and minimal budgets, interruption, retry | State-transition tests |
| M-08 | Bind rejection to a counterexample | Exact rational gap ≤0 at a witness, or instability evidence | Rejection-witness plan |
| M-09 | Keep approximate displays out of decisions | Perturb Hz or float display while separating exact proof data | Schema tests |
| M-10 | Do not break older certificates during core refactors | Bidirectional checks against existing v1/v2 fixtures | Compatibility matrix |

## 3. Input semantics and boundaries

NaN, infinity, booleans or strings disguised as numbers, complex input, unnormalized a0, empty arrays, too many sections, and invalid gamma are invalid inputs. Check maximum length for generators and iterators too. Investigate whether eager paths such as `tuple(sections)` accept external infinite generators or very large inputs; public entry points should consume no more than the limit plus one item.

Distinguish mathematical equality of `+0/-0` from byte-level binding. The default v1.0 contract binds deployed bits and freezes normalization behavior by schema and version. Never use epsilon to turn strict `<` into `≤`, or give an equality case a passing margin by rounding.

Make float32 rounding explicit and diagnose differences between defaults, deployment precision, and verification precision. Normalizing a0, reordering sections, or scaling coefficients changes the deployed representation; record the transform and recertify. Require every section to be stable even if cancellation hides an unstable pole in the complete transfer function.

## 4. Three forms of independent verification

### 4.1 Independent algorithmic oracle

Keep a separate implementation using SymPy rational polynomial root counting and isolation ([S04](11_SOURCES_AND_BASELINE.md#s04)). Expand `γ²D(c)-N(c)` independently, then determine roots and sign on the closed interval `[-1,1]`. Do not import the shipping Bernstein helpers into the oracle. Include repeated roots at the boundary and roots at interval endpoints.

The oracle also has finite resources. Log a timeout as `ORACLE_UNRESOLVED`; exclude it from the success-rate denominator of cases with known truth, but retain it in the original dataset and unresolved totals. A release-required case is not passed until an expanded-budget exact solver or a manual proof resolves it.

### 4.2 Certificate-consumer verification

An independently expressed rational verifier rechecks the coefficients, threshold, and proof cover. Calling the producer again is not independent verification. Store producer verdict, verifier verdict, and oracle truth separately. Agreement across all three is tool cross-validation, not an external human audit.

### 4.3 External mathematics and implementation review

Provide the external reviewer with the proposition, domain, source snapshot, unresolved boundaries, resource limits, adversarial fixtures, oracle design, and known defects. At least one DSP, numerical, or formal-verification specialist reviews the key obligations; a code reviewer other than the author checks the implementation and verifier assumptions. Record conflicts of interest, compensation, and scope. Confirmation that tests ran is not a mathematical proof audit.

## 5. Core priorities

**P0:** Freeze state handling, input binding, consumer limits, and reproducible verification first. Before performance refactors, freeze golden proof objects and the oracle cross-check.

**P1:** Evaluate polynomial GCD reduction, scale cancellation, caching repeated work, per-section early stability checks, and fast sufficient conditions. Every fast-path `certified` result must pass the same consumer. Use float64 estimates only to guide the split order, never for a final positive verdict.

**P2:** Add exact failure witnesses and diagnostics, separate inspection and decision-only costs, isolate batch jobs by process, and define reproducible native arithmetic boundaries. Move unnecessary peak-bound refinement out of the decision path and use distinct API and artifact names so cost comparisons are honest.

## 6. Resource budgets and mathematical status

| Layer | G0 proposed default | On exhaustion | Prohibited response |
|---|---|---|---|
| Input parser | 128 KiB, at most 32 SOS, depth and number-length limits | INVALID_INPUT / UNSUPPORTED_POLICY | Truncate and ignore the remainder |
| Proof parser | 4 MiB, individual integer-string and cover-size limits | INVALID_CERTIFICATE | Disable global parser limits |
| Core worker | 5 s / 256 MiB; 50,000 nodes, depth 64 | UNKNOWN_RESOURCE_LIMIT | Present an exhausted budget as a mathematical counterexample |
| Extended offline queue | Explicitly authorized 30 s / 1 GiB profile | UNKNOWN or a conclusive result | Silently increase the default budget |
| Exact oracle | Separate bounded worker and slow queue | ORACLE_UNRESOLVED | Treat UNKNOWN as a ground-truth PASS |

Calibrate integer-size and resource limits with actual worst-case fixtures at G0/G1. If policy rejects an otherwise valid representable proof, report an explicit policy error rather than adding a bypass. An external hard timeout must be able to kill the worker while leaving the parent alive and without leaving a success file.

## 7. Separate proofs before expanding scope

Whole-SOS peak location differs from gain positivity. Individually stable intervals do not prove the stability of stateful filter switching. Internal overflow also differs from output gain. Any finite-precision guarantee needs a separate specification for the arithmetic model, rounding, FMA/FTZ/DAZ, initial state, input bounds, intermediate-state bounds, and error accumulation.

Keep the OpenAI/math connection as a research track. Integrating an unneeded theorem must not delay core correctness or customer validation.

## 8. Definition of done

Link each M-ID to tests, proof location, and a reviewer. Oracle disagreements must be zero. Do not close G2 while any release-required case remains unresolved. For boundary and resource-limited cases, UNKNOWN is an honest result, not automatic approval for deployment.
