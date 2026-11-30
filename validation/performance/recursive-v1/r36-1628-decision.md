# R36-1628 — raw quotient-to-norm arithmetic screen passed, integration ineligible

Date: 2026-11-30 KST. Owner/worktree: dots-20261130-1628-r36-9f41 /
dexted-dsp-r36-9f41. Baseline main a4c0229, N100, CPython 3.12.3,
CPU0; repaired-R32 production source unchanged. The original EPYC
measurements are not pooled with this host's data.

The fresh profile covers the 18 original and 36 supplementary matrix
cases, one instrumented batch per case. Dense4/prepared128 took 0.438s
including producer reduction (0.131s), norm (0.037s, including Gram
compilation 0.019s). Distinct-m4-d8/prepared128 took 0.897s, including
producer reduction 0.275s, norm 0.156s and independent _check_norms
0.090s. These are cumulative diagnostic observations, not attainable
speedup or uninstrumented comparison results. Both profile workers
and launcher exited zero.

The separate [preimplementation declaration](r36-1628-plan.md) freezes
a producer-only representation: carry (real, imag, positive denominator)
through degree trimming and norm, keep component/cell bounds, Gram
formula and two roots for dimension 2, and both Frobenius and induced
bounds elsewhere. Conservative arithmetic fallback materializes the
literal representation. No changes to the independent consumer.
The [standalone source](r36-1628-raw.py) and driver were frozen at
7cf3250; they are diagnostic code, not installed production.

| Screen | Observed outcome |
|---|---|
| Original/supplementary fixture cases | 54/54, all 3,024 proof observations identical and independently valid (not 3,024 distinct workloads) |
| Raw route | 2,688 raw-input and 336 literal-input observations; 3,024 raw Gram and 2,520 raw square norm calls |
| Synthetic norm resource comparisons | 792/792 equal outcomes |
| Independent late-cap comparisons | 480/480 equal outcomes |
| Independent hook review | 3 mismatches among five scenarios |
| Observed child exits | 16/16 zero across profile, screen and review; independent review launcher exited 1 |
| Read-only evidence audit | exit 0 |

The unguarded standalone route explicitly did not claim callback
admission. The separately declared [independent review](r36-1628-review-plan.md)
(frozen at 0948d00) supplies concrete evidence of this remaining
integration barrier. A forwarding bounded hook observed 41 versus 14
calls; forwarding norm observed 9 versus zero. A raising norm hook
changed an ArithmeticError into a successful candidate result. Clean
and the raising bounded scenarios matched. Do not integrate or time
this identity; the arithmetic screen is retained as feasibility only,
not a production correctness or performance qualification. No paired
p50/p95/p99, CPU/RSS comparison, Python 3.10/3.13 or full production
test claim is made. The two initial git author configuration errors
were recorded separately; neither was a benchmark attempt.

The [evidence map](r36-1628-evidence-map.json) records raw/archive hashes,
source/fixture/driver identities, observations and actual exits.
The screen and review gzip archives reproduce the original report
bytes; the profile is preserved as raw JSON. The [audit](r36-1628-audit.py)
checks the archived bytes, stderr and launcher receipts and unchanged
production/test/tool paths without rerunning the experiment. No timed
report was generated, so the historical paired archive index is not
modified. All adverse results remain.

Next: do not repeat R36 or R35b as frozen. A future P1 admission must
establish a complete native protocol dependency boundary, including
late and pre-import hooks, raw MRO/super resolution, mutable function
code/closure, ABC state and exact callback/refusal order; charge its
cost and preserve complete literal fallback. If the proof or cost
is not defensible, prioritize a separately declared native cascade
proof allocation/convolution diagnostic (N1, not R34's predicate
gamma context): profile current accepted C++ producer allocation and
integer-size churn, ABI packing/export, canonical transport and
independent verifier separately on pinned fixtures. Investigate
bounded reusable call-local scratch or polynomial multiplication
layout only when the profile identifies remaining cost, retaining
validation precedence, budget/depth/node limits and complete proof
bytes. No repository-wide exhaustion or audio throughput finding.
