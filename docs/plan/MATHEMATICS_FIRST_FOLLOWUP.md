# Mathematics-first follow-up execution plan

Date: 2026-11-29. Starting revision: `b558961e4eb086f0775c2c10e5aa63234e441823`.
This is a continuation of the [master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md)
and [execution ledger](MATHEMATICS_FIRST_EXECUTION.md), not a release approval.
The prior conversational 68/100 assessment is informal; the official
qualification score remains unassigned. No gate is removed.

## Objectives and measured starting point

- Mathematical correctness is non-negotiable: strict whole-band gain,
  original denominator stability, represented coefficient identity, fail-closed
  resource and error paths, independent consumer verification.
- Published pilot: 1,200 synthetic inputs, five solver paths, no observed
  discrepancies; 1 million Python biquad fuzz attempts (984,565 finite
  comparisons). These do not cover all SOS or native inputs.
- 6-section Butterworth p50: Python 20.7375 ms, native 5.2411 ms;
  32-section attenuation: Python 16.0775 ms, hybrid 3.0837 ms.
  Single-section legacy implementation remains the stronger comparator.
- Compact proof transport: 48.5659% fewer wire bytes versus canonical JSON
  on 37 cases; all case p50 values were slower. Revised minimum 20%,
  preferred >=40%; no arbitrary 70% requirement. Keep the historical data.
- Matrix pilot: direct powers faster for all 12 tested matrix/horizon pairs;
  no practical advantage established. Use a different target contract only
  if motivated before measurement, not to hide this outcome.
- miniDSP, WebRTC and Beocreate are exploratory public-source reproductions;
  not independent downstream adoption or qualified production corpus.

## Work packages and exit criteria

| ID | Priority | Implementation | Evidence required |
|---|---|---|---|
| F01 | P0 | Independent rational checker: optimize exact interval extrema and/or polynomial arithmetic without importing producer decisions | Baseline/modified comparison with identical proofs and caller limits; differential tests, malformed proofs, high-Q/extreme dyadics |
| F02 | P0 | Prepared verification/threshold reuse, explicit caller-owned immutable data; profile crossover versus dedicated biquad and native engines | Warm/cold 1/2/4/8/16/32 SOS, p50/p95/p99, allocations/RSS; no weaker contract; old proof schemas continue working |
| F03 | P0 | Extend exact matrix research to reusable, rigorous long-horizon or infinite-tail claims and tighter symbol enclosures where justified | Compare same-contract block contraction/direct powers/Lyapunov where available; negative results retained; theorem constant 2 disabled until gate |
| F04 | P0 | Expand adversarial SOS/native/decoder cases; retain exact oracle outcomes, bit budgets, shrinking and reproducible seeds | Distinct cases by digest; distinguish attempts from unique and finite comparisons; sanitizer/fault injection |
| F05 | P1 | Certified frequency masks and peak regions (A09/A10), then represented-coefficient robustness (A11) | Exact/rational or directed rounding witnesses; endpoint/tangency/repeated-root tests; no runtime safety claims |
| F06 | P1 | Resource limits, controlled cross-host benchmarks, 24h/72h real wall-clock worker soaks | Hard RSS enforcement separate from address-space limits, host metadata, raw logs; do not simulate elapsed hours |
| F07 | P1 | Real-data adapters, integration examples, release/SBOM provenance and independent evaluation | Licensed data lineage, external reviewer and adoption artifacts; internal demos not counted as external approvals |

## Execution rules

1. Freeze source revision and fixtures before timing; for each performance change,
   retain all timed trials, comparator identity, environment and adverse results.
   Compare the same verification and serialization boundary. Prefer >=30 warm
   trials per case/method; exploratory microbenchmarks do not qualify release.
2. Prove the changed exact-arithmetic identity before implementation. Keep
   producer and verifier code independent; no new trust in producer witnesses,
   no unchecked limits, no relaxing strict inequality.
3. Test invalid input, equality, signed zero, malformed proofs, precision
   binding, resource exhaustion and compatibility as applicable. CI plus
   local test evidence is preferable; state if either is unavailable.
4. Push small checkpoints to main, never force-push, preserve concurrent
   changes. When possible preflight code changes on a temporary branch or
   isolated checkout; do not publish a known failing engine. Link commit and
   test records in this ledger. No changes to historical measured artifacts.
5. Preserve M0–M7 and G0–G7, revised proof-byte target, and independent
   review/data prerequisites. Record implementation separately from measurements.
   No score inflation based on internal tests or number of files.

## Checkpoint ledger

| ID | State | Evidence |
|---|---|---|
| F01 | IMPLEMENTED, measurement pending | Exact endpoint/required-vertex rational extrema, independent consumer; tests and same-proof benchmark driver |
| F02–F07 | PLANNED | Starting source and above criteria |

F01 targets the factorized proof path, not general Bernstein/Sturm or native timing. F03 remains a research track, separate from
product correctness. An externally qualified 9.5 score requires evidence beyond
this session and cannot be guaranteed by code edits alone.
