# 03. Python core implementation by file and function

[Core specification home](README.md) · [Algorithms](02_ALGORITHMS_AND_INVARIANTS.md) · [Budget contract](contracts/budgets.json)

## 1. Layers and dependency direction

Retain the current `model → biquad/cascade → inspection` sequence. Proposed external-input boundaries use new `request.py`, `budget.py`, `worker.py`, `envelope.py`, and `gate.py` modules. The core does not depend on SciPy, SymPy, or NumPy. Put oracle and signal-processing adapters only in `dev/tools/` and `dev/tests/`. Report generation may call the producer, but the independent proof checker must not reuse its verdict.

**The names and signatures below are draft implementation contracts, not public APIs that can be imported today.** Review the names and API and verify golden compatibility before release. Do not present new function names as runnable examples in documentation smoke tests.

## 2. Data structures

`CoefficientArtifact` stores `precision`, raw hex for ordered six-column rows, the raw payload digest, the a0 policy, and normalized real values in an immutable tuple. Make an owning copy so that the certified input cannot change if a caller later modifies an ndarray or view. Preserve precision and source bit width even when f32 values are stored in a float64 wrapper.

`CheckRequest` contains the artifact, a finite positive binary64 γ, strict=true, optional sample_rate metadata, budget_profile, the requested output (decision/proof/bounds), and the caller's policy ID. The caller supplies policy and artifact identity; never take them from the report.

`CheckResult` contains `math_status`, `execution_status`, `reason`, `proof_status`, `identity_status`, `core_build`, `telemetry`, and optional proof and bounds. math_status is certified, rejected, unknown, or null. invalid_input gives a null mathematical status; cancelled and timeout give unknown. Make `__bool__` raise TypeError. `.deployment_allowed` remains false until verifier, policy, and bytes are checked.

## 3. Input and preparation functions

| File or function | Input → output | Algorithm and exceptions | Acceptance tests |
|---|---|---|---|
| New `request.py: bounded_take(values, limit, field)` | iterable, int → tuple | Call next at most limit+1 times; excess is INVALID_INPUT, next exceptions have a distinct reason, and a hanging next is stopped by the worker timeout | CT-01,02 |
| Existing `model.py: Biquad.from_coefficients` | 5 values → Biquad | The new adapter validates numbers before the call; round to f32 once; manage regressions for max+1 wrapping in a separate helper | CT-03,04 |
| Existing `model.py: from_sos` plus new `parse_sos_payload` | bytes/rows → artifact | Check the 128KiB byte limit before bounded row and section parsing; reject a0 !=1, NaN, complex, bool, and string | CT-01–04 |
| New `request.py: freeze_request` | artifact, policy → CheckRequest | Copy before hashing; read γ from bits, require explicit dtype, and do not silently normalize or sort | CT-04,21 |
| New `cascade.py: prepare_cascade` | validated rows, budget → immutable N,D,stable witness | The actual prepared object stays private; enforce degree and bit limits and a checksum guard | CT-08,09,23 |

Production network boundaries accept only JSON or raw bytes. Float conversion on arbitrary Python objects can run user code; distinguish type checking from isolation. Report whether conversion rounded filter values or validated identity. Float32 overflow or an a0 change after rounding is invalid input, not a gain failure.

## 4. Decision and bounds functions

| File or function | Development work | Invariant after success or interruption | Tests |
|---|---|---|---|
| Existing `biquad.certify` | Retain the mathematical path; connect telemetry and witness in the new facade | Preserve the exact legacy decision and schema | CT-05–07 |
| Existing `cascade.gap_polynomial` | Reuse prepared N,D and a common positive scale | CR-03: same sign as the original P; preserve the zero vector | CT-08,09 |
| Existing `cascade.prove_positive` and new `_prove_with_budget` | Pass budget and context through the internal path and retain legacy wrapper defaults | Pass only with a complete cover; retain budget reason and frontier counts | CT-10–13 |
| New `check_sos` | frozen request → CheckResult | Run producer and consumer, returning strictly typed result fields | CT-15,20,22 |
| Existing `peak.bound_sos_peak_gain` and new `_refine_with_budget` | Share one total refinement budget; report achieved width and termination | Keep only a valid bracket; never update it based on UNKNOWN | CT-14 |
| Existing `inspection.inspect_*` | Retain full inspection and expose a separate lightweight facade | A failure to compute bounds must not reverse an already verified decision | CT-20 |
| Existing `inspection.verify_inspection` | Retain legacy readers and provide a separate hardened envelope reader | Do not conflate existing report comparison with new wire canonicality | CT-18,19 |

**Decision-only pseudocode** (not a current API):

```text
supervisor starts isolated worker with total deadline and RSS enforcement
frozen = parse_and_freeze(caller_bytes, caller_policy)
producer = exact_decide(frozen, remaining_budget)
if producer is not CERTIFIED:
    append terminal result incl. witness / unknown reason
    return deployment_blocked
proof = serialize_with_cap(producer, caller_limits)
verification = independently_verify(proof, frozen, remaining_budget)
if verification is not VALID:
    append proof failure or verifier resource exhaustion
    return deployment_blocked
return VERIFIED_DECISION (optional refinement is a separate requested task)
```

A positive producer result alone must not set `.deployment_allowed=True`. If the verifier times out, telemetry may preserve the producer's decision, but the workflow result is NOT_VERIFIED/blocked.

## 5. Budgets, workers, and caches

`Budget.checkpoint(stage, estimated_new_bits=0)` checks the monotonic deadline, cumulative node count, maximum degree, maximum integer bit length, and proof bytes. Do not reset budgets per stage. Convert a raised `ResourceLimit(reason,stage)` to UNKNOWN at the call boundary. Do not collapse ValueError, MemoryError, and KeyboardInterrupt into a single gain failure.

`worker.run_isolated(request_bytes, limits)` follows child spawn → verify quota enforcement → READY → WORK → TERMINAL → reap. Do not run hardened deployment mode unless quotas are enforced. At the deadline, request soft cancellation, allow a short grace period, then hard-kill and reap. Do not accept a provisional PASS from stdout. The parent survives and retains partial evidence and the exit code. Limit socket and pipe response sizes too.

`gate.commit_artifacts(result, expected_bytes)` writes proof, request, and status to a temporary directory on the same file system, then fsyncs and renames. Recheck the caller payload immediately before writing the final success marker. Test Windows file locking and rename behavior separately. Disk exhaustion, a conflict, or cancellation must terminate without a success marker.

`prepare_cache` keys on full input identity, precision, the threshold or designation as a threshold-independent prepared payload, algorithm revision, and policy hash. Separate the verdict cache from the prepared polynomial cache. A cache hit does not eliminate the consumer's external input binding. Do not put failed or partial results in the positive cache. Release references when a request ends, and use a bounded LRU.

## 6. Implementation sequence and review

Freeze golden tests and current schema round-trips first. Then implement bounded adapters, a typed result, the request budget, a hardened proof parser, the isolated supervisor, and the lightweight facade, in that order. Enable positive-scale and caching optimizations only at the end. Do not change the schema, predicate, and oracle in one PR.

Each function PR includes a failure reproducer, worst-input count, expected status, a comparison against the existing default behavior, and heap and RSS results. Maintain a table of which trusted in-process errors raise exceptions and how those errors map to machine-readable statuses in the hardened worker.
