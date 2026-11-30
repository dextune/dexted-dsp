# R40-2025: native borrowed rational-component magnitude inspection — rejected
2026-11-30 KST, Technobot Intel N100 CPU0, CPython 3.12.3, GCC13/Boost1.83. Starting main 0f990775759f6108519d4ea159bf1b1e1279a8e7; its CI and specification audit completed successfully. Host AGENTS read, repository AGENTS absent. Previous owner released; separate clone and finite lease. No production change.

Fresh [66-case split profile](r40-2025-profile.json) passes canonical proof and both decisions. Dense32 native 16.164/16.725 ms, Python 52.496/53.202 ms (f32/f64). Distinct candidate [plan](r40-2025-candidate-plan.md) and [frozen patch](r40-2025-candidate.patch): inspect normalized signed-magnitude cpp_int limbs via const reference, eliminating owned numerator/denominator and magnitude copies from native Budget checks. Same rational operation and logical debit order; no Python callback assumptions. Frozen candidate source in [source receipt](r40-2025-candidate-source.txt). First local plan commit lacked clone-local git identity (subsequently set to the prior repository's identity; declared plan file existed before baseline profiling). Initial build wrapper copied a stale clone path and failed before CMake; [transcript](r40-2025-build-initial-tmux.log) retained, observed launcher not started, no numeric exit inferred. Corrected wrapper did not alter candidate.

Exact bit/component/budget comparison: 129 integers, 257 rationals, 2699 comparisons, zero mismatch. Isolated component-inspection operator-new probe: literal 304 allocations / 3,172,032 bytes requested, borrowed 0 / 0. This is not whole-verifier memory/RSS or physical allocation-fault equivalence. All 66 canonical proof bytes and both consumer decisions match, 468 ABI caps/tamper comparisons, native CTest 5/5. The historical R39 phase receipts are reused only for deterministic cap edges on the identical input/proof cohort; no additional R39 phase timing claimed.

Two [predeclared full comparisons](r40-2025-pair-plan.md) complete with 7,920 measured lane samples and 1,056 first/warmup samples, all actual launcher and worker exits 0. Host process snapshots before/after and intermediate checks showed no competing tests/builds; not continuous monitoring. Full paired median reduction / native consumer subinterval reduction:

| Workload | Full A / B | Native A / B |
|---|---:|---:|
| f32 32-section-scale | 11.57% / 11.12% | 40.43% / 40.96% |
| f64 32-section-scale | 10.93% / 10.10% | 40.82% / 42.05% |
| f32 dense16 | 7.56% / 6.23% | 31.81% / 33.09% |
| f64 dense16 | 6.64% / 6.27% | 31.92% / 33.31% |
| f32 dense32 | 7.27% / 6.89% | 32.81% / 34.67% |
| f64 dense32 | 6.66% / 6.77% | 33.20% / 34.78% |

Eight repeat material gains, four dense; zero repeated >5% full median regressions, but four repeated p95 regressions: f32 random-000013 +8.46/+32.34%, random-000014 +14.98/+29.02%, random-000015 +21.41/+22.22%, f64 random-000008 +28.23/+30.54%. Do not infer cause from unchanged paths or claim allocation reduction caused tail regression. **Reject under frozen gate**. No threshold retune or favorable reruns. No original frozen Python scope qualification, full Python/support version qualification or candidate CI claimed after rejection. Production remains unchanged.

[Lossless native side evidence map](r40-2025-evidence-map.json) contains gzip/raw hashes, all rows and source/library/fixture/driver identities, worker and launcher exits. [Audit](r40-2025-audit.launcher.json) exit 0. Original frozen Python archive adapter does not accept native schema; preserve original archive index and raw native report bytes via verified gzip. No data pooled across hosts.

Next: preserve R40 as rejected (do not retune bit inspection). Current Python legacy independent consumer still dominates and arbitrary mutable Fraction/ABC callback semantics prevent unqualified arithmetic replacement. Select a distinct, separately declared native memory/throughput scope: measure certificate producer, canonical JSON and both independent consumers with bounded batches on the same fixed inputs, quantify live allocations and process/worker overhead separately, and consider call-local scratch reuse or explicit independent-certificate parallel scheduling with documented resource ceilings, error ordering and result order. Preserve original sequential scope and no speed claim from allocation microprobe alone. Alternatively pursue a literal-operation-preserving Python schedule if profile and compatibility argument support it. R35/R36 admission unresolved. No exhaustion or audio-processing claim.
