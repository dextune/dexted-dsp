# R39-1919: independent native common-dyadic convolution — rejected

2026-11-30 KST, Technobot Intel N100, CPU0, CPython3.12.3, GCC13/Boost1.83. Starting main 9853a4c254d3c4121e855a0ab4748b32b9d916bc (CI and specification audit both passed). Current production unchanged. Read host AGENTS; repository AGENTS absent. Prior R27 withdrawn and later repair/timing rejections retained.

Fresh [split profile](r39-1919-profile.json) matches all 66 proof fixtures. Dense32 Python independent consumption 56.07/55.29 ms (f32/f64); native 17.36/16.85 ms. Separate phase probe [66/66](r39-1919-native-phase.json) (36 certified, 30 explicit uncertified skips) identifies native reconstruction 6.92/6.97 ms, translation 4.90/5.28 ms, basis 4.64/4.90 ms. These are separate diagnostic intervals, not paired speedups or cross-host comparisons.

[Declared mathematical candidate](r39-1919-candidate-plan.md), frozen source 70b5dfb5d8321820bfd594d25d559a5555d2abfe, [patch](r39-1919-candidate.patch): independently align dyadic operands, integer convolution in the literal summand order, one rational construction per output, exact conservative width/cap preflight and unchanged literal fallback. Finite exact screen: 168 vectors, 2,016 comparison rows, 648 direct admissions, 1,368 declines, no output, refusal, or logical-debit mismatches. 66/66 canonical proofs, 468/468 raw ABI caps/tamper checks and native CTest 5/5. Physical allocation-fault equivalence not proven.

Two [predeclared comparisons](r39-1919-pair-plan.md) on the same 66 inputs and proof bytes; 7,920 measured lane samples and 1,056 first/warmup samples. All actual worker and launcher exits zero, no proof mismatches. Full paired median reduction / native consumer subinterval reduction:

| Workload | Full A / B | Native A / B |
|---|---:|---:|
| f32 32-section-scale | 14.38% / 14.70% | 53.38% / 53.01% |
| f64 32-section-scale | 17.75% / 14.21% | 54.02% / 54.96% |
| f32 dense32 | 6.45% / 5.89% | 26.36% / 26.05% |
| f64 dense32 | 6.94% / 5.40% | 26.70% / 26.59% |

Four repeat material gains, but one repeat full-median regression (f64 random-000012: +5.01/+5.98% slowdown) and eight repeat full p95 regressions. Largest p95 pair among repeated cases: f64 random-000008 +36.79/+27.13%. f32 strict-equality and ulp-below-equality also repeat protected p95 deterioration. No causal attribution to allocator, scheduling, or code on unexecuted paths. **Reject under the frozen gate**, no favorable reruns or narrower-threshold rescue. No full original Python/support-version qualification or candidate CI claimed after rejection. No audio throughput claim.

[Lossless evidence map](r39-1919-evidence-map.json) includes raw/gzip identities, all statistics, source/fixture/driver/library hashes and actual exits. [Read-only evidence audit](r39-1919-audit.launcher.json) actual exit 0. Native side ledger because original archive tool accepts only original frozen Python schema; historical archive index unchanged. Preserve raw archives even for failed latency cases.

Next: Python independent verification dominates the current dense32 roundtrip; select a distinct route by profiling rational reconstruction/translation and the admission/validation overhead on accepted source. Investigate exact call-local reuse of immutable binomial weights or literal-operation-preserving scheduling (no elision of mutable Fraction/ABC callbacks), including existing cache paths and budget/refusal order before a prototype. If the protocol cannot be defended, consider a separate native memory/throughput/parallel scope with frozen original scope preserved. Do not reuse R38/R39 arithmetic source or retune thresholds. R35/R36 integration remains ineligible pending protocol-complete admission. Recheck main and active owner first. No practical exhaustion finding.
