# Bounded continuation after the R32 repair and closed candidates

Date: 2026-11-30 UTC. This document reconciles the recorded qualification
histories and preserves an untested next-cycle backlog. It supplies no new
performance measurement or optimization-exhaustion finding, and changes no
production code, test, workload, resource limit or adoption criterion.

## Baseline and evidence status

The retained production line is **R25 plus the R32 integer Bernstein
transform, with the module guard correctness repair published in
`25c759214edc89628bb991cc476f4d470d26f53d`**. The remote metadata checkpoint
`1969d00016f3b44ba46033113fe84c46860a8f65` carries that source. Use the
latest accepted main recorded in [the continuation ledger](RECURSIVE_OPTIMIZATION_V2.md)
for the next experiment, and pin its complete source map before measuring.
Do not reuse a rejected candidate worktree or add old gains to a new
baseline's gains.

The current reconciliation joins local checkpoint
`3907d686719f8ab359fd8812df4bb4a0f278fb0a` and remote checkpoint
`1969d00016f3b44ba46033113fe84c46860a8f65`, preserving their common history
once. The original R32 performance gains and local R30c decision belong to
AMD EPYC / Python 3.12.14. The six incoming module guard/R30d reports belong
to Intel N100 / Python 3.12.3. Keep their source and host identities attached
to every result: timing samples, percentages and improvements from these
campaigns must not be pooled or added together.

| Work | Evidence status | Consequence for this backlog |
|---|---|---|
| R32 | The integer transform was adopted in `84d0fc5`; the module guard correctness repair was published in `25c7592`. The original EPYC experiment has 16 repeated >=5% gains and approximately 35–37% maximum reductions. The separate N100 repair qualification has 22 focused passes, five CTest passes, a 460-method native suite with three cgroup skips, two hybrid37 comparisons and three successful published GitHub workflows. | Retain the repaired source. The repair supplies no new speedup claim; its seven small repeated negative medians and two isolated adverse tails remain recorded. Neither experiment implies universal nonregression. |
| R26 | Rejected after four complete matrix comparisons. | The per-column admission strategy did not pass qualification; its observed gains and losses remain evidence. |
| R27 | Withdrawn after correctness repairs and failed finite performance qualification; production was restored byte-for-byte to R25 before R32. | Integer Jury gains are historical, not retained production gains. Another row threshold alone is not a new structural strategy. |
| R28 | Rejected after four comparisons of the shared norm primitive. | Shared admission overhead and insufficient qualified gain cannot be hidden by reporting the arithmetic saving alone. |
| R29 | Rejected after the two primary hybrid comparisons and the predeclared null/reversal. | Preserve the reviewed float32 source and every adverse result. The source-following tangent tail and failed exemption conditions remain part of the rejection. |
| R30 | Rejected after a concrete protocol counterexample despite measured gains. | Its timings do not qualify a repaired successor; preserve the failed source and diagnostics. |
| R30b | Rejected after four comparisons on R32: no repeated material original18 gain, repeated dense2/3 prepared slowdowns of approximately 10–17%, and nine repeated m4d8 supplementary gains. | Keep both gains and regressions. No favorable rerun or null/reversal rescued these material slowdowns. |
| R30c | Rejected on EPYC after four primary comparisons and four predeclared null/reversal diagnostics. Nine m4d8 gains remain, but none of five repeated adverse p95 cases meets the exemption; two reversal tails remain above 5%. Its native suite has 478 methods, 475 passes and three cgroup skips. A later remote review also found the module-admission defect. | Preserve the completed performance rejection and the later correctness finding. Remote supersession for new execution by R30d does not cancel R30c's eight reports or final decision. No more identical reruns or another threshold-only rescue. |
| R30d | Rejected on N100 after four separate comparisons against repaired R32: constant/prepared32 p95 increases +6.512447% / +5.375624%, despite three supplementary targets with repeated >=5% gains. Its own 25 focused tests and 485-method native suite pass with three cgroup skips; all 139 gate hashes match the timed integration. | Preserve its own source, gains, losses, raw reports and gates. R30c validation/timing cannot qualify this revision. No production merge or further timing of the closed identity. |
| R31 | Rejected after four comparisons on original R32: no workload has repeated >=5% median gain, and none has repeated >5% adverse p95. The candidate's native suite has 483 methods, 480 passes and three cgroup skips. | The untimed return-value diagnostic confirms successful native bulk work on the examined m4 input; original dense3/dense4/zero coefficients are m2 controls. The separate remote module review reuses the same observations and adds no new timing campaign. |

The original R32 results are in the
[first comparison](../../validation/performance/recursive-v1/r32-integer-bernstein.json.gz)
and [confirmation](../../validation/performance/recursive-v1/r32-integer-bernstein-confirm.json.gz).
The separate repair, published CI, and R30d decision are in the
[module guard repair record](RECURSIVE_MODULE_GUARD_REPAIR_20261130.md).
R29's [decision](../../validation/performance/recursive-v1/r29-decision.json),
R30b's [source map](../../validation/performance/recursive-v1/r30b-v3-source-map.json),
R30c's [final decision](../../validation/performance/recursive-v1/r30c-decision.json),
and R31's [frozen patch](../../validation/performance/recursive-v1/r31-initial-capability-final.patch),
[repair record](../../validation/performance/recursive-v1/r31-initial-capability-repair.json)
and [activation analysis](../../validation/performance/recursive-v1/r31-activation-analysis.md)
retain their separate identities and adverse evidence.

