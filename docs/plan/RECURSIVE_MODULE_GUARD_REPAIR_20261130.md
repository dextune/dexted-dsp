# Recursive continuation: module guard repair

Date: 2026-11-30 (Asia/Seoul). Starting main:
`0221839cc2439d56c9c204b01403564b4258bc6a` (accepted R25 and R32).

The actual measured baseline remains that exact commit. Before integration,
main advanced to `fd6c3a249a2c7892b69b2c9b91cbe67c0815960f`, which records
the earlier workflow's R31 rejection and R30c validation. Its `src`, `tests`
and `tools` are byte-identical to the measured baseline. Those metadata
updates are retained; no earlier workflow is overwritten.

## Observed compatibility failure

Independent continuation review found that R32's optional Bernstein admission
constructed an arithmetic-dependency tuple containing `fractions.math.gcd`
before checking whether `fractions.math` was still the original module.
A foreign property therefore executed before the literal arithmetic's first
opportunity to call it. On an independently executed Python 3.12.3 reproduction,
forwarding produced 71 lookups versus the literal 70. A raising property left
1000 work units instead of the literal 999. Returned error text alone did not
capture this difference. The original failing observation and actual exit 1
are retained; no coefficient calculation or resource bound is weakened.

The repair checks exact module types and identities before reading their raw
namespaces. Foreign modules, module subclasses, changed module classes and
pre-import proxies use the literal path without an optional getter call.
Integer/Fraction formulas, dispatch degrees, work charges and limit guards
remain unchanged. Four regression methods compare callback traces, values,
exceptions and partial budget state, including a callback that changes a cap.

Frozen repair production SHA-256:
`da0ed302ce6dfffe4edc5029dc2cb909f7ddaf0857c48a1068bcf98ef54a426a`.
Frozen test SHA-256:
`cc111fdc41b5d76a02dbb9c33d15a0c9d23d0b0592203e2bbae97246f758c2c5`.

## Validation and timing declared before execution

This is a correctness repair, not a new speedup claim. Require the focused
regressions, the full native-enabled suite, all five CTest entries and unchanged
source hashes. Preserve the original failing diagnostic and repeat that exact
diagnostic once after repair.

Then run exactly two complete hybrid37 comparisons against the frozen
`0221839` baseline on the independent Technobot Intel N100 host. Use the
unchanged recursive benchmark driver, its first call, three warmups,
30 alternating AB/BA pairs, identical CPU for both workers, 2 GiB worker
address space, canonical transport and independent consumer. Record the actual
interpreter and all source identities. Do not mix these observations with the
earlier EPYC measurements. No concurrent test/build/benchmark is deliberately
started on that host during these comparisons; unrelated system work remains
a recorded limitation.

Preserve every median and tail, including unfavorable observations. A repeated
protected p95 increase above 5% blocks a nonregression finding; do not run a
favorable-result search. Any finite additional diagnosis must be declared before
execution. The 5% improvement threshold for adopting a performance proposal
does not turn a necessary correctness repair into a claimed optimization.

## Decision: accept the R32 module guard correctness repair

Accept the exact repaired source and test hashes above for main integration.
The original failing diagnostic exits 1; the same diagnostic after repair
exits 0 and preserves literal values, errors, callback traces and partial
work budgets. Independent static review confirms that the integer and
Fraction formulas, admission shapes, bounds and work charges are unchanged.
The published main commit containing this repair becomes the next comparator.
Publication of that commit is separate from the completed qualification below.

| Validation | Recorded result | Evidence |
|---|---|---|
| Focused Bernstein regressions | 22 executed, 22 passed; actual exit 0 | [focused log](../../validation/performance/recursive-v1/r32-module-guard-focused.log) |
| Native build and CTest | All five CTest entries passed; actual exit 0 | [native log](../../validation/performance/recursive-v1/r32-module-guard-native-build.log) |
| Full native-enabled Python suite | 460 executed, 457 passed, three explicit cgroup skips; actual exit 0 | [suite log](../../validation/performance/recursive-v1/r32-module-guard-full-suite.log) |
| Original compatibility diagnostic | Original exit 1 retained; repaired exit 0, all compared observations equal | [before](../../validation/performance/recursive-v1/r33-before.log), [after](../../validation/performance/recursive-v1/r32-module-guard-after.log) |
| Frozen source identity | Before/after source maps agree with the qualified repair | [before map](../../validation/performance/recursive-v1/r32-module-guard-sources-before.json), [after map](../../validation/performance/recursive-v1/r32-module-guard-sources-after.json) |

Exactly two complete hybrid37 comparisons ran on Intel N100, logical CPU 0,
Python 3.12.3, under the declared conditions. Both exit 0 and preserve every
canonical proof and expected status. Independent audit checks all 74 case
observations, 5,032 recorded batch rows and 40,256 proof hashes, including
the first call, warmups and measured batches. These counts exclude separate
profiles and old-consumer audits.

