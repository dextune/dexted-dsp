# Recursive optimization continuation: R26 and later

Date: 2026-11-30 (Asia/Seoul). Starting production revision:
`d7013e0e28a69d31ab535c82272d9486ade2c860` (accepted R25).

This continuation inherits the exactness, independence, boundedness, ownership,
proof-byte and nonregression contract in [the frozen v1 protocol](RECURSIVE_OPTIMIZATION_V1.md).
The [earlier results](RECURSIVE_OPTIMIZATION_RESULTS.md), including rejected R20,
R21, R22, R23 and R24 candidates and all adverse observations, remain evidence.
Accepted R25 is the comparator; old gains are not counted again.

## Starting evidence and hypotheses

The retained R25 matrix confirmation profile identifies repeated ratio scaling
as a remaining cost. Dense4/prepared128 spends 0.088 s in the producer ratio
reducer and 0.034 s in the consumer input-vector construction in a 0.307 s
instrumented batch. These are profiler observations, not uninstrumented speedup
estimates. The positive-degree input parser has already been optimized in R25.

R26 investigates independent dyadic scaling admissions in the producer and
consumer. Exact built-in binary64 ratios have power-of-two denominators.
A sufficient bound may replace repeated LCM and checked integer multiplication
with a single admitted transformation. The original checked route remains for
tight or changed caps, unsupported values, instrumentation and failed admission.
Producer weights do not certify consumer arithmetic. Input ownership and all
historical refusal boundaries must be preserved.

R27 investigates the hybrid consumer's repeated Fraction-based Jury stability
test. Only three exact signs are required. Independently deriving those signs
from represented input ratios can remove Fraction objects without relying on
producer witness values. A separate candidate may remove native float32
validation object reconstruction if the original error order, signed-zero
identity, callbacks and subclass behavior can be retained.

After each accepted change, reprofile the actual new baseline before selecting
the next candidate. Structural alternatives include new arithmetic
representations, repeated-work removal, bounded preparation, and batching.
Rejected candidates may be revisited only as a materially changed algorithm or
composite addressing their failure mechanism, with new evidence and identity.

## Measurements declared before candidate timing

Use the unchanged `tools/benchmark_recursive_optimization.py` and, for changes
to matrix arithmetic, `tools/benchmark_recursive_supplement.py`. Preserve all
18 original matrix, 36 supplementary matrix and 37 hybrid cases applicable to
each changed path; do not change fixtures, bounds, repeats or timers.

Each comparison retains the first call, three warmups, and 30 AB/BA paired
trials. It includes fresh prepared setup, canonical wire encoding/decoding and
independent verification. Both worker processes use the same recorded logical
CPU, single-thread numerical-library settings and 2 GiB address-space limits.
Old consumers check candidate proofs. Source, fixture and driver hashes are
recorded before and after execution.

One complete identical-source run of all 55 original cases establishes the
new host's baseline behavior (`r26-baseline-null`). It is diagnostic, not an
optimization. R26 has exactly two original18 comparisons and two supplement36
comparisons. R27 has exactly two hybrid37 comparisons. Meaningful future
candidates receive an explicit contract and finite comparison count before
their measurements. No concurrent test or benchmark workload is intentionally
run on this host during timed comparisons.

Keep the inherited adoption rule: no proof/decision or required-test mismatch;
at least 5% repeatable median paired reduction on a target workload; inspect
every protected p95 regression over 5%, including values close to the boundary.
Two complete comparisons are required. Repeated adverse tails block adoption
until fixed or resolved by a separately declared finite null/reversal
diagnostic. All unfavorable measurements remain. An inconclusive candidate is
not a production optimization. No favorable-result stopping or unbounded
identical reruns are allowed.

Use the existing durable launcher to retain actual child exit status:

```bash
python3 tools/launch_recursive_benchmark.py \
  --receipt validation/performance/recursive-v1/NAME.launcher.json \
  --log validation/performance/recursive-v1/NAME.log -- \
  python3 tools/benchmark_recursive_optimization.py \
  --baseline /absolute/baseline --candidate /absolute/candidate \
  --family matrix --output validation/performance/recursive-v1/NAME.json
```

The supplementary driver uses the same arguments with `--family matrix`.
Hybrid comparisons use the base driver and `--family hybrid`. Every actual
command, software version and hardware identity is recorded in its report and
launcher receipt. Archive raw JSON losslessly, preserve stdout/stderr and
validate a provenance manifest against the actual input trees before changing
the candidate source. Reports are finite assertions on these inputs, not
proofs of universal nonregression or a new mathematical theorem.

## Correctness and publication

Before performance adoption, compare with an independent exact implementation
or the unchanged previous implementation. Cover represented-value extremes,
strict equality, signed zero, cancellation, caps around admission boundaries,
changed caps, invalid types, caller mutation and instrumented helpers where
relevant. Run focused tests, then the complete Python suite and repository
checks. Preserve environment-dependent skips. Native changes require native
tests; unchanged native code is still covered by the existing CI gate.

Record the actual candidate patch and source hashes, the review findings,
tests and all performance observations. Commit validated production changes
to main and push without force; reconcile any concurrent main movement first.
Each adoption resets the baseline for subsequent comparisons.

## Stopping claims

The search is iterative. A finite unsuccessful experiment does not establish
global optimality. A practical stop decision must name its bounded candidate
set, measured remaining bottlenecks, rejected mechanisms and residual routes.
An unresolved promising candidate is remaining work, not exhaustion. Changes
to public APIs, proof schemas, exactness, interpreter/dependencies or benchmark
workloads are separate projects and cannot silently supply this task's gains.

Results and decisions are appended below as they are observed.
