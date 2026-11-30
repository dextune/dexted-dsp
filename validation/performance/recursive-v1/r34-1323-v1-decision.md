# R34 v1 — reject native batch-local gamma context

2026-11-30, Technobot Intel N100, CPU 0, CPython 3.12.3, GCC 13.3,
Release, Boost 1.83. Fresh accepted production source (repaired R32 and
earlier R25). Diagnostic declaration/checkpoint 6d04ab87dc196d49d1dc41497bbcd2df20240c93;
candidate frozen locally at 64ff75f1514be34e8f846a5d9104f997d5bf4cc2.
The complete candidate patch and three changed-file hashes are preserved;
no candidate production source is integrated.

The separate native predicate diagnostic found zero mismatches across
73,728 rows. Arithmetic (including width selection) was 73.9–97.0% of
instrumented phase sums, not an attainable speedup. Implemented batch-local
lazy typed squared gamma reuse and shared decode/width selection, with
optional cache failure fallback, preserved exact arithmetic and per-row
status. This was a distinct native route, not another R30/R31/R33 rerun.

## Correctness and execution

- Exact gate: 294,912 status comparisons across baseline/candidate
  batch/scalar paths against independent Fraction fixture statuses, zero
  mismatches. Extra native tests cover invalid gamma, null/empty/singleton,
  canaries, mixed invalid/unstable order and 512 raw IEEE rows per precision.
- Candidate Release CMake/CTest 5/5. Full native-enabled Python 3.12.3
  suite 456 passes / 460 methods (three delegated cgroup skips, one optional
  SciPy skip). All actual launcher exits 0.
- Linux allocation fault review observed five injected faults, no test
  errors; optional allocation failure recovered, persistent failure
  remained row-local. Both Boost-header compiler warnings in the fault
  harness are retained; finite fault tests are not a universal proof of
  allocation equivalence.

## Finite comparisons and decision

Two predeclared complete comparisons, 54 distinct cases each, one first
call, three warmups and 30 AB/BA pairs. Independent audit checked all
7,344 sample rows (6,480 paired rows), source/library/driver/fixture
hashes, every status hash, p50/p95/p99, actual worker and launcher exits,
and byte-for-byte gzip restoration. Both runs and the audit exited 0.
No further identical or selective timing is authorized.

All 12 minimum-positive-binary64-subnormal gamma cases of size 32/4096
achieved repeated >=5% full status-roundtrip median reductions. For 4096
rows, reductions ranged 17.26–29.25% and 17.98–28.71% in runs A and B.
However, three protected cases repeatedly failed the p95 gate:

| Precision / fixture / gamma / rows | A p95 increase | B p95 increase |
| --- | ---: | ---: |
| f32 random / 0.1 / 1 | 24.794954% | 33.145410% |
| f64 dyadic / min subnormal / 1 | 11.269541% | 7.804711% |
| f64 random / 0.1 / 32 | 9.435597% | 9.938356% |

Ordinary-gamma kernel regressions are also observed: f64 dyadic gamma 1,
4096 rows, median paired kernel reduction -11.12% / -10.08% (negative
means slower). Do not attribute the protected tails to a proven mechanism
or discard them. **Reject R34 v1.** The subnormal wins do not offset the
protected failures. The accepted production source is unchanged.

This experiment measures native C ABI predicates with fresh packing,
canonical JSON *status* encoding/decoding and independently computed
Fraction statuses (precomputed for the separate predicate-only scope).
It is not the frozen mathematical proof producer+canonical proof JSON+
independent consumer experiment, and establishes no audio performance.
Candidate Python 3.10/3.13, candidate CI and full proof qualification
were not performed after rejection; there is no adoption claim.

## Resume

Read latest main and actual owner state. No further timing of v1 or
threshold-only rescue. Reprofile tangent workloads on the current accepted
source and consider P3 complete signed fraction-free Sturm chain, with
proof of positive normalization, exact sign and work/bit rejection boundary
and preserved callback/exception order. If the required conservative
admission is not defensible, select P1 quotient-to-norm or a distinct
native cascade producer/independent consumer allocation route; declare
scope and finite comparisons first. Native proof paths, memory/layout,
and parallelism remain unqualified. This is not exhaustion.

Machine-readable all-case decision: r34-1323-decision.json. Pair archives
are lossless gzip of the original JSON bytes, whose hashes and sizes are
in that decision and independently checked by r34-1323-audit.py. The
original frozen archive adapter only accepts the original proof-driver
schema; separate predicate evidence is inventoried in the R34 manifest
rather than changing that adapter or historical archive index. All original
raw JSON files also remain in the independent experiment checkout.