| Comparison | Paired median reduction range | Negative medians | p95 increases above 5% |
|---|---:|---:|---:|
| [Initial hybrid37](../../validation/performance/recursive-v1/r32-module-guard-compare.json.gz) | -0.774248% to +1.678463% | 18 | 0 |
| [Confirmation hybrid37](../../validation/performance/recursive-v1/r32-module-guard-confirm.json.gz) | -2.681552% to +1.887634% | 16 | 2 |

No case has a p95 increase above 5% in both comparisons, and none has a
repeated paired median regression above 5%. This satisfies the declared
finite nonregression check for the correctness repair. It supplies no new
speedup claim and does not extend the earlier EPYC measurements to this host.

All seven repeated negative paired medians remain part of the decision:

| Workload | Initial reduction | Confirmation reduction |
|---|---:|---:|
| butter-lowpass-2-0.02 | -0.719056% | -0.261742% |
| butter-lowpass-2-0.3 | -0.680998% | -0.340121% |
| butter-lowpass-4-0.12 | -0.237315% | -0.304873% |
| butter-lowpass-12-0.12 | -0.480098% | -0.546105% |
| attenuation-16 | -0.531106% | -0.212512% |
| tangent-one-ulp-above | -0.511348% | -0.031834% |
| tangent-one-ulp-below | -0.046696% | -0.375108% |

The confirmation alone has adverse p95 observations for
`butter-lowpass-12-0.02` (+6.411761%) and `hidden-peak-adversarial`
(+6.048717%). They are retained without a scheduler or GC explanation.
No null, lane reversal or extra favorable-result retry was run.

The [independent audit](../../validation/performance/recursive-v1/r32-module-guard-audit.json)
contains every case and source/statistical check; its
[audit script](../../validation/performance/recursive-v1/r32-module-guard-audit.py)
is retained. The
[archive index](../../validation/performance/recursive-v1/r32-module-guard-archive-index.json)
and [archival record](../../validation/performance/recursive-v1/r32-module-guard-archival.json)
retain lossless reports, manifests, hashes, launcher receipts and actual
archival exit statuses. Acceptance is scoped to the examined protocols,
finite corpus and recorded environment; no universal performance guarantee
or new mathematical claim follows.

## Disposition of the recovered R31 candidate

The earlier workspace still contained the four predeclared R31 comparisons.
The last was already running when this continuation started. No comparison was
duplicated or replaced. Its completed 108 case observations show no workload
reaching 5% paired median improvement in any run. The largest positive median
is 4.432%; all six distinct-m3 workloads have negative medians in both runs.
R31 is rejected for insufficient material gain, independently of its analogous
foreign-module lookup problem. Preserve the complete favorable and unfavorable
measurements and their independent audit. No repair or retry of the same bulk
square strategy is justified by these results.

The earlier workflow independently published this same rejection in the
upstream history ending at `fd6c3a2`. Its byte-identical original observations
are reused, rather than creating a second set of runs. The separate
[continuation audit](../../validation/performance/recursive-v1/r31-module-review-20261130-audit.json)
and [deduplication record](../../validation/performance/recursive-v1/r31-module-review-20261130-deduplication.json)
preserve the independent review and exact correspondence. R31 is already
closed; the R32 repair does not reopen it.

## Separate R30d correctness revision

The frozen R30c large-request compiler has the same eager foreign-module probe
in producer and consumer admission. Its existing focused tests do not cover
replacement of the containing module. Keep its original source identity and
historical evidence. The repaired successor is named R30d; R30b/R30c timings
cannot qualify it.

R30c is superseded for new execution. Its earlier 478-method native-enabled
suite, including three explicit cgroup skips, belongs to the frozen R30c
source and remains historical evidence. It is not R30d validation. Static
review of R30d confirms that the compiler arithmetic and literal fallbacks
are unchanged, with module identity/type checks preceding raw namespace
inspection in both independently owned implementations. R30d requires its
own recorded correctness gate and performance comparisons before adoption;
it is not performance-qualified at this checkpoint.

R30d preserves the already-declared shape policy: only native 4x4 coefficient
matrices of degree at least eight enter request-wide dyadic compilation. It
changes module inspection and fallback compatibility, not integer formulas,
bit estimates, producer/consumer independence or corpus selection. Verify
forwarding/raising module objects, import-time hooks, and tight-cap refusal
order before freezing its exact source map.

After the repaired R32 is published, pin that accepted baseline and run the
full native-enabled R30d suite. Predeclare exactly two original18 and two
supplement36 comparisons with the same frozen v1/v2 conditions and unchanged
5% repeatable median / repeated adverse-tail gate. Preserve all observations
and reject failures; no unbounded identical reruns. Source hashes and actual
commands will be recorded before starting those comparisons.

These finite routes do not establish repository-wide performance exhaustion.
The broader structural and native coverage questions remain in
[the continuation backlog](RECURSIVE_OPTIMIZATION_NEXT.md).
