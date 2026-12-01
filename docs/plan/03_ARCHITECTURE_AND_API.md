# 03. Product architecture, API contract, and deployment binding

[Plan home](README.md) · [Core proof obligations](02_MATHEMATICS_AND_CORE.md)

## 1. Proposed architecture

```text
Customer design tool / external DSP library
  → export adapter: normalize, quantize, and fix the section order
  → immutable coefficient artifact + product policy
  → input validation → isolated exact core worker
  → independent proof verifier → policy decision
  → atomically save proof, diagnostic report, and provenance
  → confirm bytes and hash just before deployment → pass coefficients to the existing engine
```

General signal processing remains in the customer's SciPy, native, or embedded engine. Dexted participates only in coefficient approval. Longer audio does not require recertifying unchanged coefficients per sample. Recertify when coefficients, policy, certification implementation, or model scope changes.

## 2. Module boundaries and implementation work

| Area | Existing evidence | Industrial work needed | Forbidden dependency |
|---|---|---|---|
| Coefficient model | `model.py`, `from_sos` | Bounded iterables, normalization contract, serialization round-trip | Making the oracle a required runtime dependency |
| Exact predicate | `biquad.py`, `cascade.py` | State and budget telemetry, cancellation wrapper | Using numerical grids for favorable decisions |
| Proof consumer | `verify.py`, inspection verifier | External input bounds, change detection, independent review | Trusting only the producer's internal success flag |
| Inspection and report | `inspection.py`, CLI | Separate core verdicts from optional gain-bound work | Changing verdicts based on display values |
| Native facade | `src/cpp/include`, C ABI | ABI, errors, allocation and threading contracts, artifact checks | Propagating C++ exceptions through the C boundary |
| Integration adapter | New work package | Transform product exports and bind final bytes | Silently modifying a user's filter |
| Evidence store | New work package | Immutable content-addressed storage and retention policy | Uploading sensitive customer data without permission |

Set names for new directories during work-package implementation. A new row does not indicate that the API already exists.

## 3. Public status model

Preserve `certified/rejected/unknown` and CLI exit codes 0/1/2/3. Add a machine-readable reason to extended reports without changing the meaning of v1 certificates.

| Mathematical or execution status | Deployment | User-facing explanation |
|---|---|---|
| CERTIFIED + VERIFIED + INPUT_MATCH | Only if product policy approves | Certification applies only to the supplied representation and proposition |
| REJECTED_GAIN | Block | Strict gain condition not met; provide an exact witness where possible |
| REJECTED_STABILITY | Block | Identify the section that violates the denominator stability policy |
| UNKNOWN_RESOURCE_LIMIT | Block | Identify the time, node, depth, or memory limit reached |
| INVALID_INPUT / UNSUPPORTED_POLICY | Block | Format or supported-contract mismatch; not a mathematical FAIL |
| INVALID_CERTIFICATE / INPUT_MISMATCH | Block | Invalid certificate or coefficients different from the deployment target |
| INTERNAL_ERROR / CANCELLED | Block | Failure record, reproduction ID, and exception/cancellation boundary |

Do not use object truthiness such as `if report:` to approve a filter. The upper-layer gate checks `certified is True`, verifier success, policy equality, and payload hash equality explicitly. UNKNOWN does not establish a bad filter.

## 4. Input and output contracts

Input includes section count, coefficient order `[b0,b1,b2,a0,a1,a2]`, deployment precision, sample-rate metadata, strict gain threshold, stability policy, budget profile, and product artifact identity. Check finiteness and preserve the final deployment binary representation. Sample rate gives units to frequencies and is bound to the report; it does not change full-band gain for the same normalized transfer function.

Output includes schema_version, input_digest, coefficient artifact hash, verdict/reason, producer/verifier build identity, proof, optional bounds, resource telemetry, scope exclusions, and timing. Decide how verifiers handle any new certificate fields before adding them. Conservatively reject unsupported future schemas.

Distinguish linear gain from dB. State units in CLI options and reports so a value of `6` cannot be mistaken for 6 dB. For certification after a dB-to-linear conversion, preserve both the represented floating-point threshold and the request, and explain the boundary. Do not round favorably without justification.

## 5. Certificates are not signatures

The `input_digest` binds data. Anyone can recompute the hash, so it does not establish issuer identity. Mathematical proof checking, file integrity, and supply-chain signing or attestation are separate layers.

A valid proof does not authorize the consumer to trust a policy gain limit taken from the certificate. Supply the approved threshold, deployment coefficients, and precision independently. Do not accept a report merely because it says verification succeeded.

## 6. Atomic deployment and TOCTOU defense

1. Freeze the final coefficient payload and hash its raw bytes with SHA-256.
2. Certify the actual values decoded from that payload and provide the same external inputs to the independent verifier.
3. Write proof, policy, and artifact identity to a temporary path; rename or commit atomically only on success.
4. Read the coefficients back from the actual firmware or preset and compare the hash.
5. Reuse a cached proof only for an identical proposition, precision, policy, and core build.
6. Invalidate the proof and recertify after replacement, reordering, normalization, or rounding.

Do not use last-writer-wins when jobs target the same filename. Partition locations by run ID, product ID, and hash. Interrupted jobs may leave an incomplete marker, never a successful release marker.

## 7. C++ and embedded boundaries

Freeze supported compilers, architectures, endianness, exception settings, ABI versions, and float32 layout in a matrix. Cross-check denominator stability policy against Python. Preserve native statuses such as `-1/-2/-3/0/1` without information loss in wrappers.

Do not advertise the f32 native predicate and f64 Python API as sharing a precision or performance contract. Do not derive speedup by dividing native batch time by Python one-shot timing. A real-time-safe API claim requires separate proof or measurements of allocations, bounded execution, locks, and worst-case latency; the first certification worker makes no such claim.

Native proof serialization is a follow-up objective. v1.0 can deliver usable certification by generating and verifying certificates in Python and checking the actual deployed f32 bytes.

## 8. Test adapter contract

Design the separate long-duration processing adapter with `prepare(coefficients, precision)`, `process_block(input, state)`, `flush_tail`, `export_state`, and `implementation_identity`. These are **proposed interfaces**, not current library APIs. Keep their docs and implementation separate.

For a customer engine, record output hashes, state extrema, NaN/Inf counts, chunk-boundary differences, cancellation, and coefficient transitions. Include a negative control that incorrectly resets state each block. Calling `scipy.sosfilt` twice tests state continuity, not independent algorithms ([S02](11_SOURCES_AND_BASELINE.md#s02)).

## 9. Operational telemetry

Collect request_id, coefficient_hash, policy_hash, library_build, elapsed_core_ms, elapsed_verify_ms, nodes, depth, proof_bytes, worker_peak_rss, verdict, reason, and retry_count. Do not send raw audio or full customer design parameters by default. Confirm that CPU use stops after cancellation.

## 10. Definition of done

Test types, exceptions, statuses, limits, and compatibility for every public entry point. From a clean installation of the actual release artifact, pass the example → certificate → verify → deployment hash workflow. Do not allow accidental imports from the source tree to satisfy the check.
