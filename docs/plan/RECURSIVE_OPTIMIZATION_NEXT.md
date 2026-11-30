# Bounded continuation after R29/R30b/R31/R32/R30d

Date: 2026-11-30 UTC. This is a source review and next-cycle backlog, not a
performance result or an optimization-exhaustion finding. It changes no
production code, test, workload, resource limit or adoption criterion.

## Baseline and evidence status

Use **the latest accepted main recorded in
[the continuation ledger](RECURSIVE_OPTIMIZATION_V2.md)** for every new
experiment. Pin its complete source map before measuring. Do not silently
reuse a worktree based on an earlier candidate, or add old gains to a new
baseline's gains.

Current qualification checkpoint:

| Work | Evidence status | Consequence for this backlog |
|---|---|---|
| R27 | Withdrawn after correctness repairs and failed finite performance qualification; production was restored byte-for-byte to R25. | Integer Jury gains are historical, not retained production gains. A larger row threshold alone is not a new structural strategy. |
| R29 | Rejected after the two primary hybrid comparisons and the predeclared null/reversal. | The reviewed float32 implementation is preserved as evidence, not adopted. The source-following tangent tail and other failed exemption conditions remain adverse results. |
| R32 | The isolated transform was adopted in `84d0fc5`; its module guard repair is published in `25c759214edc89628bb991cc476f4d470d26f53d`. Qualification passes 22 focused tests, five CTest entries, the 460-method native-enabled suite (three cgroup skips), two hybrid37 comparisons and all three published GitHub workflows. | This repaired production source remains the baseline after R30d rejection. The original transform's 16 repeated >=5% gains and approximately 35–37% largest gains remain historical measurements of that experiment. The repair claims no new speedup; seven small repeated negative medians and two isolated adverse tails are retained. |
| R30b | Rejected after all four declared comparisons on R32: no repeated material gain on original18, repeated dense2/3 prepared slowdowns of approximately 10–17%, and nine repeated m4d8 supplementary gains. | Keep all improvements and regressions. No null/reversal or favorable rerun is used to rescue these material slowdowns. |
| R31 | Rejected after all four matrix comparisons: no workload has a repeated median reduction of at least 5%, and no repeated p95 increase over 5% was observed. The R32-context native suite passes 483 tests with three explicit cgroup skips. | Preserve the exact source, supported-version evidence, all gains and losses. A source-asserted activation/profile diagnostic distinguishes actual native work from admission attempts; it is not another performance trial. |
| R30c | Superseded for new execution after the same foreign-module admission defect was identified. Its frozen source and 478-method native suite with three explicit cgroup skips remain historical evidence. | Do not use R30c's correctness evidence or any earlier candidate timing to qualify the repaired successor. The native 4×4, degree-at-least-eight policy is preserved in R30d. |
| R30d | Rejected after all four declared comparisons: constant/prepared32 p95 increases +6.512447% / +5.375624% despite three supplementary targets with repeated >=5% median gains. Its own 25 focused tests and 485-method native-enabled suite pass with three cgroup skips; all 139 gate hashes match the timed integration. | Keep all gains, losses, raw reports and the frozen source archive. No production merge, null/reversal or further timing of this closed identity. Correctness passing does not override the failed protected control; repaired R32 remains accepted. |

The R32 observations are in the
[first comparison](../../validation/performance/recursive-v1/r32-integer-bernstein.json.gz)
and [confirmation](../../validation/performance/recursive-v1/r32-integer-bernstein-confirm.json.gz).
Its accepted correctness repair and separate N100 qualification are in
[the module guard repair record](RECURSIVE_MODULE_GUARD_REPAIR_20261130.md)
and [independent audit](../../validation/performance/recursive-v1/r32-module-guard-audit.json).
The measured repair comparator is `0221839`; the incoming `fd6c3a2` checkpoint
has identical production, test and tool sources and adds prior-workflow
evidence. The repair is now published in `25c7592`, the actual R30d comparator;
[all three GitHub workflows passed](../../validation/performance/recursive-v1/r32-module-guard-ci-observed.json).
R29's complete disposition is in its
[decision record](../../validation/performance/recursive-v1/r29-decision.json)
and V2. R30b's reviewed source is identified by its
[source map](../../validation/performance/recursive-v1/r30b-v3-source-map.json).
R31's final implementation and repair evidence are in its
[frozen patch](../../validation/performance/recursive-v1/r31-initial-capability-final.patch)
and [repair record](../../validation/performance/recursive-v1/r31-initial-capability-repair.json).