All seven R31-prefixed evidence files in its candidate worktree were compared
with the then-current main: five were already byte-identical, two were copied,
and none was overwritten or conflicted. Later cold-capability evidence had
already been recorded directly in main. The
[transfer manifest](../../validation/performance/recursive-v1/r31-evidence-transfer.json)
retains the paths and hashes; this transfer did not integrate R31 production
code. The later [remote review](../../validation/performance/recursive-v1/r31-module-review-20261130-audit.json)
and [deduplication record](../../validation/performance/recursive-v1/r31-module-review-20261130-deduplication.json)
confirm the same four original reports rather than another measurement set.

R30d's [independent audit](../../validation/performance/recursive-v1/r30d-v1-independent-audit.json)
checks its 108 report-case observations, 7,344 batch rows and 411,264 proof
hashes. Its [archive index](../../validation/performance/recursive-v1/r30d-v1-archive-index.json)
retains all four rejected comparisons. These are distinct N100 measurements;
none replaces the completed EPYC R30c experiment.

## Reconciled inventory and validation scope

| Retained phase evidence | Reports | Report-case observations | Scope |
|---|---:|---:|---|
| Historical EPYC checkpoint through R30c | 47 | 1,477 | Includes original R32 adoption, rejected candidates and finite null/reversal controls. |
| N100 R32 module guard repair | 2 | 74 | Separate correctness-repair nonregression qualification; no new speedup claim. |
| N100 R30d | 4 | 108 | Separate repaired-candidate experiment, rejected. |
| Phase union | 53 | 1,659 | Repeated/control observations are counted; this is not a count of distinct workloads. |

The [index resolution](../../validation/performance/recursive-v1/merge-archive-index-resolution.json)
preserves all disjoint reports and the R27 withdrawal labels. Its 134-entry
global index also includes earlier phases; it is not a 134-report count for
this continuation. The incoming
[evidence audit](../../validation/performance/recursive-v1/merge-remote-evidence-audit.json)
passes for the six new reports, all 182 added observations, their source and
host identities, and the R31 deduplication. The R31 module review is not
counted again in the 53-report union.

The [incoming-source review](../../validation/performance/recursive-v1/merge-r32-source-after.json)
approves the repair in the isolated `1969d00` tree: 140 source/test/tool/native
hashes remain unchanged, and the native-enabled suite records 460 methods,
457 passes and three explicit cgroup skips. The
[review receipt](../../validation/performance/recursive-v1/merge-r32-independent-review.launcher.json)
and [suite receipt](../../validation/performance/recursive-v1/merge-r32-native-suite.launcher.json)
record actual exit 0. These are completed incoming-source checks, not a
relabeled run of the old `84d0fc5` suite.

The [pre-merge checkpoint audit](../../validation/performance/recursive-v1/final-checkpoint-integrity.json)
remains unchanged historical evidence for its 47 reports, 331 artifacts,
recorded document hashes and equality of 90 source/test files to `84d0fc5`.
It does not certify the repaired source or the merged documentation/index.
The separate [combined-checkpoint integrity audit](../../validation/performance/recursive-v1/merge-checkpoint-integrity.json)
has passed with [actual exit 0](../../validation/performance/recursive-v1/merge-checkpoint-integrity.launcher.json):
the merged 90 source/test files are byte-identical to 1969d00, all 53
archives restore their original declared bytes, and both host cohorts remain
separate. Its four adopted report entries represent two historical R32
comparisons and two repair comparisons. The
[current qualification snapshot](../../validation/performance/recursive-v1/qualification-status-20261130.json)
and [unchanged prior snapshot](../../validation/performance/recursive-v1/qualification-status-20261130.pre-merge.json)
preserve the source transition without relabeling old measurements.

## First action for the next cycle

Reprofile the actual accepted source before choosing a new implementation.
Use separate diagnostic records for allocation counts, operand sizes and
call attribution; preserve the frozen timed drivers. An instrumented
function's cumulative time is not an attainable end-to-end speedup.

Existing observations justify questions, not current percentages. V2 records
R25 dense4/prepared128 producer ratio reduction at 0.088 s and consumer input
vector construction at 0.034 s within a 0.307 s profiled batch. The earlier
[results ledger](RECURSIVE_OPTIMIZATION_RESULTS.md) records R19 tangent
remainder and endpoint costs and a substantial Bernstein conversion share.
Those sources, paths and baselines differ across the recent candidates.
Do not pool their times or assume the same bottleneck survives acceptance.

For the next baseline, retain at least these diagnostic questions:

1. In matrix m3/m4, degree8/16 and prepared32/128 workloads, how much time and
   allocation remain in quotient contraction, construction of output
   `Fraction`/`Q` objects, rescaling for norms, entry square roots, and the
   independent consumer? Include scalar, degree0/1 and zero controls, even
   when the proposed algorithm will not handle them.
