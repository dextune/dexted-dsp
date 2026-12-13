# Implementation progress against the 9.5/10 plan

Current engineering work is tracked in the [2026-12-08 production DSP plan set](../plan/20261208-production-dsp-roadmap/README.md) (indexed in [docs/plan/README.md](../plan/README.md)). Historical `0.07` checkpoint records remain in the [research ledger](../plan/20261203-mathematics-first-research-program/MATHEMATICS_FIRST_RESEARCH_PROGRAM.json) and [research program](../plan/20261203-mathematics-first-research-program/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md). The earlier assessments below provide historical context.

## 0.7.0 release candidate

The December 13, 2026 runs cover three different questions.

| Question | Observed result | Scope |
| --- | --- | --- |
| Which presets passed the scalar checks? | Q31 approvals increased from 3 to 11 of 11 fixed-order application presets. Q15 had 4 refusals and 7 undecided cases. | [Host qualification](../../validation/runs/release/20261213-120939-practical-070/README.md) under the recorded policies. The separate Q31 application reference was unresolved. |
| Does the compiled firmware preserve state? | The scalar builds matched the reference outputs and states on M4, M7 and M55 in QEMU. | [Firmware runs](../../validation/runs/release/20261213-124000-cortex-m-070/README.md) cover the tested inputs and linked binaries. |
| How much time does the stereo filter use? | At the M55 model's 100 MHz setting, the 48-stage filter's p95 fell from 1,757.33 to 963.20 µs with compiler tuning and the fixed Q31 adapter. | [Stereo comparison](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) with 64 frames at 48 kHz. Physical callback timing is unmeasured. |

The intrinsic Helium Q31 kernel changed 45,006 output samples on the 48-stage run. Keep it outside the scalar approval. The [testing guide](../guides/TESTING.md#scalar-cmsis-dsp-qualification) explains how to reproduce this result. Public packaging and independent validation remain open.

## 2026-12-01 Python v1 SOS consumer

The default Python v1 checker reuses exact Bernstein work for bounded dyadic covers. The existing Fraction verifier remains the fallback. The producer, proof schema and native ABI are unchanged. Installed-package verification and matched VM benchmarks (archived path `../../validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md`) apply only to the documented configuration and workload; the research-alpha and external validation restrictions below still apply.

## 2026-11-29 source update

The main branch now includes binary64 native predicates, portable native proof
generation, an independently implemented native rational consumer, immutable
prepared SOS products, an opt-in exact hybrid/Sturm solver, bounded immutable
CLI requests and subprocess supervision. The experimental matrix engine has
exact support enclosures, complete Crouzeix-Palencia polynomial bounds and
fixed zero-input transient bounds. The proposed theorem constant 2 is disabled.

The hybrid pilot archive (archived path `../../validation/hybrid/README.md`) retains untrimmed
measurements and the strongest existing single-biquad comparator, including
regressions. The [internal implementation review](../research/review/2026-11-29_IMPLEMENTATION_CROSS_REVIEW.md)
records its exact scope and reviewed revisions. Neither record is an independent
external audit or a completed qualification gate. See the execution ledger for
current tests, source revisions, remaining limits and release-gate status.

## Historical source assessment — 2026-10-08

**Reference:** `DEXTED_DSP_95_MASTER_PLAN.md` (user-approved local planning artifact).
This historical status describes then-implemented source, not an achieved numerical score.

A green CI or finished README does **not** imply 9.5/10. Expert review, public distribution and external adoption are separate prerequisites.

| Work package | Present source-state | Remaining exit gate |
|---|---|---|
| H-01/H-02 | Root hook, executable hidden-peak demo, archived evidence connected | Blind-user tests (9/10) and independent UX review |
| U-01/U-02 | SOS inspection, failure reasons, JSON/Markdown CLI, SciPy and release-gate examples | 3 real partner projects; clean external install |
| U-03 | Provable gain intervals and **rational cosine peak-location intervals for biquads** | Certified Hz conversion, SOS peak-location solver, external mathematical review |
| U-04 | Native C++20 binary32 SOS predicate and error-aware C ABI | 3-OS native CI, serializable native proof, hardened resource budgets |
| Q-01 | Deterministic property/tamper tests and source-level fuzz runner | 50,000 nightly cases running in GitHub Actions; external audit |
| B-01/B-02 | Historical v0.1.0 dataset frozen; **25-case designed-SOS pilot** and **9-case SciPy + python-control competitive run** (30 time + 30 heap trials per case/method), raw-data auditor and SHA-based split | >=1,000-case licensed representative holdout, fair norm baseline, 3 machine families, independent reproduction |
| R-01/R-02 | Conditional design note and pinned source documented | New theorem assumptions independently checked; executable research PoC remains absent |
| P-01/P-02 | Native 3-OS GitHub Actions matrix and clean CMake consumers passed on 2026-10-08, release checklist | Independent cross-host replication, trusted publishing and approved GitHub/PyPI release |
| X-01 | External evaluation rubric specified | 5 domain reviewers, 10 new users, >=3 integrations |

**Release restrictions:** repository visibility and PyPI/GitHub Releases are not changed automatically. Public release requires explicit approval, namespace ownership checks and source/binary provenance. No speed or sound-quality improvement is asserted without fair real-world benchmarking.

## G3 — next executed validation gate: independent exact algorithm

The [W3C Audio EQ cookbook integration](eq-workflow.md) and
[synthetic design catalog](../../benchmarks/suites/EQ_CATALOG_PROTOCOL.md)
cover 1,200 generated EQ/notch/lowpass/highpass designs with a fixed seed and
SHA-256 contract. An exact symbolic rational-polynomial root-count method,
implemented with SymPy and distinct from the shipped integer Bernstein
subdivision, has a frozen 64-case holdout reference with 25 passes and 39
strict-limit failures. CI runs the oracle alone on all 1,200 and compares
the actual Dexted producer + rechecked certificates on those 64 cases.
The 1,200-case reference-only calculation is NOT a measurement of shipped-code
correctness. Any failure blocks CI; an 'unknown' is retained, not counted as
certified. [External reviewer packet](../research/review/INDEPENDENT_REVIEW_PACKET.md).

**Still not complete:** no field-collected or appropriately licensed production
SOS exports; no independent third-party mathematical proof audit; no user
interviews; no independent third-party benchmark reproduction or OpenAI theorem runtime implementation.
Scores remain unverified and the 9.5/10 gates stay open.

## Competitive pilot: measured, but not product validation (2026-10-08)

The [current-source competitive benchmark](../../benchmarks/competitive/README.md)
uses actual SciPy `signal.freqz_sos` and python-control
`frequency_response` on nine preselected synthetic float32 SOS filters.
Both sampling gates falsely pass **the same** constructed hidden-peak case;
adding verified Dexted proof rejects it. Wall p50 rises from 0.230 to
1.258 ms (SciPy) and from 0.217 to 1.142 ms (control). A whole-band proof
is extra validation, not a speedup of sampled frequency response.

The original frozen 30-time/30-Python-allocation trial archive and SymPy
independent rational-polynomial oracle are preserved. CI on the final
2026-10-08 release-candidate code passed on Linux, macOS and Windows,
including the native consumer. Memory data concern Python-traced peaks,
not native allocation/RSS. No unmeasured production improvement claims.

**Remaining required work before describing the library as complete:**
representative licensed real filter exports and independent hardware runs;
mathematical review outside the project; packaging/release automation and
API stabilization; production integration testing and UX assessment; true
native memory/RSS evidence; and optional certified cascade peak locations
or device-roundoff models as separate product tracks.
