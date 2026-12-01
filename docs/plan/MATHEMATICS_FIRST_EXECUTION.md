# Mathematics-first execution ledger

This ledger tracks execution of [the master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md).
Implementation status and qualification status are separate. No achieved 9.5/10
score is asserted.

## 2026-11-29 — baseline freeze

Baseline source: `712ec90dbb44acfda116c9c209e784963b21adbc`.
The [measurement protocol](../../benchmarks/mathematics/PROTOCOL.md) is frozen
before optimization measurements. Original historical evidence is preserved.

Executed on the baseline:

- `PYTHONPATH=src python -m unittest discover -s dev/tests -v`: 104 tests passed.
- The unchanged 64-case exact SymPy holdout: 25 verified passes, 39 exact gain
  failures, zero UNKNOWN and zero mismatches. This is synthetic data.

Evidence: [baseline manifest](../../validation/mathematics_first_20261129/baseline/manifest.json),
[unit-test log](../../validation/mathematics_first_20261129/baseline/python_tests.log),
[holdout results](../../validation/mathematics_first_20261129/baseline/oracle_holdout64.json).

## Executed source — 2026-11-29

The integrated engine source used for the final finite audits is
[`ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1`](https://github.com/dextune/dexted-dsp/commit/ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1).
Later evidence/documentation commits do not change the measured engine.
Implementation, measurement, external review and release approval remain
different states. The score is **unassessed**, and 9.5 qualification is
**NOT APPROVED**.

| Area | Implemented and exercised scope | Remaining work |
|---|---|---|
| A01/A08 | Exact native binary32/binary64 decoding; checked fixed-width biquad paths and arbitrary-precision fallback; positive normalization; versioned additive C ABI | Backend/allocation ablations, production workload performance; native Sturm/prepared products |
| A02/A03 | Whole-interval factor bound; immutable prepared products; balanced tree and unchanged-subtree reuse; precision/order/bit identity | Adaptive factor intervals; crossover, allocation/RSS and broad threshold/update benchmarks |
| A04/A05 | Normalized Bernstein/shared consumer tree; bounded primitive integer Sturm; independent Fraction root count; direct one-section quadratic; exact endpoint/tangency/equality rejection | Subresultant optimization and root-isolation certificates; broader adversarial populations |
| A06/A07 | Portable native v1 proofs, independent native rational checker, v2 PASS/rejection witnesses and optional bounded compact transport | Byte/checker targets across representative workloads and external consumer review |
| Operational P0 | 128 KiB immutable request snapshot; duplicate/nonfinite/depth/token rejection; typed results; independent CLI PASS checking; subprocess deadline and cleanup | Hard RSS on supported industrial hosts; 24/72-hour wall-clock soak |
| CW-16 artifact boundary | Exact binary32/64 coefficient bytes, caller policy/digest, independent bundle recheck, immutable approved bytes and non-overwriting atomic POSIX publication | Platform/device-specific artifact models, automatic worker integration and external deployment systems |
| B01-B05 research | Exact small real/complex support enclosures, complete matrix-polynomial and fixed zero-input transient bounds; separate checker | Tighter/adaptive symbol bounds and demonstrated advantage over strong baselines; external mathematics review |

The direct quadratic consumer has a reviewed fixed-degree binary64 bound and
reserves work before using its fast path. Smaller limits retain per-operation
checks. The [derivation](../research/proofs/hybrid-cascade.md) and
[separate internal review](../research/review/2026-11-29_QUADRATIC_GUARD_REVIEW.md)
identify the exact scope, including preprocessing outside the arithmetic budget.

The matrix engine enables the established complete Crouzeix-Palencia constant
with an outward rational enclosure of `1+sqrt(2)`. The proposed constant 2
remains disabled. No Lean-kernel success or external theorem approval is claimed.
See the [theorem record](../research/openai-math/theorem-review-20261129.json)
and [matrix proof contract](../research/proofs/matrix-enclosure.md).

## Finite correctness and integration evidence

The [integrated manifest](../../validation/mathematics_first_20261129/integrated/manifest.json)
binds source/tree/library hashes, commands and archived outputs.

| Check | Observed result | Scope |
|---|---|---|
| Integrated Python suite | 213/213 passed, no skips | Same Git tree as the published engine; native library explicitly enabled |
| Native CTest | 5/5 passed | FP32/FP64 predicates, cascades, independent cover checker and portable proof export |
| ASan + UBSan native build | 5/5 passed | Unchanged native source; LeakSanitizer was disabled for the host and is not claimed passed |
| Frozen 1,200-case catalog | 6,000 actual producer/consumer outcomes; zero mismatches and zero UNKNOWN | Legacy Python, hybrid f32/f64 and native f32/f64; 476 verified PASS and 724 exact rejections per method |
| Native precision audit | 540 precision-labelled cases; zero mismatches/UNKNOWN | Exact Fraction/SymPy comparison, including represented extremes |
| Native portable proof audit | 540 cases, 294 PASS proofs checked by both consumers | Every definitive result checked; 1,470 mutations rejected by both Python and native consumers (2,940 checks) |
| Bounded million-input fuzz | 1,000,000 attempted inputs: 984,565 finite comparisons and 15,435 invalid-input rejections; zero observed mismatches | Existing binary32 Python biquad integer/Fraction differential, seed 20261129; not a distinct-case, SOS or native audit |
| Clean installation CI | Linux, macOS and Windows C/C++ consumers and isolated wheel/native checks | CI execution is not three independent physical hardware families |

The full catalog is 1,200 synthetic cases, **not 6,000 unique filters**. Its
884 development and 316 historical holdout cases are regression coverage;
the holdout was already exposed and is not newly blinded. The f64 catalog lane
uses the same represented binary32 coefficient values. Native extreme-value
audits provide a separate f64 population. The two 540-case native audits reuse
the same fixture and must not be added as unique cases.

The separately added [exploratory miniDSP FL12 regression](../../validation/minidsp_fl12/README.md)
is retained. Its one field-reported filter and three coefficient exports are
not included in these frozen populations or the qualified field-corpus,
independent-device and integration counts.

Results: [catalog](../../validation/mathematics_first_20261129/integrated/integrated_catalog_1200.summary.json),
[native precision](../../validation/mathematics_first_20261129/integrated/native_precision_540.summary.json),
[native proofs](../../validation/mathematics_first_20261129/integrated/native_certificates_540.summary.json),
[million-input fuzz](../../validation/fuzz_volume_20261129/README.md),
[test log](../../validation/mathematics_first_20261129/integrated/python_tests.log),
[native sanitizer log](../../validation/mathematics_first_20261129/integrated/native_sanitizer_ctest.log).
Zero observed errors in these finite populations does not prove zero error
over all supported inputs or the ordinary-population UNKNOWN target.

The million-input run completed on the clean published engine in 121.563517
seconds, with a 180-second CPU limit, 240-second wall limit and 2 GiB address
space limit fixed before execution. All 30 declared source inputs retained
their hashes. This was one bounded invocation, not a long soak; address-space
limiting is not hard RSS enforcement. Generated attempts were not deduplicated.

## Measurements, including unfavorable outcomes

All pilots preserve raw observations and stated request boundaries. They were
run internally on one shared virtual host. They are not independent replication.

- **Full native versus hybrid:** 37 cases × four methods × 30 trials = 4,440
  timed observations. On the 6-SOS Butterworth case at 0.02, pipeline p50 was
  20.7375 ms for legacy Python, 5.2411 ms for native and 9.4953 ms for prepared
  hybrid. On attenuation-32 it was 16.0775, 6.9449 and 3.0837 ms respectively.
  These are case-specific gains. Equality returned UNKNOWN in v1 and an
  independently checked rejection in hybrid. Rejection output contracts differ.
- **Strongest single-biquad baseline:** the direct quadratic optimization
  narrowed the gap, but the existing dedicated biquad pipeline remained faster
  in every PASS case. All 1,440 post-change observations and earlier adverse
  results are preserved. See the [full hybrid tables](../../validation/hybrid/README.md).
- **Compact v2 transport:** 37 cases × two methods × 30 trials = 2,220 timed
  observations. Aggregate bytes fell from 37,969 to 19,529 (**48.5659%**).
  The original 70% stretch target was not established. Compact had higher case p50 in all 37
  cases; the median of per-case compact/JSON ratios was 1.4145. This measures
  serialization/transport/consumer work, with producer and I/O excluded from
  both lanes. See [all transport results](../../validation/proof_transport_v1/README.md).
  A [separate internal archive review](../../validation/reviews/2026-11-29-proof-transport-crossreview.md)
  checked all observations and source hashes and rejected 12 mutated archives,
  including resealed forged mathematical witnesses. It collected no new timings.
- **Matrix transient baseline:** 12 matrix/horizon pairs, 720 warm observations,
  348 power points and 696 exact Gram checks. Both bounds verified, but direct
  powers were faster in 12/12 pairs; numerical-range bounds were looser at 252
  power points and tied at 96, with no tighter result. Keep this profile
  experimental. See [all matrix counterevidence](../../validation/matrix_transient_v1/README.md).

Native per-size p95 stretch goals, 10× repeated-filter verification, 50% RSS
reduction, the historical 70% proof-byte stretch, 8-core scaling and independent
hardware reproduction are **not established**. No result was removed to improve
the conclusion. The matrix pilot does not earn M4 practical-advantage approval.

## 2026-11-29 — revised proof-byte target

At the project owner's direction, the master plan now uses a minimum 20%
reduction and a preferred 40% or greater reduction, rather than requiring the
historical 70% stretch. The 37-case pilot already exceeds both revised
thresholds against its own canonical JSON baseline (48.5659% aggregate,
including the frame). This is a retrospective comparison to the revised
target, not a new trial or approval of M2/M3. The original frozen protocol,
raw samples and 70% non-attainment remain unchanged.

External same-contract proof/codec comparisons and representative independent
replication are outstanding. Standard zlib compression alone is not a novel
algebraic algorithm or evidence of superiority over other published compressed
formats. Compact p50 was higher in every measured case (median case ratio
1.4145); prioritize bounded encode/decode and checker cost before pursuing
more compression. Continue to offer canonical JSON as the low-overhead path.
Do not weaken binding, strict mathematical acceptance, resource limits or
fail-closed behavior. No score or release gate is awarded by this amendment.

## Qualification gates and next work

| Gate | Current qualification | Missing evidence or capability |
|---|---|---|
| M0 | Partial execution | Representative licensed corpus, independent host freeze and predeclared detailed scoring rubric |
| M1 | Not approved | External mathematical review and required broad oracle/fuzz populations |
| M2 | Not approved | Core performance/RSS/scaling targets, representative holdout and independent reproduction |
| M3 | Partial execution, not approved | External proof/consumer review and full release compatibility/security evidence |
| M4 | Not approved; adverse pilot | Practical advantage, tighter/general symbol strategy and external theorem/engine review |
| M5 | Partial execution, not approved | Hard RSS enforcement, required long soak and broader fault/fuzz evidence |
| M6 | Blocked on external evidence | Authorized field coefficients, three independent integrations and external usability participants |
| M7 | Partial execution, not approved | Approved distribution, SBOM/provenance and reproducible release artifacts |

The [machine-readable qualification ledger](../../validation/mathematics_first_20261129/qualification.json)
retains null scores. The original industrial G0-G7 also remain unapproved.
Existing conditional/adaptive/roundoff and A09-A11/B06-B08 requirements have
not been silently removed or counted as implemented.

The next engineering work is independent prepared-consumer optimization and
measured crossover/bit-allocation ablations; adaptive factor/Sturm/native
coverage; a compact proof representation beyond ordinary transport compression;
and a matrix symbol method that can justify its cost against strong baselines.
Hard RSS and soak need suitable controlled hosts. Field-data, adoption and
external-review gates need actual authorized external evidence. AI-authored
reviews and self-created demos cannot approve those gates.

## Follow-up execution

The [follow-up execution plan](MATHEMATICS_FIRST_FOLLOWUP.md) tracks the next bounded engineering checkpoints, comparative measurements and remaining external gates. Historical measurements are retained.
