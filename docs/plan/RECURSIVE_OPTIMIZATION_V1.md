# Recursive optimization experiment v1

Date: 2026-11-29. Starting source: `4ecbace4d9d986bf664c6bc15c35bdf2ba615bf0`.
This protocol is frozen before collecting candidate performance results.
The user authorizes implementation, retained evidence, and validated main commits.

## Contract

Preserve exact represented-input semantics, proof schemas, canonical proof bytes,
independent producer/consumer derivations, bounded rejection/UNKNOWN behavior,
immutable caller identity, and existing regression tests. No new theorem or
unverified Crouzeix constant. This is an internal matched-Python ablation, not
external-library superiority, an engineering score, or release qualification.

Initial hypotheses, in order:

1. Replace repeated Fraction arithmetic in independent quotient reduction with
   exact integer dot products. Independently derived binomial weights remain;
   a conservative prefix-size guard and unchanged Fraction fallback preserve
   the old arithmetic-budget refusal boundary.
2. Reuse call-local exact SOS leaves after a failed factor-bound shortcut.
   Preserve balanced product-tree ordering, fresh fallback budget accounting,
   and the existing early-success/unsupported/exception behavior.
3. Reprofile the adopted implementation. Investigate independently compiled
   weight setup, repeated immutable witness parsing, input binding overhead,
   and alternative reductions only if measurements identify remaining cost.

Every adopted source becomes the comparator for the next cycle. Rejected or
inconclusive experiments remain in the ledger. No claim that all algorithms
are exhausted follows from a finite search or a timing plateau.

## Frozen measurements

Driver: `dev/tools/benchmark/benchmark_recursive_optimization.py`.
Use separate persistent baseline/candidate processes, with only one processing
a request at a time. Pin both to the same available logical CPU when supported;
record the affinity, OS, interpreter, processor, source hashes before/after,
Git revisions/dirty state, driver and fixture hashes, and host load. Set common
BLAS/OpenMP thread counts to one. Import and corpus creation are outside timing.
Each timed request includes producer, canonical JSON encode/decode, and independent
consumer; matrix prepared batches include fresh producer AND consumer preparation.
The first call and three warmups are separate; retain 30 paired trials in
alternating AB/BA order, all failures, p50/p95/p99, CPU time, process peak RSS,
proof bytes and canonical hashes. RSS includes interpreter and validation.
Cross-check candidate proof bytes with the frozen baseline and have the old
consumer check every distinct candidate proof outside timing. No trimming.

Matrix corpus: `random.Random(20261130)`, row-major complex dyadics with each
component `randint(-4,4)/8`. For each following case generate the base first,
then 128 distinct coefficient-polynomial requests (the zero case deliberately
repeats the zero polynomial). Configurations (base dimension, coefficient
dimension, degree): scalar (1,1,8), dense2 (2,2,8), dense3 (3,2,6), dense4
(4,2,16), constant (2,1,0), zero (3,2,8). For zero, generate the same shapes
and RNG draws then replace coefficients by zero. One-shot batches use the
first 8 polynomials; prepared workloads use the first N=32 and N=128, with
all setup included. Constant and zero are protected controls.

SOS corpus: all 37 cases in the existing frozen
`benchmarks/suites/fixtures/hybrid_pilot_v1.json`, SHA-256
`500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3`.
Preserve their thresholds, precision, limits and expected outcomes. Time eight
complete independent roundtrips per case per trial to reduce clock noise.
Record per-case data, including easy factorized, direct quadratic, unstable,
strict equality and fallback cases. No post-hoc case removal.

Adoption: zero proof/decision differences and regressions in required tests;
target-workload median paired time reduction at least 5%; inspect every p95
regression over 5% on protected cases. A noisy result triggers a separately
named identical rerun, never replacement of an unfavorable run. A repeatable
regression prevents adoption until fixed. Report unaffected-path timing noise
separately from structural work changes. Public 9.3 rubric gates are unchanged.

## Correctness and boundedness

