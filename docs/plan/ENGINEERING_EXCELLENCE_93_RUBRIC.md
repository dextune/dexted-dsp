# Engineering Excellence 9.3+ — frozen acceptance rubric
Date: 2026-11-29. Baseline main: `83eaa22ca43f651ddabb8ebc3aaf843c70e7ab85`.
Scope: three independent engineering scores. This supplements, never replaces, [master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md), [execution](MATHEMATICS_FIRST_EXECUTION.md), [follow-up](MATHEMATICS_FIRST_FOLLOWUP.md), and existing M0–M7 / G0–G7. Actual adoption/integration and public release are out of scope for this score only. External independent mathematical review/reproduction are not waived. No publication authorization.

## Scoring rules
Each row below contains individually binary checkpoints of five points (or the stated weight); zero unless all evidence required by that checkpoint is present and tied to the candidate source. No partial credit by implementation alone. Historical evidence can be reused only after its measured tree, scope and regression equivalence to the candidate are established. Failed, unknown, skipped, unsupported, pending or missing evidence is not a pass. Scores are sums per area; 93/100 in **each**, with all mandatory gates passed. No average offsets deficiencies. The stated 67/85/80 are owner-provided informal starting assessments, not audited scores under this rubric. First audited score remains pending evidence review. Changes to the rubric require explicit owner approval and never retroactively reclassify a failure. No goal claim before gates are completed.

## A. Crouzeix mathematical competitiveness (100)
| Checkpoint | Points | Required evidence |
|---|---:|---|
| A01 | 5 | Published theorem version, complete formulation, tensor order, exact assumptions; constant 2 disabled unless independently qualified |
| A02 | 5 | Independent numerical range/radius containment with exact/outward arithmetic and adversarial complex, nonnormal and boundary cases |
| A03 | 5 | Exact characteristic annihilator; independent annihilation check, equivalence and remainder verification |
| A04 | 5 | Verified lower-degree annihilator/minimal polynomial optimization; independent rank/minimality check if called minimal |
| A05 | 5 | Gaussian integer/rational normalization and scale preservation; measured bit/operation/allocation ablations |
| A06 | 5 | Exact cancellation-aware translation/reduction; independent oracle agreement on complex and extreme represented values |
| A07 | 5 | Immutable prepared base with exact identity and bounded reuse; stale/mutation/concurrency tests |
| A08 | 5 | Prepared independent consumer with caller-owned identity, limits and no trust in producer cache |
| A09 | 5 | Native C++20 matrix producer with exact fallback, supported precision and limits |
| A10 | 5 | Independent native matrix checker and Python/FLINT/SymPy differential, cross-platform |
| A11 | 5 | Deterministic hybrid selection across direct, disk, support and quotient; UNKNOWN on exhaustion; independent checking of each lane |
| A12 | 5 | Verified norm upper tightness on all frozen controls and explicit applicability/coverage; no false approval |
| A13 | 5 | Equivalent-contract proof transport at least 20% aggregate byte reduction, including full framing and recheck, against frozen canonical and applicable public baseline |
| A14 | 5 | Fair FLINT/GMP/SymPy implementations where supported; optimized direct/reduced/prepared baselines, versions and cost boundaries pinned |
| A15 | 5 | At least 20% lower p50 AND p95 verified end-to-end time against fastest comparable public baseline in preregistered one-shot target cohort at no weaker certified bound/decision contract |
| A16 | 5 | Same 20% criterion in repeated-base workload, including amortized preparation for all lanes and cache storage |
| A17 | 5 | p99, per-case failures, RSS, proof bytes and unfavorable outcomes retained; no regression on protected existing workloads beyond predeclared noise tolerance |
| A18 | 5 | Retain original master-plan M2 targets and show applicable matrix speed, reuse and memory evidence; do not conflate scalar/SOS and matrix performance |
| A19 | 5 | Independent reproduction across the master-plan required CPU families and independent implementation/math review of product-bound paths |
| A20 | 5 | Reproducible corpus, frozen independent holdouts and source/environment/raw results with independent exact oracle; complete adverse outcome ledger |

**Mandatory A:** A01–A04, A07–A12, A14–A20, zero observed false approvals, old correctness/proof contracts maintained. A15/A16 require predeclared case sets, 30+ retained trials per case/method, same thresholds or equal/tighter exact upper, all cases and failures visible. A speed ratio alone is insufficient; time reduction = 1 - candidate/baseline. Target cohort aggregation uses median paired case ratios and requires >=80% cases meet the bound/decision contract and 20% time reduction; all remaining cases and controls reported, no post-hoc exclusions. Baseline uses strongest comparable lane per case, including equivalent preparation. One-shot includes all setup; repeated lane reports cold setup plus amortized total for fixed N=32 and 128 distinct polynomials per base. Freeze seeds, dimensions, degree, coefficient sizes, repetition count, thresholds and tolerance before collecting new results. External review cannot be replaced by AI self-review.

