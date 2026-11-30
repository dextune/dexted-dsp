# R38-1822: independent native integer Bernstein sign contraction — rejected
2026-11-30 KST, Technobot Intel N100, CPU0, CPython3.12.3, GCC13.3/Boost1.83. Production unchanged from df30b4c (its CI and specification audit passed). R38 candidate c3ef480, exact patch retained. No new adoption.

The [split profile](r38-1822-profile.json) matches 66/66 exact native proof fixtures. Dense32 Python consumption 58.682/53.370ms (f32/f64), native 18.078/16.208ms. Native phase probe matches 36 certified cases and retains 30 uncertified skips. Dense32 literal native reconstruction 7.94/7.94ms, translation 5.65/5.62ms and basis 5.47/5.44ms; separate diagnostic observations, not additive with the wrapper timings. Python profiler implicates rational multiplication/addition, GCD, polynomial reconstruction, translation and basis. No cross-host pooling.

The [predeclared candidate](r38-1822-candidate-plan.md) independently contracts rational Bernstein signs using a common dyadic denominator and n! weights; conservative bit bound preserves literal operation refusal, two ticks per term and early sign refusal order. Candidate CTest 5/5. Initial exact harness exit1 (708 sentinel errors) is preserved, not a production counterexample; corrected harness unchanged candidate, actual exit0 and 2,692/2,692 result/debit matches across 448 vectors (236 admitted/212 fallback, plus a width-limit vector and its caps). Exact [failure and correction](r38-1822-screen-recovery.md). 66/66 canonical proof/consumer matches, 468/468 raw ABI cap/tamper checks, actual screen exit0.

Two [predeclared comparisons](r38-1822-pair-plan.md), each 66 cases x30 pairs, 7,920 measured lane samples, 1,056 first/warmup samples, all proof hashes equal, no worker/launcher failures. Full-roundtrip paired median reductions and native-only reductions (positive faster):

| Case | Full A / B | Native A / B |
|---|---:|---:|
| f32 dense16 | 5.95% / 5.91% | 22.34% / 22.47% |
| f32 dense32 | 6.02% / 5.80% | 23.64% / 24.25% |
| f64 dense16 | 7.63% / 4.25% | 23.50% / 22.90% |
| f64 dense32 | 5.32% / 5.30% | 23.85% / 24.31% |

Four cases meet repeated >=5% full gain (the three listed dense cases plus f32 random-000012). Zero repeated >5% median regressions. However three protected f32 denominator_not_schur cases repeat >5% full p95 increase: random-000008 8.86/10.74%, random-000013 23.34/34.62%, random-000014 24.98/42.87%. These are uncertified degree-zero cases, not evidence that integer contraction runs on them; no causal attribution to scheduling, allocator, linkage or noise. Their adverse observations remain decisive under the predeclared gate. **Reject R38**, no favorable reruns or threshold revisions.

[Evidence map](r38-1822-evidence-map.json) records the two lossless gzip/raw identities, every p50/p95/p99, CPU and peak RSS observation in raw reports, recomputed effects, sources, fixture/driver identities and launcher exits. [Audit](r38-1822-audit.launcher.json) actual exit0. Native side ledger used because the original archive tool is restricted to the original frozen Python schema; historical index unchanged. No required full Python/support/CI candidate qualification performed after rejection; physical allocation failure equivalence unproven. No audio throughput claim.

Next: do not repeat this candidate. Python reference consumption dominates and native reconstruction/translation remain measurable. Investigate a genuinely distinct exact dyadic native convolution with conservative literal-prefix width/debit proof, or a separate protocol-complete Python admission strategy targeting rational reconstruction/translation without suppressing callback or exception order. Investigate fixed library loading/binding overhead as a separately predeclared scope only if new profile supports it. Maintain original frozen scopes and independent consumers. No exhaustion finding.