Compare old/new proof bytes and consumers; independently check integer reduction
against Fraction formula including complex cancellation, non-dyadic weights,
extreme represented values, budget guard fallback, zero and maximum degree.
Exercise tampering, stale witness/base/degree, signed zero, caller mutation,
concurrent prepared reuse, strict equality, small SOS arithmetic caps, and
bounded iterators. Run the complete Python suite, CMake/CTest, repository layout,
documentation and link checks. Preserve skips and environment failures explicitly.
Use GitHub preflight CI before moving tested source to main when platform
coverage is needed. Never overwrite concurrent main changes or force-push.

## Scope of a stop decision

A completed cycle is evidence only for its frozen workloads and hardware.
Document remaining measured bottlenecks and each materially different explored
strategy, including overhead and rejected paths. Claim practical exhaustion
only for a clearly bounded candidate set with retained negative experiments;
do not claim global or mathematical optimality.

## Population wording correction (after R01; generator unchanged)

“Distinct” above means seeded requests, not enforced uniqueness. The constant
control has only81 possible inputs and contains7/28/66 unique requests in its
first8/32/128 elements; zero deliberately repeats. Every observation is retained.
See [the evidence ledger](RECURSIVE_OPTIMIZATION_RESULTS.md) for all failed and
accepted cycles. No workload, timer, repetition or adoption rule is changed.

## Supplement v1: distinct components and larger coefficient matrices

Declared before supplementary timing. The original matrix/SOS populations,
driver, repetitions, timers and adoption rules remain unchanged. A separate
wrapper will use the same roundtrip/timing machinery on these8 new cases
(base dimension, coefficient dimension, degree): (2,1,0), (2,1,1), (2,2,8),
(2,2,16), (2,3,4), (2,3,8), (2,4,4), (2,4,8).

Use `random.Random(20261130)` for row-major base dyadics as before. Coefficient
components are `(rng.random()-0.5)/2`, with a set rejecting any component
previously used in the entire supplementary corpus. Create128 polynomials
per case outside timing. Preserve the same first8/32/128 workloads, firstcall,
3warmups,30pairedAB/BA trials and all setup/JSON/independentconsumers. This
protects against cache results that only benefit the original low-alphabet
dyadic corpus, and measures the dimension3/4 norm path previously absent.
No original workload is replaced, dropped or reweighted.

### Supplement probe transitions

Also include4 prospective dispatch controls: (2,2,16) and (2,4,8), each
with (a) its first coefficient matrix replaced by the repeated complex value
0.125-0.125j, or (b) all subsequent coefficient matrices replaced by that
value. Generate all unique components first, then replace; retain RNG draws
and the used-component set. Together with the original repeated-dyadic corpus
and the distinct supplement, these expose misleading-prefix cache decisions.
The proposed initial cache allowance is4misses, with each hit funding1more
miss; exhaust it and continue the ordinary parser without restarting input.
This rule is declared before timing, not tuned to results.

### R02 unchanged-path timing diagnosis

After repeated single-section p95 spikes despite unchanged direct arithmetic,
run a full identical-source null comparison and a full lane-reversed R02c
comparison, retaining all37cases and30pairs. Normalize lane-reversed effects
by source afterward. An adverse unchanged-path effect is classed as lane/noise
only if comparable null bias occurs and it does not follow candidate source
when lanes reverse. If it follows candidate source over5%, keep R02 unadopted
until resolved. No threshold, observation, workload or timer is changed.

## R11 finite tail diagnosis

After both R11 runs passed the predeclared aggregate adoption gate, read-only
inspection found same-position CPU-backed candidate spikes, most clearly
dense4/prepared32 trial11 (about7.7ms extra in each run). This is not attributed
to scheduling and does not itself redefine the aggregate gate. Before further
diagnostic timing, declare exactly one full18-case R06-vs-R06 null and one
full18-case lane-reversed R11-vs-R06 run, with the frozen driver,30pairs,
CPU/population and all setup unchanged. Retain every observation.

