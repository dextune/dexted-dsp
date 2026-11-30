# R34 v1: batch-local exact gamma context
Declared before implementation, 2026-11-30 13:27 KST. Baseline main
403e533e730b0dd04d2664bfc1c2975259be856d. The separate N1 baseline profile
completed 18 cases / 73,728 rows, no ABI/diagnostic/Fraction mismatch.
Counts: fixed64 11,468; fixed128 3,305; cpp_int 51,581; invalid 4,914;
early stability rejection 2,460; observed overflow fallback/exception 0.
Instrumented arithmetic (including width selection) accounts for 73.9–97.0%
of measured phase sums; decode 1.5–16.1%. These include clock overhead, are
not attainable speedups, and do not isolate gamma work itself.

Hypothesis: remove repeated gamma validation/decoding, width calculation,
and exact numerator/denominator squaring within one C ABI batch. Lazy
typed gamma squares may be reused for 64/128 and arbitrary precision,
only within the call. No caller data or proof cache; no scalar ABI change.
Keep row finite validation before stability, width formula and checked
overflow fallback, exact signs and per-row -2 handling. Optional preparation
failure must disable that cache and retry the original arithmetic on the
same row; do not skip row validity or turn a failed setup into batch-wide
error. Cache construction is bounded by binary64 exponent/mantissa;
no new explicit resource limits. Allocation-failure sequence may differ
because allocations are eliminated; contract is per-row error and no
mathematical acceptance from failed arithmetic. Review this explicitly,
including allocation fault injection before adoption. Count<=1 retains
literal path. No proof API changes. Preserve original Python evidence.

Freeze one candidate patch and independent checkout. First run exact
status comparison against all 18 stored fixtures, baseline scalar and
independent Fraction statuses, plus invalid gamma, null pointers, empty
batch, singleton, strict equalities, mixed invalid/unstable order, and
random IEEE controls. Run native CMake/CTest and full native-enabled
Python regression. On failure stop timing and preserve patch/receipts.
If passed, a separate diagnostic comparison is authorized: exact existing
18 native diagnostic fixtures, 4096 rows, and prefixes of 1 and 32 rows
as protected batch-size controls; each case first call, 3 warmups, 30
alternating AB/BA paired calls on CPU0, same compiler Release build,
same input and output layout, fresh ctypes packing within interval,
canonical JSON status transport and comparison to independent Fraction
oracle statuses (oracle constructed independently before timing for this
predicate-only scope). Record all samples and p50/p95/p99, CPU, RSS,
fixture/source/driver/library hashes, all errors and actual launcher exit.
Run exactly two full comparisons, no selective repetition. Kernel-only
time is diagnostic, not full proof roundtrip timing. If timing is done,
no adoption until repeated target median gain >=5%, no repeated protected
p95 >5% or other material regression under the established gate, full
source-specific Python 3.10/3.13 and CI, native validation, allocation
fault review and separately scoped proof/canonical consumer verification.
Native scalar predicate has no proof transport; the original frozen
Python proof protocol is unchanged and is not replaced by these new data.
If any gate is incomplete, keep candidate off main and record next action.