2. In broad hybrid covers, how many internal nodes repeat denominator
   compilation and Fraction edge reconstruction after the root basis change?
   Record polynomial degree, leaf count, depth, operand-bit distributions,
   exact work debits and conservative-admission miss counts.
3. In tangent and equality controls, what fraction of the accepted source's
   complete roundtrip is still spent in the Sturm chain? Record remainder
   degree sequences, normalization/gcd counts and peak intermediate sizes.
4. For native APIs, separate native arithmetic, ABI entry, Python validation
   and packing, proof export, serialization and independent consumption.
   The current Python timing cohorts do not answer this question.

## Bounded next-cycle queue

The following are **untested hypotheses**. Select one implementation at a
time from observed remaining cost; do not implement all routes as an
unattributed bundle. Screening can close a route as insufficiently supported
without timing a speculative implementation. That closes this finite route,
not the repository's optimization space.

### P1: carry the quotient's integer representation into norms

**Boundary to inspect.** In
[matrix_quotient.py](../../src/python/dexted_dsp/experimental/matrix/matrix_quotient.py),
`_quotient_coefficients_ratios` performs exact integer contraction, constructs
`Q(F(real, denominator), F(imag, denominator))` matrices, and `_certify` then
passes each matrix to the current
[`_norm_upper`](../../src/python/dexted_dsp/experimental/matrix/matrix_tail.py). The rejected
[R31 candidate](../../validation/performance/recursive-v1/r31-initial-capability-final.patch)
also retained this boundary and extracted Fraction numerator/denominator
pairs to build squared magnitudes; that candidate is not the production source.
The consumer similarly materializes reduced matrices in
[matrix_quotient_verify.py](../../src/python/dexted_dsp/experimental/matrix/matrix_quotient_verify.py)
before `_check_norms` calls its independent
[`_norm_valid`](../../src/python/dexted_dsp/experimental/matrix/matrix_tail_verify.py).

**Different strategy.** Keep owned scaled integers across the producer's
reduction-to-norm boundary and construct only the exact rational values
needed by the existing norm choice and wire report. Start with the producer
alone. A later consumer version would need its own derivation and admission;
producer scales or receipts cannot certify consumer arithmetic. This
eliminates an intermediate representation rather than optimizing another
Fraction operator or repeating R30b's input compiler.

**Decision questions.** On the retained repaired-R32 source, are output
Fraction construction, gcd normalization, Q construction and norm denominator
recovery still a
material combined cost? How many reduced matrices and nonzero cells are
materialized per request? Is the remaining norm cost instead dominated by
`sqrt_upper`, which this change would not remove? Measure the complete
admission/dispatch overhead on miss and small-control paths as well.

**Required invariants.** Preserve reduced-degree trimming, exact coefficient
norm wire values, both old component bounds, every cell-square bound and
its order, Frobenius accumulation, all existing roots, and the induced-product
check. A losing norm branch is not currently optional: it can still fail a
resource check or invoke an instrumented dependency. Preserve those effects
or prove a separate conservative admission that excludes them before
skipping anything. Retain literal paths for unsupported types, hooks and
tight caps. Do not put a new per-cell admission into shared `Q.norm_squared`.

### P2: retain integer state across the complete Bernstein cover traversal

**Boundary to inspect.** The consumer's
[`_verify_cover`, `_split`, `_split_integer`](../../src/python/dexted_dsp/certification/verify_hybrid.py)
currently pass Fraction edge lists between nodes. The accepted R14-derived
splitter recompiles a common denominator and reconstructs exact Fraction
edges at each split. R32 changes the root basis transform but returns
Fractions; it does not change this traversal representation.

**Different strategy.** Store an integer coefficient vector and positive
scale for each owned traversal node. Midpoint subdivision can retain that
representation and check leaf signs directly. Determine whether one bounded
scale per child, with normalization only when justified, removes repeated
denominator compilation and edge-object creation across a whole cover.
This is a traversal redesign, not another copy of the already implemented
integer splitter or R32's isolated basis conversion.

**Decision questions.** How much accepted-baseline time lies specifically
in per-node gcd/LCM, Fraction construction and conversion? Do cover depth
and integer growth make delayed normalization more expensive than the
objects it saves? What proportion of current covers would satisfy a
request-wide conservative bound? Root-only, direct and Sturm controls must
retain their full timing coverage.

**Required invariants.** Keep supplied cover validation, ordering, gap and
overlap rejection, node/depth counts and traversal order. Preserve original
logical work, including `degree*(degree+1)` per split, and every historical
bit/quota refusal, including checks before cancellation. A positive
polynomial does not make an invalid supplied cover acceptable. Any
unsupported budget/Fraction protocol must follow the complete literal path;
failed optional admission must not consume the budget. The native C++
producer's existing integer representation is not an independent consumer
oracle or permission to share its proof logic.

### P3: replace the whole rational Sturm chain, not its isolated helpers

**Boundary to inspect.** The consumer's
[`_normalized`, `_remainder`, `_sturm`](../../src/python/dexted_dsp/certification/verify_hybrid.py)
repeatedly normalizes rational polynomials, performs rational Euclidean
elimination, and evaluates both endpoints. Its returned claim contains
variation counts, root count and sign at zero, not the chain coefficients.