Normalize reversed effects trial-by-trial by source before taking their median.
Inspect whether adverse p95>5% follows R11 source rather than lane and whether
the null exhibits comparable fixed-position CPU/tail effects. If source-linked
adverse tails recur without comparable null behavior, investigate/fix/revert.
Otherwise retain the sampling/phase uncertainty and make no tail-safety claim.
Do not add identical reruns solely to obtain favorable sampled p95 values.

## R07b finite unchanged-path diagnosis

R07b's first run overlapped an unrelated focused test lasting under0.08s;
it is retained as diagnostic only and excluded from adoption evidence. Two
subsequent fully quiet37-case runs retain repeated butter2/0.3 p95 increases
of6.67/7.00%, while medians are near neutral and all15,386 profiled calls
match on the unchanged direct-quadratic path. Duplicate-section medians
improve19–65%, but R07b remains held pending causal diagnosis.

Before running additional timing, declare exactly one full37-case R11-vs-R11
null and one full37-case reversed R07b-vs-R11 comparison. Preserve the original
30pairs, worker/CPU policy, inputs and all observations. Normalize reversed
paired effects by source before their median. Apply the same source-following
p95>5% and comparable-null interpretation as R02/R11; if adverse effects
persist by source without comparable null behavior, hold/fix the candidate.
No favorable-result stopping or additional identical reruns are planned.

## R14 finite attenuation-path diagnosis

R14 remains unadopted despite repeated large Bernstein median gains. The
unchanged attenuation04 factor path has p95+4.967/+5.136%, almost identical
absolute excess95.64/95.85microseconds per batch, and CPU median slowdowns
2.35/2.90%. Do not treat rounding across5% as a material distinction.

Declare before execution exactly one full37-case R11/R11 null and one full
R14/R11 lane reversal, using the frozen driver/30pairs/resource/input policy.
Retain all observations and normalize reversed paired effects by source
before taking a median. Apply the established source-following p95>5% and
comparable-null rule; if the adverse factor behavior persists without
comparable null effects, reject the standalone candidate. No more identical
favorable-seeking runs are planned. A separately measured composite with
duplicate-factor receipts would be a substantive algorithmic change to this
adverse factor workload, not evidence supplied by these diagnostic runs.

## R17 finite composite diagnosis

The separately measured R14+R07b composite passes all equality and source
checks in two full 37-case runs. No case has p95 above 5% in both runs, but
compensating-04 has p95 +4.457/+5.216%, with CPU-backed absolute excess
225.06/246.37 microseconds per batch and paired medians -2.707/-0.153%.
Its polynomial path is unchanged. Keep the candidate pending; do not use
rounding across the threshold to certify nonregression.

Before further timing, declare exactly one full 37-case R11/R11 null and
one full R17/R11 lane reversal under the frozen driver, 30 pairs, CPU,
resources and inputs. Preserve every observation and normalize reversed
effects trial by trial by source. Inspect every case under the established
source-following adverse-tail and comparable-null rule. Reject or revise
the candidate if source-linked adverse effects persist without comparable
null behavior. No third identical run or favorable-result stopping is
planned. High-Q 0.49/10000 p95 +4.35/+4.28% and near-neutral medians remain
disclosed even though below the threshold. This is a finite diagnostic,
not a population-tail guarantee.

## R19 finite unchanged-direct-path diagnosis

R19's two complete 37-case runs improve the multi-section polynomial paths
by approximately 13–41% with equal proofs and stable source hashes. However,
the unchanged iirpeak .49/100 direct path has p95 +18.361/+27.424%, while
paired medians are +1.886/−2.338%. Keep the candidate pending. Unchanged
function source alone does not explain away a process-lifetime timing effect.

Before further timing, declare exactly one full 37-case R18b/R18b null and
one full R19/R18b lane reversal with the frozen driver, original 30 pairs,
inputs, CPU and resources. Preserve all rows and normalize reversed paired
effects trial by trial by source. Apply the same source-following adverse
tail/comparable-null rule to every case; reject or revise if adverse effects
persist without comparable null behavior. No more identical favorable-seeking
attempts are planned. This diagnostic does not claim a GC or scheduling cause.