All seven R31-prefixed evidence files in the candidate worktree were compared
with the main worktree: five were already byte-identical, two were copied,
and no destination was overwritten or conflicted. Later cold-capability
evidence had already been recorded directly in main. The exact paths and
hashes are in the
[transfer manifest](../../validation/performance/recursive-v1/r31-evidence-transfer.json).
This transfer did not integrate R31 production code.

The previous workflow has since closed R31 as rejected in the history ending
at `fd6c3a2`. The continuation's
[independent audit](../../validation/performance/recursive-v1/r31-module-review-20261130-audit.json)
confirms the same original observations; the
[deduplication record](../../validation/performance/recursive-v1/r31-module-review-20261130-deduplication.json)
identifies the reused byte-identical upstream files. No R31 comparison was
repeated or replaced.

R30d is likewise closed, with all 108 case observations, 7,344 batch rows
and 411,264 proof hashes checked in its
[independent audit](../../validation/performance/recursive-v1/r30d-v1-independent-audit.json).
The [archive index](../../validation/performance/recursive-v1/r30d-v1-archive-index.json)
retains the four rejected comparisons. Its three qualifying supplementary
gains and failed protected control are tabulated in
[the final decision](RECURSIVE_MODULE_GUARD_REPAIR_20261130.md).
No R30d source is merged into production, and no further timing is authorized
by this closed decision. The unmeasured routes below remain a separate backlog.

## First action after the active decisions

Reprofile the actual accepted source before choosing a new implementation.
Use separate diagnostic records for allocation counts, operand sizes and
call attribution; preserve the frozen timed drivers. An instrumented
function's cumulative time is not an attainable end-to-end speedup.

Existing observations justify questions, not current percentages. V2 records
R25 dense4/prepared128 producer ratio reduction at 0.088 s and consumer input
vector construction at 0.034 s within a 0.307 s profiled batch. The earlier
[results ledger](RECURSIVE_OPTIMIZATION_RESULTS.md) records R19 tangent
remainder and endpoint costs and a substantial Bernstein conversion share.
Those sources, paths and baselines differ from the pending candidates.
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
[matrix_quotient.py](../../src/dexted_dsp/experimental/matrix_quotient.py),
`_quotient_coefficients_ratios` performs exact integer contraction, constructs
`Q(F(real, denominator), F(imag, denominator))` matrices, and `_certify` then
passes each matrix to `_norm_upper`. R31's
[matrix_tail.py](../../src/dexted_dsp/experimental/matrix_tail.py) route still
extracts Fraction numerator/denominator pairs to build squared magnitudes.
The consumer similarly materializes reduced matrices in
[matrix_quotient_verify.py](../../src/dexted_dsp/experimental/matrix_quotient_verify.py)
before `_check_norms` calls its independent
[`_norm_valid`](../../src/dexted_dsp/experimental/matrix_tail_verify.py).

**Different strategy.** Keep owned scaled integers across the producer's
reduction-to-norm boundary and construct only the exact rational values
needed by the existing norm choice and wire report. Start with the producer
alone. A later consumer version would need its own derivation and admission;
producer scales or receipts cannot certify consumer arithmetic. This
eliminates an intermediate representation rather than optimizing another
Fraction operator or repeating R30b's input compiler.

