# 06. Measured benchmarks, memory, statistics, and publication

[Plan home](README.md) · [Existing competitive comparison](../../benchmarks/competitive/README.md)

## 1. What the current pilot must improve

At the baseline commit, `benchmarks/competitive/runners/run.py` calls the actual SciPy and python-control implementations and retains raw timings. However, `proof_gate()` collapses UNKNOWN to `False` and aborts the entire run with an assertion on disagreement with the oracle's PASS decision. The small pilot succeeded within its own scope, but this behavior cannot faithfully report unresolved and failed rows in a large industrial corpus.

The new runner must distinguish `mathematical_status`, `execution_status`, `deployment_decision`, `oracle_status`, and `verification_status`. For each case, retain the reason, proof or failure witness, original input, budget, and errors. This chapter specifies the intended change; it does not claim the baseline issue is already fixed.

Freeze the nine existing synthetic cases, their results, and charts. Use a separately versioned path such as `protocol-v2/run-id/` rather than overwriting historical files.

## 2. Measurement contracts

| Measurement name | Included work | Excluded or measured separately |
|---|---|---|
| numerical_response_scipy | `signal.freqz_sos` and the stated grid decision | Not certification; measure setup separately |
| numerical_response_control | `frequency_response` at the same frequencies under the same policy | Model conversion |
| exact_decision | Stability and gain predicates on prepared coefficients | Parsing, proof consumption, and bounds |
| decision_and_verify | Predicate, proof serialization, and independent consumer verification | Optional peak refinement |
| full_inspection | Input handling through report and bounds | State whether I/O is included |
| before_after_pipeline | Existing workflow versus the same workflow plus verification | Keep unchanged DSP processing identical |
| long_signal_adapter | Existing processor and measurements on real waveforms | Do not present this as Dexted's audio-processing speed |

SciPy's SOS response and python-control's response are numerical evaluations ([S01](11_SOURCES_AND_BASELINE.md#s01), [S03](11_SOURCES_AND_BASELINE.md#s03)). Adding certification in the After workflow is not an equal-work speed contest. The useful question is how many specification violations the additional cost detects and how often it still cannot decide.

## 3. Fairness conditions

Match represented coefficients, thresholds, stability prechecks, sampling grids including endpoint policy, dtype, host, single-thread settings, cache and warmup state, early exits, and the scope of object creation. `control.frequency_response` uses rad/s and evaluates a discrete-time system on the unit circle at `ω·dt`. Record the dt=1 convention or the actual sample-time conversion. Add unit tests for incorrect Hz/rad/sample conversions.

Converting SOS into one high-degree transfer polynomial introduces a separate boundary for floating-point conversion errors. Describe the existing pilot as it ran, but add a section-wise response product or a section-preserving representation to verify comparison against the original SOS values. Do not assert that floating-point polynomial convolution preserves the original coefficients exactly. Separate representation conditioning from the question of Dexted's added value.

Include dense or adaptive numerical evaluation as a supplemental baseline so the examples do not favor only a fixed 1024-point grid. Passing an adaptive grid still does not constitute a mathematical certificate. If adding high-order norm calculations, disclose dependencies, tolerances, and failures to converge.

## 4. Timing protocol

Measure at least 30 untrimmed timing observations per case and method. Fix the warmup count and randomized interleaving seed in advance. Conduct 3 independent run sessions at different times and record host state, CPU scaling, thermals, scheduling priority, and container limits.

Predeclare the percentile interpolation method for p50/p95/p99. Do not claim that 30 observations stabilize each case's p99. If p99 matters to an SLA, collect at least 1,000 observations in the target family or disclose sampling uncertainty. Additional repetitions do not make nine similar coefficient sets representative of industry.

Separate the latency of cold import, dependency import, warm prepared calls, certificate verification, file I/O, failure paths, and UNKNOWN paths. Do not market the API as fast by selecting only quickly returned FAIL results.

## 5. Cost calculation

When paired trials are available, calculate the distribution of `delta_i = after_i - before_i`. Label a difference of separate pooled medians `median(after)-median(before)`, not paired overhead. Preserve the median, p95, and repetition count for each case.

Report ordinary, high-Q, boundary, real, and invalid families separately and stratify by section count before pooling. Disclose the weights of any combined number. Without a customer distribution, label it “benchmark equal-case-weighted.” Do not headline metrics that exclude high-order FAIL or UNKNOWN outcomes.

Bootstrap confidence intervals must use cluster resampling that preserves case and session grouping. Do not resample 30 calls on one case as though they were 30 independent products. Zero observed failures is not “0% risk.” A one-sided 95% upper bound such as `1-0.05^(1/n)` for zero failures applies only to independent and identically distributed Bernoulli samples, not directly to a constructed adversarial corpus. Mathematical proofs and software sample statistics are separate.

## 6. Memory protocol

Do not claim that `tracemalloc` alone measures native allocation or whole-process RSS. Measure these four values separately.

| Value | Collection method | Caveat |
|---|---|---|
| Python allocation peak | Separate instrumented trials | Keep out of the time loop |
| process peak RSS | OS accounting for an isolated worker | Includes the baseline from Python and dependencies |
| incremental retained RSS | Before, after, and idle measurements in the same worker | Distinguish allocator caching from leaks |
| native sanitizer/allocation | ASan, UBSan, or allocator tools in supported builds | Disclose instrumentation overhead |

Isolate workers by method and record the post-import baseline. Do not attribute one method's RSS high-water mark to the next. Document macOS/Linux RSS units, Windows measurement differences, and whether child processes are included. When the sample rate can miss short spikes, explain that limitation alongside the OS high-water mark.

Use chunked streaming by default for long-running data. Treat peak RSS growing linearly with total file length as a design defect. Do not interpret filesystem or OS page caching as core heap usage. Measure 93 GB corpus compression and download time separately rather than hiding them in core latency.

## 7. Correctness, availability, and deployment-policy metrics

Calculate `false_certified`, `wrong_mathematical_rejection`, `unknown_on_safe`, `unknown_on_unsafe`, `invalid_handling_error`, `oracle_unresolved`, `verification_failure`, `execution_error`, and `not_run` per distinct case. Calculate `deployment_false_pass` and `deployment_blocks_safe` separately.

Decision coverage is `(CERTIFIED + valid REJECTED)/(oracle resolved valid cases)`. UNKNOWN from a sufficient-condition algorithm remains a coverage gap. A product that achieves zero false PASS decisions by returning UNKNOWN for every safe input does not pass the practicality gate.

## 8. README, charts, and publication rules

Use the first chart to compare existing measurements, actual certification scope, and acceptance limits for identical coefficients. Use the second to show the reduction in wrongful deployment passes for the two comparators, and the third for added latency and RSS. Visually distinguish measurements from analytical values, input duration from wall time, and synthetic from real observations.

By default, use a zero origin and common units for bar charts. If a logarithmic axis is necessary, state why and provide ticks and exact numbers. Show p95 prominently and keep UNKNOWN visible by family. Generate charts deterministically from raw JSON/CSV, and check their numbers and mobile readability in local automated and manual checks. Do not publish unsupported speed, sound quality, or safety claims.

## 9. Definition of done

Provide at least two actual comparators with matched input, precision, and host; every raw observation and unfavorable row; the statistical method; the memory scope; and source and environment provenance. Do not call the result an “independently validated industrial benchmark” unless correctness has been reproduced on at least 3 host families and by at least 1 external organization.