## R22 durable launcher recovery (before remaining timing)

The first R22 report completes with passed=true and all37 records, but polling
exec session83561 returns Unknown process id. The actual launcher exit status
is unavailable. Preserve the raw report as diagnostic only; do not infer exit0
or fabricate a manifest. Its tangent median reductions19.520/23.529/21.940%
are observations, not sufficient adoption evidence.

Before either remaining run executes, declare the originally planned full37
confirmation plus exactly one additional full37 recorded-exit recovery run.
Both use the same frozen driver, source pair R19/R22, inputs, worker limits,
CPU, warmups and30 pairs. A passive parent launcher records its child command,
CWD, actual returncode, timestamps, wrapper hashes and stdout hash to an exclusive
new receipt/log. It does not modify environment, affinity, resources or timers.
The receipt preserves status if the tool session later becomes unavailable.
Require both new complete runs for adoption; preserve all original observations
and all adverse results. No additional identical favorable-seeking run is planned.


## R22 finite unchanged-path tail diagnosis

Both required recorded-exit comparisons complete with passed=true and observed
child exit0, preserving the original first report as diagnostic. Tangent gains
repeat19–23%, but butter8/.12 has p95+11.942/+10.609% with medians+0.160/+0.011%,
and attenuation08 has+5.543/+12.972% with medians+0.260/−0.449%. Keep pending.

Declare before execution exactly one complete37-case R19/R19 null and one
complete37-case R22/R19 lane reversal, with durable receipts and the unchanged
frozen driver, inputs, CPU, limits, warmups and30pairs. Normalize reversed
paired effects by source before the median and inspect every case under the
existing source-following adverse-tail/comparable-null rule. Preserve all data,
including the earlier unknown-exit diagnostic. Close the decision afterward;
no more identical favorable-seeking comparison is planned. No GC/scheduler
mechanism or universal tail safety is asserted.


## R23 finite unchanged-direct-path diagnosis

Both full37 comparisons pass equality/provenance and durable observed child exit0. Broad Bernstein targets improve approximately13–40%, tangent controls19–22%. However, unchanged direct iirpeak0.01/10000 p95 is+18.628/+5.049%, and iirpeak0.49/10000 is+6.343/+5.237%. Hidden-peak+14.016/+4.627% also deserves scrutiny without treating rounding near5% as a sharp distinction. Retain the isolated confirmation butter2/.02 p95+116.844% and all other adverse observations. Source identity alone does not explain runtime effects.

Before more timing, declare exactly one complete37-case R19/R19 null and one complete37-case R23/R19 lane reversal with the frozen driver, inputs, limits, CPU policy, warmups,30pairs and durable receipts. Normalize every reversed paired reduction by source before taking its median, and inspect every case under the same source-following adverse-tail/comparable-null rule used previously. Close this candidate afterward; no more identical favorable-seeking attempts. No scheduling/GC cause or population-tail guarantee is assumed.


## R25 finite supplemental tail diagnosis

The two original18 comparisons improve every median and sampled p95. Both supplement36 reports pass equality/provenance and actual exit0; every median is positive. One large isolated tail remains: distinct-m1-d1/prepared32 p95+2.639% initially then+33.943%, with medians+0.785/+1.154%. Confirmation CPU p95+33.947% and large excesses at trials16,24,18 establish CPU-backed observations, not a cause. Profiles have unchanged call counts within each source across these runs; R25's raw route is active on degree1.

Before more timing, declare exactly one full36 R19/R19 supplementary null and one full36 R25/R19 supplementary lane reversal, preserving the same supplement wrapper, original frozen base driver, corpus, CPU, limits, warmups,30pairs and durable receipts. Inspect all36 cases, normalize reversal paired effects by source before median, and apply the established source-following adverse-tail/comparable-null rule. All original18 observations remain in the adoption evidence; the diagnostic does not replace them or remove any supplementary row. Close R25 afterward with no additional identical favorable-seeking attempts. No GC or scheduling explanation is assumed.