**Decision questions.** After R30b/R31, are output Fraction construction,
gcd normalization, Q construction and norm denominator recovery still a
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
[`_verify_cover`, `_split`, `_split_integer`](../../src/dexted_dsp/verify_hybrid.py)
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
[`_normalized`, `_remainder`, `_sturm`](../../src/dexted_dsp/verify_hybrid.py)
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
| `dexted_dsp_biquad_f32/f64`, `dexted_dsp_batch_f32/f64` in [c_api.cpp](../../cpp/src/c_api.cpp), with `decode_biquad`, `evaluate_biquad`, `biquad_integer_decision` in [biquad.hpp](../../cpp/include/dexted_dsp/biquad.hpp) | The current batch loops through the scalar ABI entry. How much cost is repeated gamma decoding/width preparation, fixed-width dispatch, arbitrary-precision allocation and exception boundaries? Record actual 64/128-bit path and fallback frequencies before considering one preparation per batch or a different bounded storage layout. | [test_biquad.cpp](../../cpp/tests/test_biquad.cpp), [test_native_precision.cpp](../../cpp/tests/test_native_precision.cpp), [native_precision_audit.py](../../tools/native_precision_audit.py). Preserve exact FP32/FP64 semantics, strict signs, overflow fallback, null pointers, output order and per-row error codes. |
| `prepare_cascade`, `multiply`, `bernstein_scaled`, `split_scaled`, `positive_cover` in [cascade.hpp](../../cpp/include/dexted_dsp/cascade.hpp) | Are vector/cpp_int allocations, polynomial convolution, content/gcd reduction or subdivision dominant? Quantify vector capacity churn and integer-size distributions before investigating reusable bounded workspaces or a different multiplication layout. The native producer already retains integer Bernstein coefficients. | [test_cascade.cpp](../../cpp/tests/test_cascade.cpp), [test_native_proof.cpp](../../cpp/tests/test_native_proof.cpp), [native_cascade_differential.py](../../tools/native_cascade_differential.py). Preserve full-request validation precedence, cover order, depth/node/bit limits and UNKNOWN behavior. |
| `verify_cover`, `positive_on_leaf` in [verify.hpp](../../cpp/include/dexted_dsp/verify.hpp) | The independent consumer performs rational translation for every leaf. How much work repeats in leaf powers, basis coefficients, rational normalization and temporary vectors? Any amortization must remain consumer-owned and preserve the existing operation budget. | [test_native_verifier.cpp](../../cpp/tests/test_native_verifier.cpp), [test_native_proof.cpp](../../cpp/tests/test_native_proof.cpp), [test_native_verifier.py](../../tests/test_native_verifier.py). Keep unordered complete-cover support, gaps/duplicates/overlaps, depth128, exact signs and resource-limit status. |
| `NativeBiquad.certify`, `NativeCascade.check/certify/certify_bytes` in [native.py](../../src/dexted_dsp/native.py), proof export in [c_api.cpp](../../cpp/src/c_api.cpp) | Separate Python validation and ctypes packing from kernel time and JSON/independent consumption. How often does the inline proof buffer require a second complete native computation? Measure immutable input-copy and capacity costs before considering a compatible preparation path. | [test_native_precision.py](../../tests/test_native_precision.py), [test_native_proof.py](../../tests/test_native_proof.py), [test_native_proof.cpp](../../cpp/tests/test_native_proof.cpp). The [ABI](../../cpp/include/dexted_dsp/c_api.h) promises recomputation, no retained proof cache, untouched insufficient buffers and complete-proof flags; an opaque retained-proof handle would be a separately specified API, not a silent optimization. |

The historical [native batch harness](../../benchmarks/kernels.cpp) and
[benchmark runner](../../benchmarks/run.py) provide existing entrypoints and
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
| R28 shared `Q.norm_squared` guard | Shared scalar dispatch overhead and tails defeated the narrow arithmetic saving. R31's producer-only bulk admission is already the separate proposed remedy. |
| R14/R17 and R18b | Integer midpoint splitting and duplicate-factor reuse are already historical work; only the qualified composite was retained. P2 must remove a different cross-node conversion boundary. |
| R22/R23/R24 | Local endpoint/remainder helpers and their Bernstein bundle had unresolved source-following tails; the standalone producer endpoint route lacked repeatable material gain. R32 is already testing basis-transform isolation. P3 must change the full chain, not rerun those helpers. |
| R27/R29 | Large target gains and literal arithmetic on small controls did not establish nonregression. Full protected cohorts, source-normalized reversal and retained adverse observations remain necessary. Do not infer scheduler/GC causality from source shape. |
| R30 versus R30b | A timed candidate with a concrete compatibility failure cannot qualify its repaired successor. Preserve failed sources, callbacks, diagnostics and receipts, then measure the repaired immutable identity afresh. |

All fast-path admissions must account for the actual named constructor,
accessor, arithmetic, metadata and primitive dependencies they skip.
Pre-import hooks, raw descriptors, ABC registrations, deleted slots and
finalizers have produced real counterexamples in this series. A snapshot
of a foreign initial hook is not evidence that it is the native protocol.
The cost of preserving compatibility belongs in the measured candidate.

## Finite execution and stopping statements

The R32 correctness repair is published; R30b, R31 and R30d are rejected,
and R30c is superseded. For a separately declared next cycle,
record a new baseline profile and choose at most one of P1, P2, P3 or the N1
qualification task for the next cycle. Before implementation, record its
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
loops dominate after R30b; the latter must preserve the roots and resource
checks that the current algorithm executes even on the losing branch.
Their existence, the native coverage gap, and any unresolved queue item
preclude a repository-wide exhaustion claim. A later practical stop report
must state the measured scope and bounded routes actually closed, and list
what remains untested.