**Different strategy.** Investigate a consumer-owned fraction-free signed
primitive or subresultant remainder sequence, carrying positive scales and
integer endpoint signs through the complete chain. Derive its signs from
the current normalization by the absolute leading coefficient; an arbitrary
pseudo-remainder sequence is not automatically an equivalent Sturm chain.
R22 only changed endpoint/remainder helpers and left `_sturm` unchanged.

**Decision questions.** Does the complete chain remain material after R32?
Are normalization and rational allocation dominant over integer arithmetic?
What degree drops, zero/repeated factors and coefficient sizes occur in the
actual tangent controls? Can a conservative bound prove every old checked
prefix fits without recreating the expensive rational chain?

**Required invariants.** Establish exact endpoint and variation equivalence
against the unchanged rational implementation, including zero endpoints,
repeated roots, signed leading coefficients and cancellation. Recover the
same logical work from the original elimination/normalization degree
sequence, and preserve old refusal order and partial budget state on
fallback. Keep producer construction and canonical claims unchanged.
If preserving these semantics needs almost the entire old computation,
record that reason and close this proposal rather than weaken the contract.

### N1: qualify the existing native batch and allocation paths separately

This is the first native coverage task, not a performance assertion. The
repository has native exact predicates, proof producers and consumers, while
the recursive 18/36/37 cohorts measure Python certificate roundtrips.
Native correctness tests passing does not measure native throughput.

The [README](../../README.md) explicitly describes offline mathematical
verification and excludes audio-processing acceleration and proved audio
throughput. The inspected native entrypoints below operate on coefficients
and proofs. No sample-processing audio callback was identified. Therefore
these Python results establish neither exhaustion of native verification
nor improvement/exhaustion of an audio engine outside the current scope.

| Existing path and source | Priority profile question and possible structural route | Existing validation anchors |
|---|---|---|
| `dexted_dsp_biquad_f32/f64`, `dexted_dsp_batch_f32/f64` in [c_api.cpp](../../src/cpp/src/c_api.cpp), with `decode_biquad`, `evaluate_biquad`, `biquad_integer_decision` in [biquad.hpp](../../src/cpp/include/dexted_dsp/biquad.hpp) | The current batch loops through the scalar ABI entry. How much cost is repeated gamma decoding/width preparation, fixed-width dispatch, arbitrary-precision allocation and exception boundaries? Record actual 64/128-bit path and fallback frequencies before considering one preparation per batch or a different bounded storage layout. | [test_biquad.cpp](../../src/cpp/tests/test_biquad.cpp), [test_native_precision.cpp](../../src/cpp/tests/test_native_precision.cpp), [native_precision_audit.py](../../dev/tools/validation/native_precision_audit.py). Preserve exact FP32/FP64 semantics, strict signs, overflow fallback, null pointers, output order and per-row error codes. |
| `prepare_cascade`, `multiply`, `bernstein_scaled`, `split_scaled`, `positive_cover` in [cascade.hpp](../../src/cpp/include/dexted_dsp/cascade.hpp) | Are vector/cpp_int allocations, polynomial convolution, content/gcd reduction or subdivision dominant? Quantify vector capacity churn and integer-size distributions before investigating reusable bounded workspaces or a different multiplication layout. The native producer already retains integer Bernstein coefficients. | [test_cascade.cpp](../../src/cpp/tests/test_cascade.cpp), [test_native_proof.cpp](../../src/cpp/tests/test_native_proof.cpp), [native_cascade_differential.py](../../dev/tools/validation/native_cascade_differential.py). Preserve full-request validation precedence, cover order, depth/node/bit limits and UNKNOWN behavior. |
| `verify_cover`, `positive_on_leaf` in [verify.hpp](../../src/cpp/include/dexted_dsp/verify.hpp) | The independent consumer performs rational translation for every leaf. How much work repeats in leaf powers, basis coefficients, rational normalization and temporary vectors? Any amortization must remain consumer-owned and preserve the existing operation budget. | [test_native_verifier.cpp](../../src/cpp/tests/test_native_verifier.cpp), [test_native_proof.cpp](../../src/cpp/tests/test_native_proof.cpp), [test_native_verifier.py](../../dev/tests/integration/test_native_verifier.py). Keep unordered complete-cover support, gaps/duplicates/overlaps, depth128, exact signs and resource-limit status. |
| `NativeBiquad.certify`, `NativeCascade.check/certify/certify_bytes` in [native.py](../../src/python/dexted_dsp/runtime/native.py), proof export in [c_api.cpp](../../src/cpp/src/c_api.cpp) | Separate Python validation and ctypes packing from kernel time and JSON/independent consumption. How often does the inline proof buffer require a second complete native computation? Measure immutable input-copy and capacity costs before considering a compatible preparation path. | [test_native_precision.py](../../dev/tests/integration/test_native_precision.py), [test_native_proof.py](../../dev/tests/integration/test_native_proof.py), [test_native_proof.cpp](../../src/cpp/tests/test_native_proof.cpp). The [ABI](../../src/cpp/include/dexted_dsp/c_api.h) promises recomputation, no retained proof cache, untouched insufficient buffers and complete-proof flags; an opaque retained-proof handle would be a separately specified API, not a silent optimization. |