## B. Memory, security and stability (100)
| Checkpoint | Points | Required evidence |
|---|---:|---|
| B01 | 5 | Exact input boundaries, finite/type/size/depth/digit limits and immutable caller request binding |
| B02 | 5 | Independent proof recheck; tampering, forged receipts, replay/wrong input, malformed encoding blocked |
| B03 | 5 | Linux cgroup v2 delegated memory/pids/swap policy and fail-closed unavailable path |
| B04 | 5 | Actual Linux kernel OOM, timeout, descendants and recovery receipts; charged memory distinguished from RSS |
| B05 | 5 | Windows Job Object process/memory policy, race-free launch assignment, kill-on-close; unsupported explicit |
| B06 | 5 | Real Windows quota, process-tree, timeout, failure injection and recovery evidence |
| B07 | 5 | macOS/other platform support matrix and refusal for unsupported hard resource semantics |
| B08 | 5 | ASan and UBSan passed on candidate native code, including matrix paths |
| B09 | 5 | Actual LeakSanitizer enabled and passed, or explicitly identified unsupported (no credit for unsupported) |
| B10 | 5 | Native arithmetic overflow, UB and exact fallback adversarial differential |
| B11 | 5 | Fuzz parser, producer, checker, native matrix and SOS; distinct vs attempted counts, seeds and minimized failures |
| B12 | 5 | High-order SOS and FP32/FP64 extreme/boundary exact oracle coverage, zero false approvals |
| B13 | 5 | Parallel/repeated requests and both worker stages within same deadline/limits; crash and timeout fault injection |
| B14 | 5 | Residual process, handle, descriptor and resource reclamation with negative controls |
| B15 | 5 | Actual 24h soak run 1 with raw monotonic timestamps and telemetry |
| B16 | 5 | Actual 24h soak run 2, distinct seed and independent process |
| B17 | 5 | Actual 24h soak run 3, distinct seed and independent process |
| B18 | 5 | Actual 72h soak, uninterrupted wall-clock evidence, distinct seed |
| B19 | 5 | Per-soak zero false approvals, no unexplained persistent RSS/charged-memory growth or process/handle leak; independent verdicts |
| B20 | 5 | Independent security review and repeatable fault/soak harness with host/source/log hashes; no suppressed failures |

**Mandatory B:** B01–B06, B08–B19; all strict requests must refuse unsupported policies and fail closed on resource breach or abnormal exit. Soak protocols must be frozen before runs: representative concurrent positive/negative/UNKNOWN/tamper requests, bounded per-request deadlines, sample memory/process/handle counts every <=60s, record elapsed monotonic time and all outcomes, baseline after warmup, compare first/last steady-state hourly medians with predeclared limit (max 5% or 16 MiB for persistent supervisor RSS), no persistent descendant/handle growth; explain workload/allocator plateau rather than treating a peak as leak. Any interruption, missing samples, false approval or unexplained growth invalidates run; short smoke cannot count. Host memory semantics documented, no unrestricted fallback.

## C. Productization and reproducibility (100)
| Checkpoint | Points | Required evidence |
|---|---:|---|
| C01 | 5 | Versioned Python API and exact error/UNKNOWN contract with typed tests |
| C02 | 5 | C++20 API and equivalent cross-language semantics with independent consumer |
| C03 | 5 | C ABI version policy and exported-symbol/layout compatibility fixtures for supported toolchains |
| C04 | 5 | Legacy and new proof/certificate compatibility, malformed versions rejected |
| C05 | 5 | Wheel and sdist build/install smoke in clean env with actual API/CLI/native tests |
| C06 | 5 | Native CMake install and external consumer configure/build/test |
| C07 | 5 | Offline clean installation with pinned local dependency wheelhouse and hashes |
| C08 | 5 | Linux x86_64 build, test, install evidence |
| C09 | 5 | Windows x86_64 build, test, install evidence |
| C10 | 5 | macOS supported arch build, test, install evidence |
| C11 | 5 | Explicit supported architecture/toolchain matrix; all declared targets tested or marked unsupported |
| C12 | 5 | Two independent clean builds per claimed reproducible target with identical SHA-256 for wheel/sdist/native artifacts (or explicitly documented non-reproducible, no credit) |
| C13 | 5 | Fully hashed dependency/build-tool lock and offline source inputs |
| C14 | 5 | Machine-readable SBOM for shipped artifacts and dependency/license verification |
| C15 | 5 | Source SHA, toolchain/container/environment and artifact hashes retained; verifiable build provenance |
| C16 | 5 | Release verification pipeline tests, artifacts only, no automatic publication |
| C17 | 5 | API docs and examples tested from installed distribution, including error/limits |
| C18 | 5 | English/Korean/Japanese/Simplified Chinese docs updated, support scope synchronized |
| C19 | 5 | Regression, ABI/version migration and installation matrix CI on exact candidate, no skipped required jobs |
| C20 | 5 | Independent reproduction of source-to-artifact and clean consumer tests; published release not required |

**Mandatory C:** C01–C16, C19–C20. Public GitHub/PyPI publication is prohibited until separate owner approval; internal CI artifacts are acceptable evidence. Reproducible means identical bytes, not only equivalent tests. Dependency/source hashes, raw logs, failures and machine-readable provenance preserved.

## Execution checkpoint
Baseline evidence (not newly executed): follow-up F03e 9 cases/810 warm trials; quotient faster than FLINT in 3/9 and faster with no looser bound in 2/9 (no same-quality cohort advantage established). F04 582 distinct inputs, 1,164 definitive outcomes, 2,772 mutation attempts with zero altered approvals; scoped synthetic evidence. F06b Linux delegated charged-memory 64 MiB, actual OOM/cleanup/recovery; no exact RSS claim, Windows or soak. Existing qualification JSON reports score null. All evidence remains preserved.

Priority order: (1) prepared matrix and optimized direct baseline protocol, (2) Windows policy and fault tests plus soak harness, (3) deterministic offline packaging/provenance, (4) native matrix and independent checker, (5) independent review/reproduction and actual long-duration gates. Each stage: hypothesis, mathematical review, isolated implementation, independent tests, >=30 benchmarks where relevant, regression, ledger, non-force main commit only after passing. No score inflation.
