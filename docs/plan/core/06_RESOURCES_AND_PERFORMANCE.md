# 06. Resource budgets, performance targets, and complete measurement

[Core specification home](README.md) · [Program goals](../01_GOALS_AND_SCOPE.md) · [Machine-readable budgets](contracts/budgets.json)

## 1. Targets are not measurements

This chapter refines IND-04 through IND-06. Measure the baseline, then approve and freeze the inputs, host, thread configuration, build, comparison boundary, and targets below at G0. Do not shrink the ordinary cohort or exclude execution time after seeing a missed target. Do not trade correctness for speed.

## 2. Targets by workload size

**Python verified prepared decision** measures warm wall time on prefrozen coefficients: exact production, mandatory proof serialization, and verification by the independent consumer. Measure preparation, parsing, and optional bounds separately and report them in full-request latency too.

| SOS sections | f32 / f64 p95 target (ms) | p99 target (ms) | Ordinary UNKNOWN ceiling | v1.0 scope |
|---:|---:|---:|---:|---|
| 1 | 5 | 20 | 0.1% | Required |
| 2 | 25 | 100 | 0.1% | Required |
| 4 | 100 | 400 | 0.1% | Required |
| 8 | 250 | 1000 | 0.1% | Required; unchanged from IND-05 |
| 16 | 1000 | 4000 | 0.1% | Required |
| 17–32 | Best effort; not approved | Not approved | No target; report every result | Extended; input support is distinct from an SLO |

Do not pool f32 and f64 to produce a more favorable average. Measure native f32 predicate-only against a separate design target; do not divide by Python's verified time to claim a speedup. Native f64 is currently unsupported. Optional full inspection requires explicitly requesting a separate 30-second extended profile. Never upgrade a request automatically.

## 3. Freeze the ordinary cohort

Before running candidate code, fix ordinary membership by customer or generation lineage, m≤16, and independent stability margins and peak separation. The draft criteria require a conservative proof that denominator pole moduli are ≤0.98 and an independent bracket showing `|peak/γ-1|≥10^-3`. If the peak bracket straddles the cutoff or the pole enclosure cannot certify its bound, leave cohort membership unresolved. Do not remove the case from the corpus. High-Q, strict equality, and extreme bit patterns form separate stress cohorts.

Measure coverage for both certifiable ordinary inputs and ordinary inputs the oracle rejects. Calculate UNKNOWN over unique, valid, oracle-resolved cases. Do not include invalid, oracle-unresolved, or not-run cases in the success denominator. UNKNOWN≤0.1% is an observed-rate target. Thirty repeated calls are not thirty independent filters. If a statistical upper bound for 0 failures/n is needed, report it separately and only where the iid assumption is justified.

## 4. Default hard policy

Default worker limits: a 5-second total request deadline, 256 MiB RSS, 50,000 nodes, depth 64, a 4 MiB proof, and a 128 KiB input. Extended worker limits: 30 seconds, 1 GiB, nodes≤100,000, and depth≤128, with explicit caller opt-in only. The draft additional caps are 262,144 bits for intermediate integers, parser nesting 16, and ≤50,000 serialized cover leaves. This does not silently change the existing library defaults of max_depth=48 and max_nodes=20000.

All default stages share those 5 seconds. A producer that spends 4.9 seconds does not leave a fresh 5 seconds for the verifier. Even a mathematically correct result must be blocked as unverified if verification cannot finish in time. A 4 MiB proof limit is a **cap, not a latency guarantee for a proof of that size**. Apply the node, integer, and time limits across stages.

The **operational targets** are a 250 ms grace period after the soft deadline and no more than 750 ms from hard kill to process reaping. Do not advertise them as a real-time worst-case execution time (WCET) proof. Distinguish child execution completed within 5 seconds from parent-enforced termination. Specify in the request contract whether queueing and process cold start count toward the timeout budget; both must appear in end-to-end latency reporting.

## 5. OS-specific enforcement

On Linux, design for a cgroup memory quota on each isolated worker and a supervisor timeout. On Windows, enforce memory and process termination through a Job Object. On macOS, measure the limits of RSS monitoring and worker termination. Mark any configuration that cannot enforce an exact hard RSS cap as `HARDENED_RESOURCE_LIMIT_UNSUPPORTED`. Do not equate RLIMIT_AS with RSS. Never fall back to unlimited execution after a quota setup failure.

The implementations and measurements are confirmed only by the results of CW-06 and CW-19. Do not include unsupported operating systems in an “all platforms have hard bounds” claim.

## 6. Measurement procedure

Keep the corpus, coefficients, and threshold fixed. Measure SciPy `freqz_sos`, python-control `frequency_response`, each with Dexted added, Dexted prepared decision, and full inspection as separate lanes. Use a seeded shuffle, 5 warmups, and at least 30 untrimmed timing observations per case and method. Run the oracle in the correctness lane, outside the latency measurement. If repeated calls produce different results, record a correctness failure before computing performance.

Measure memory separately in fresh isolated processes with at least 30 observations. Distinguish baseline RSS, peak RSS, retained RSS after garbage collection, and tracemalloc peak. Do not charge the lifetime high-water mark from one method to the next method in the same process. Do not combine RSS, which includes native buffers, and Python heap in one bar. Record full-request, sampler setup, transfer-function convolution, and I/O measurement boundaries in the exclusions table.

Preserve the old median pooled over 9 cases as historical evidence. New reports show quantiles by family×section×precision, paired within-case deltas, and between-process and between-session variability. CI checks hardware-independent correctness; judge the performance SLO only on frozen reference hardware. Cluster-bootstrap intervals at case or session level; 30 repeated calls are not an independent population.

## 7. Censoring and failure policy

Write scheduled case IDs to the ledger before work starts. End each case as completed, invalid, unknown, timeout, error, cancelled, or not_run. Even if a mismatch triggers fail-fast mode, close the remaining cases as NOT_RUN. Do not interpret partial files as successful summaries.

Do not present a timeout as an ordinary 5,000 ms observation. Store censored time and the actual deadline in separate fields. If too few uncensored observations support p99, leave it undetermined and block the SLO from passing. Include all 17–32-section extended results, large integers, and near-boundary failures in the raw records.

## 8. What qualifies an optimization

A CW-10 optimization must first pass all mandatory correctness and legacy tests. Enable it by default only if verified-pipeline p95 materially improves on the same input family without making p99, RSS, or UNKNOWN worse. If it makes no improvement, keep it behind an experimental flag or remove it. Do not publish a fast mode that omits the mathematically independent consumer as the standard performance result.