The historical [native batch harness](../../benchmarks/biquad/kernels.cpp) and
[benchmark runner](../../benchmarks/biquad/run.py) provide existing entrypoints and
fixtures, but [their report](../../benchmarks/README.md) explicitly separates
native batches from Python per-call overhead. The historical environment
and protocol are not the current recursive source-pinned comparison. A new
native campaign must predeclare its own fixed workload/precision mix,
compiler/options, batch sizes, memory bounds, concurrency, complete proof
requirements and finite adoption rule before timing. Preserve historical
results; do not relabel their throughput as new evidence.

Memory-layout and parallel-throughput routes also remain unmeasured. The
existing C ABI specifies rows of five coefficients and ordered outputs;
internal packing must include conversion cost and preserve that contract.
Parallel independent rows may be investigated only with the same declared
core count and resource budget on both sources. Adding cores to a candidate
cannot supply a speedup in the frozen single-CPU Python comparison. SIMD
floating approximations cannot replace exact acceptance predicates.

## Prior failures constrain these experiments

These constraints come from the complete
[earlier results](RECURSIVE_OPTIMIZATION_RESULTS.md) and
[continuation ledger](RECURSIVE_OPTIMIZATION_V2.md), not only successful runs.

| Prior route | Constraint on the continuation |
|---|---|
| R08 value cache | Repetition-dependent savings did not justify miss/admission cost on the full corpus. Do not restore the same cache with tuned hit thresholds. |
| R26 per-column admission | Repeated setup failed to provide sufficient broad gains. A new representation should amortize admission at an owned request boundary, and count its cost. |
| R28 shared `Q.norm_squared` guard | Shared scalar dispatch overhead and tails defeated the narrow arithmetic saving. R31 separately tested producer-only bulk admission and was also rejected for insufficient material gain. |
| R14/R17 and R18b | Integer midpoint splitting and duplicate-factor reuse are already historical work; only the qualified composite was retained. P2 must remove a different cross-node conversion boundary. |
| R22/R23/R24 | Local endpoint/remainder helpers and their Bernstein bundle had unresolved source-following tails; the standalone producer endpoint route lacked repeatable material gain. R32 isolated the basis transform and was adopted with its later module guard repair. P3 must change the full chain, not rerun those helpers. |
| R27/R29 | Large target gains and literal arithmetic on small controls did not establish nonregression. Full protected cohorts, source-normalized reversal and retained adverse observations remain necessary. Do not infer scheduler/GC causality from source shape. |
| R30 versus R30b | A timed candidate with a concrete compatibility failure cannot qualify its repaired successor. Preserve failed sources, callbacks, diagnostics and receipts, then measure the repaired immutable identity afresh. |
| R30c/R30d | Preserve both the EPYC R30c final rejection and the separate N100 R30d rejection. A module guard repair does not erase a failed tail, and changing host/source does not allow adding or pooling gains. |

All fast-path admissions must account for the actual named constructor,
accessor, arithmetic, metadata and primitive dependencies they skip.
Pre-import hooks, raw descriptors, ABC registrations, deleted slots and
finalizers and foreign module lookups have produced real counterexamples in
this series. Admission must validate module identity/type before an optional
namespace probe can invoke a caller accessor. A snapshot
of a foreign initial hook is not evidence that it is the native protocol.
The cost of preserving compatibility belongs in the measured candidate.

## Finite execution and stopping statements

R32 and its published module guard repair are retained. R27 is withdrawn;
R26, R28, R29, R30, R30b, R30c, R30d and R31 are rejected. The
combined-checkpoint integrity audit has passed. Record a new profile of the actual
accepted source and choose at most one of P1, P2, P3 or the N1 qualification
task for a separately declared next cycle. Before implementation, record its
target, expected eliminated work, guard/fallback scope, exactness and
resource argument, candidate source identity and finite evaluation plan.

Python candidates retain the existing
[v1 contract](RECURSIVE_OPTIMIZATION_V1.md) and
[v2 measurement rules](RECURSIVE_OPTIMIZATION_V2.md): all applicable original
and supplementary cases, first call, three warmups, 30 AB/BA pairs, fresh
preparation, canonical transport and independent consumption. Require the
full native-enabled correctness gate on the actual integration baseline,
exact proof/decision agreement, two complete primary comparisons and the
unchanged median/tail criterion. Declare any finite null/reversal before
executing it, preserve every adverse case, and do not search for favorable
identical reruns.

If a route fails screening or qualification, record whether the reason was
insufficient remaining scope, admission overhead, integer growth,
compatibility/resource mismatch, or measured regression. Do not invent a
cause when the evidence only establishes failure.

Other untested ideas, such as exact bounded-radix packing of quotient dot
products or proved pruning of a norm branch that cannot win, are not in this
implementation queue. The former first needs evidence that contraction
loops dominate on the accepted source, without assuming rejected R30b gains; the latter must preserve the roots and resource
checks that the current algorithm executes even on the losing branch.
Their existence, the native coverage gap, and any unresolved queue item
preclude a repository-wide exhaustion claim. A later practical stop report
must state the measured scope and bounded routes actually closed, and list
what remains untested.

### 2026-11-30 12:29 KST checkpoint: R33-1218

Current accepted-source profiling is now available (91 instrumented
batches). P2 v1 was implemented, frozen and rejected at the independent
correctness gate, before any timed comparisons; its callback/exception
counterexamples, source patch, test logs and launcher receipts are
preserved in the [R33 decision](../../validation/performance/recursive-v1/r33-1218-v1-decision.md).
Do not reuse v1 as an eligible timing candidate. Investigate a separately
declared integer-cover representation that preserves literal comparisons
and debit/exception order, or a conservative comparison-elision admission
with no speculative callback or ABC cache warming. If that boundary is
not defensible or eliminates the benefit, select the distinct P3 signed
fraction-free Sturm or P1 quotient-to-norm route based on current profiling.
N1 remains unqualified. Re-read main and owner state before any new work.

### 2026-11-30 13:27 KST checkpoint: R34 native diagnostic

R33 v1 remains rejected. N1 has a fresh separate native predicate profile:
18 cases, 73,728 rows, zero status mismatches against the independent
Fraction oracle; all three observed launcher exits 0, baseline CTest 5/5.
Arithmetic accounts for 73.9–97.0% of instrumented phase sums, not an
end-to-end speedup. See the [diagnostic declaration](../../validation/performance/recursive-v1/r34-1323-native-diagnostic-plan.md),
[lossless evidence map](../../validation/performance/recursive-v1/r34-1323-diagnostic-evidence-map.json)
and [pre-implementation candidate plan](../../validation/performance/recursive-v1/r34-1323-candidate-plan.md).
Candidate R34 v1 is not adopted or measured yet; independent batch-local
gamma context to be frozen and tested. P1/P3 and native proof coverage remain open.

### 2026-11-30 13:35 KST checkpoint: R34 v1 rejected

R34 was implemented, frozen and tested in a separate checkout.
[Decision and resume](../../validation/performance/recursive-v1/r34-1323-v1-decision.md):
two finite comparisons, 12 repeated target gains, three repeated
protected p95 failures; reject without further timing. All raw records,
source patch, hashes, actual exits and correctness failures/limitations
are retained. The pre-merge qualification snapshot and historical archive
index are unchanged; the later append-only ledger records R33/R34.
Production remains repaired R32 plus earlier accepted changes.
Next: reprofile tangent workloads and derive P3 signed fraction-free
Sturm chain with exact rejection/callback invariants, or select P1 /
distinct native proof allocation path if the admission proof fails.
Read fresh main and owner before execution. No exhaustion finding.

### 2026-11-30 14:27 KST checkpoint: R35 arithmetic screen passed

P3 has a distinct standalone signed primitive integer-chain implementation
and a successful finite arithmetic/resource feasibility screen. See the
[declaration](../../validation/performance/recursive-v1/r35-1420-plan.md),
[decision](../../validation/performance/recursive-v1/r35-1420-decision.md)
and [evidence map](../../validation/performance/recursive-v1/r35-1420-evidence-map.json).
No production integration or paired performance timing yet. Latest accepted
production remains repaired R32 plus earlier retained work. Next checkpoint:
prove a conservative side-effect-free Fraction/budget/ABC admission (or
retain literal control operations with a separately derived debit proof)
before freezing an integrated P3 candidate. Account for its cost on the
three actual degree-four tangent cases and all controls. If compatibility
cannot be defended, switch to P1 or distinct native proof allocation paths.
Do not rerun the standalone screen for favorable outcomes. Read fresh main
and active owner first. No exhaustion claim.

### 2026-11-30 15:35 KST checkpoint: R35b admission rejected

The standalone R35 signed integer arithmetic result is retained, not
repeated. R35b reference-attestation prototype 2299033 initially passed
17 case groups, all 37 fixture roundtrips and admitted the three actual
tangent cases. Independent inherited-constructor review of the unchanged
gate then found two decisive compatibility failures: 86 literal callbacks
were elided, and a raising constructor was changed to a successful claim
with a 49-unit debit. **Reject R35b**, no production change or paired timing.
See [decision](../../validation/performance/recursive-v1/r35b-1522-decision.md)
and [lossless evidence map](../../validation/performance/recursive-v1/r35b-1522-evidence-map.json).
Next: full raw MRO/super and nested-code dependency closure, including
trusted cold attestation, with a distinct compiled identity-check mechanism
if defensible; otherwise reprofile P1 or distinct native proof allocation.
Do not reuse this rejected admission or claim exhaustion. Read main and owner
before further work.

### 2026-11-30 16:35 KST checkpoint: R36 arithmetic screen passed; integration ineligible

P1 standalone integer quotient-to-norm representation (7cf3250) is
implemented and screened on all 54 matrix cases, 3,024 fixture proof
observations, 792 synthetic norm comparisons and 480 late-cap
comparisons. All match; three independent forwarding/raising hook
counterexamples prevent integration of the unchanged unguarded route.
[Decision and resume](../../validation/performance/recursive-v1/r36-1628-decision.md)
and [evidence map](../../validation/performance/recursive-v1/r36-1628-evidence-map.json)
preserve exact records. No production source change or paired timing.

Next: a defensible full native-protocol admission for P1 must cover the
known late and pre-import hooks, raw MRO/super, mutable code/closures,
ABC state and callback/refusal order before an integrated candidate
can be frozen. Account for admission overhead. Otherwise select the
distinct N1 native cascade proof allocation/convolution route: reprofile
the current C++ producer, proof export/packing and independent
consumption on a separately declared finite fixture cohort; quantify
vector/cpp_int allocation and operand-size churn before choosing a
bounded call-local scratch or multiplication-layout candidate. Preserve
all original validation and proof bytes and separately qualify the
complete native roundtrip. Do not repeat R34's predicate context or the
unguarded R36/R35b identities. Re-read latest main and owner first.
No exhaustion finding.

### 2026-11-30 17:44 KST checkpoint: R37 native producer rejected

[Decision](../../validation/performance/recursive-v1/r37-1735-decision.md):
R37 common-content fold passes exact arithmetic and proof/limit screen,
but two full native roundtrip comparisons show no repeated material gain.
Keep production unchanged; no favorable reruns. Independent consumption
dominates combined dense32 latency in the instrumented profile, but the
native/Python split is not yet established. Next declare and profile the
two independent consumers separately, with per-phase reconstruction,
convolution, leaf translation and rational basis work. Consider bounded
call-local rational weights or independent exact dyadic convolution with
literal operation/bit-debit/refusal equivalence if supported by the profile.
Preserve producer/consumer independence and all original frozen gates.
P1/P3 admission remains unresolved. No exhaustion or audio claim.

### 2026-11-30 18:32 KST checkpoint: R38 native consumer rejected

[Decision](../../validation/performance/recursive-v1/r38-1822-decision.md):
split profile 66/66 confirms Python independent consumption is dominant
(~53–59ms dense32), native ~16–18ms; native phase attribution is preserved.
R38 independent guarded integer Bernstein sign contraction passes corrected
2,692 exact debit comparisons, 66 proof cases, 468 ABI cap/tamper checks,
CTest 5/5; original 708 test-harness sentinel failures retained.
Two 66-case comparisons show three dense cases with repeatable >=5%
full median improvement (up to 6.02% in these repeated dense cases),
native subinterval ~22–24% faster, but three f32 uncertified cases repeat
p95 deterioration 8.86–42.87%. Reject under frozen gate; no favorable
reruns. Existing production unchanged. Next: distinct native dyadic
convolution/translation with literal prefix bounds, or independently
qualified Python reference protocol admission. Native reconstruction
and Python rational arithmetic remain substantial. Do not infer cause
from unchanged paths, or claim audio acceleration/exhaustion.

### 2026-11-30 19:24 KST checkpoint: R39 native convolution rejected

[Decision](../../validation/performance/recursive-v1/r39-1919-decision.md):
fresh 66-case split and phase profiles show native reconstruction remains
substantial (6.92/6.97ms dense32), but Python independent consumption is
dominant (~55–56ms). Distinct dyadic integer convolution passes 2,016 exact
comparisons, 66 proof cases, 468 ABI cap/tamper checks and CTest 5/5.
Two frozen 66-case roundtrips show four repeated material full-median
gains, but one repeated median and eight repeated p95 regressions. Reject
and preserve complete raw evidence; no favorable reruns. Production
unchanged. Next: profile Python independent rational reconstruction,
translation and admission costs, explore literal-operation-preserving
call-local immutable binomial-weight reuse only if distinct from existing
paths and callback/resource equivalence defensible; otherwise separate
native memory/throughput/parallel investigation. R35/R36 admission open.
Recheck fresh main/owner. No exhaustion or audio claim.

### 2026-11-30 20:32 KST checkpoint: R40 borrowed native magnitude rejected

[Decision](../../validation/performance/recursive-v1/r40-2025-decision.md):
fresh 66-case split confirms Python ~52–53 ms and native ~16–17 ms on
dense32. Borrowed rational-component magnitude inspection passes 2,699
exact comparisons, 66 canonical proofs, 468 cap/tamper comparisons and
CTest 5/5; isolated operator-new probe 304 calls/3,172,032 bytes to zero,
not a whole-verifier RSS claim. Two 66-case full roundtrips have eight
repeated material gains (four dense), zero repeated median regressions,
but four repeated p95 regressions. Reject, preserve complete evidence;
no favorable reruns or threshold-only rescue. Production unchanged.
Next: separately declare native memory/throughput scope with bounded
batches, allocation/worker overhead and original sequential scope
preserved; consider call-local scratch reuse or explicit independent
certificate parallel scheduling with bounded resources and result/error
order. Python literal scheduling remains an alternative if callback
equivalence defensible. Recheck main and owner first. No exhaustion.

### 2026-11-30 21:40 KST checkpoint: R41 cold batch diagnostic passed

[Decision](../../validation/performance/recursive-v1/r41-2126-decision.md):
fixed 66-case independent-certificate cold batches, one versus two
cores, complete producer/JSON/both consumers. Two frozen comparisons
repeat 26.56/26.64% batch median wall reductions and 23.61/29.12% p95
reductions; total CPU increases 35.04/33.77% and worker peak RSS sum
doubles. Exact ordered outcomes, 210 actual child exits zero, lossless
audit passes. This is a separate positive feasibility result, not
production adoption or original sequential nonregression. Production
unchanged. Next predeclare a bounded persistent-worker protocol,
separately quantify initialization, steady batch preparation/IPC and
cleanup, retain timeout/cancellation/error order and worker memory
limits, compare serial and two-worker policies without pooling cold
results. Preserve the original scope and all adoption gates. Recheck
latest main and owner; avoid overlapping Papercraft test/benchmark.
P1/P3 and other native resource paths remain open. No exhaustion.

### 2026-11-30 22:46 KST checkpoint: public exact matrix comparison

[Decision](../../validation/competitive-exact/external-20261130-7fa2/decision.md):
local N100 / CPython 3.12.3 / FLINT 3.6.0, original scope 810 measured
observations and 27 exact Gram checks. Expanded scope: 14 cases, four methods,
1,620/1,680 measured observations, 108/112 child exits zero. Four Disk children
reached CPU cap in the independent warmup Gram audit; no timed rerun. Quotient
passes the dual-block speed, p95 and exact upper-quality gate on 5/14 versus
FLINT direct and 2/14 versus independently checked FLINT. Dense speed-only
ratios are large but upper bounds looser, not qualified wins. Source unchanged.
Next: independently predeclare matched-upper threshold comparisons on dense
cases, measure tighter rigorous bounds and fraction-free external audit cost
without changing existing scope. Complete separate exact SOS SymPy/FLINT
comparison afterward. Recheck owner/main; no exhaustion, no production
adoption and no audio acceleration claim.

### 2026-12-01 01:27 KST checkpoint: matched exact norm target

[Decision](../../validation/competitive-exact/matched-20261201-e91a/decision.md):
N100 CPU0, 28 fixed targets, 560 measured observations, 112/112 child exits
zero, 126/126 PSD screens, lossless raw audit. Quotient proves 8/14 original
and 14/14 relaxed targets, FLINT checked proves all 28. Speed/p95 gate 2/14
original and 8/14 relaxed. Six stricter targets unknown; no speed claim
for them. No production changes or equally-tight bound claim for relaxed
targets. Fresh regression blocked by Papercraft lock, no test child.
Next complete regression/CI and existing exact SOS comparison; investigate
target-aware tighter proofs for six unknowns separately. Recheck owner
and remote main first; no exhaustion or audio throughput claim.

### 2026-12-01 02:30 KST checkpoint: exact SOS public comparison

[Decision](../../validation/competitive-exact/sos-20261201-b73c/decision.md):
frozen 33 cases, 4 methods, 264/264 children exit zero, 3960 timed samples.
All exact decisions agree, 32 valid Dexted proofs/rejections verified,
one invalid. Dexted speed/p95 gate wins 30/32 vs SymPy Python-ground
decision, 7/32 vs FLINT rational Sturm decision, 31/32 vs checked
SymPy+FLINT decision; median case speed ratios 2.205x, 0.227x, 2.757x.
FLINT decision faster on 24/32 aggregate p50s. No portable external
witness equivalence or audio throughput claim. Fresh local Python
regression 456 pass/4 skips with reused unchanged native build;
starting commit CI 11/11 passed, new CI pending. Initial audit
self-receipt bug retained, corrected audit passes; no timing rerun.
Production unchanged. Next prioritize six strict Crouzeix target
unknowns, then stronger fraction-free FLINT and SymPy FLINT-ground
SOS baselines in separately declared scopes. Recheck owner/main;
no exhaustion.

### 2026-12-01 03:28 KST checkpoint: documentation-only CI repair

Main 8f0e9ab CI run [46474105244](https://github.com/dextune/dexted-dsp/actions/runs/46474105244)
failed all six Python jobs at the repository layout check: README 8716 bytes,
above the existing 8000-byte limit. Five other jobs passed; competitive
reproducibility and engineering specification workflows passed. Preserve
the failed run. Move detailed competitive summaries to the benchmark
README, retain concise root results and links, do not alter layout limits,
production, drivers, fixtures or archived measurements. Papercraft r10
held the shared host exclusion lock and was actively rendering; no new
timing, local regression or native build is launched. New commit CI is
separate and must be checked before further claims. Next: six strict
Crouzeix target unknowns, stronger fraction-free FLINT SOS and SymPy
FLINT-ground baselines, as already specified. No exhaustion.

### 2026-12-01 04:23 KST checkpoint: stronger SymPy FLINT ground

[Decision and evidence](../../validation/competitive-exact/ground-20261201-c613/decision.md) preserve a separate exact SOS comparator cohort and all adverse outcomes. Production unchanged. Previous documentation-fix CI 11/11 passed. Next: six strict Crouzeix matched targets and fraction-free FLINT SOS comparator. No exhaustion or favorable reruns.

### 2026-12-01 primitive comparator checkpoint

[Decision and evidence](../../validation/competitive-exact/primitive-20261201-a829/decision.md). Production unchanged; next strict Crouzeix targets. No favorable reruns.
