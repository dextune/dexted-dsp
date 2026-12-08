# Production DSP Library Engineering Plan (`0.4.0` -> `1.0.0`)

- **Date:** 2026-12-08
- **Status:** Day-0 and 0.5.0 scalar deployment implemented. The execution ledger records verified scope; later milestones remain prospective.
- **Reviewed Baseline:** Commit [`50f4ed4aff7e125f7b60758d0f3cf967e4685f99`](https://github.com/dextune/dexted-dsp/commit/50f4ed4aff7e125f7b60758d0f3cf967e4685f99) (`dexted-dsp 0.4.0`).
- **Pinned External Kernel Baseline:** `ARM-software/CMSIS-DSP v1.16.2` at commit `d5717e454fec0337bef114a21f1d2d01d74f2701`.
- **Target Releases:** `Day-0 (0.4.x hotfix)` -> `0.5.0` -> `0.5.x` -> `0.6.0` -> `0.6.x` -> `0.9.0` -> `1.0.0`.
- **Supersedes:** Monolithic draft `docs/plan/ROADMAP_TO_95_LIBRARY.md` (commit `afaa398`), restructured into a modular plan set and corrected for code, hardware, Lean 4, mathematical, and operational defects identified during the 2026-12-08 adversarial review.
- **Return to:** [Master Plan Index](../README.md) · [Documentation Hub](../../README.md) · [Repository Rules](../../../AGENTS.md)

---

## 1. Strategic Objective

Dexted DSP's core differentiation is a **proof-carrying DSP deployment pipeline with independently verifiable, profile-exact numerical safety contracts and a fast, zero-dependency Python/C++20 certified state-space WCPG engine**. Every workstream in this plan serves that contract; speculative research or unchecked features remain strictly subordinate.

Rather than relying on a zero-slack self-scored numerical rubric (which proved vulnerable to goalpost drift between `0.3.0` and `0.4.0`), `1.0.0` qualification is governed by **objective binary pass/fail engineering gates (`G0`–`G6`)** split into two transparent tiers:

- **Tier 1 — Core Software & Host Scalar Certified (mandatory for `1.0.0`):** Zero unresolved P0 correctness/safety findings, strict fail-closed fixed-point deployment manifests built on `io/artifact.py`, real-domain Core Lean 4 verification + CI, fast WCPG/native parity, locked 10,000-case multi-oracle corpus, clean wheel/sdist/CMake packaging, and honest scope claims.
- **Tier 2 — Physical Target Board & External Qualification (additive per-target receipts):** Physical Cortex-M4/M7/M55 hardware execution traces, SIMD/DSP/MVE-specific profiles, 100,000-case extended corpus, and independent third-party peer review/reproduction. Unavailable boards or external review lead times are explicitly marked `BLOCKED` per target and never falsified or conflated with host scalar execution.

---

## 2. Plan Document Set Map

Read in numbered order for full architectural context, or jump directly to the owning subsystem specification:

| # | Document | Responsibility | Primary Milestones |
| --- | --- | --- | --- |
| 01 | [01-baseline-audit-and-invariants.md](01-baseline-audit-and-invariants.md) | Cold baseline audit (`50f4ed4`), complete blocking findings register (`D0-01`..`D0-04`, `HW-01`..`HW-07`, `FM`, `BEN`, `PERF`, `RES`, `PROD`), adversarial revisions over `afaa398`, and non-negotiable engineering invariants. | Baseline (`0.4.0`) |
| 02 | [02-day0-and-phase1-hardware-safety.md](02-day0-and-phase1-hardware-safety.md) | Immediate Day-0 correctness/credibility fixes; Phase 1 target-locked CMSIS profiles, strict deployment API/CLI/Action, Q31 `postShift` auto-escalation, Q15 32-bit `__SSAT` narrowing model, unified `artifact.py` deployment manifest, exact integer engine, mathematical non-overflow proof obligations, and P0 adversarial regression matrix. | Day-0, `0.5.0` (P0) |
| 03 | [03-phase2-formal-verification.md](03-phase2-formal-verification.md) | Staged 3-tier Lean 4 formal verification roadmap (Tier 2A Core real-domain + Bernstein reconstruction + Lean CI; Tier 2B scalar DF1 WCPG finite-word induction; Tier 2C post-1.0 FDN/TV-SVF/parser), axiom audits, and explicit trusted-computing-base (TCB) boundaries. | `0.5.x`, `0.7.x`–`0.9.0` |
| 04 | [04-phase3-wcpg-and-performance.md](04-phase3-wcpg-and-performance.md) | Engineering-first WCPG acceleration (eliminating `O(M^2)` `Fraction.gcd` hot loops + C++20 native parity), outward-rounded dyadic/ball Adaptive Block WCPG research, mathematical retirement of Crouzeix `z^L` from production gates, exact polynomial optimization, equal-contract benchmarks against real DSP peers (`WCPG` C lib, Slycot, Gappa/FPTaylor) + FLINT factored-SOS lanes, and honest audio/SNR protocols. | `0.6.0`, `0.6.x` |
| 05 | [05-phase5-validation-and-targets.md](05-phase5-validation-and-targets.md) | Tiered frozen validation corpus (`1,000` -> `10,000` Core -> `100,000` stretch), multi-oracle disagreement handling, Tier-1 host/emulated vs Tier-2 physical Cortex-M4/M7/M55 qualification matrix, upstream C sanitizer policy, 8 runnable domain workflows, and independent reproduction rules. | `0.9.0` |
| 06 | [06-phase6-release-backlog-and-gates.md](06-phase6-release-backlog-and-gates.md) | Release engineering, packaging/ABI/SBOM/provenance, migration guides, dependency-ordered execution backlog (`Order 00`–`Order 12`), repeated engineering cycle & `validation/runs/` evidence contract, baseline verification commands, and normative final release gates (`G0`–`G6`). | `1.0.0` |

---

## 3. Dependency-Ordered Milestone Overview

Milestones are strictly dependency-ordered, not calendar commitments. Commit small, reviewable changes with tests; bump package versions only when cutting a release (see [AGENTS.md](../../../AGENTS.md#versioning-and-releases)). If a research candidate fails its predeclared acceptance criteria, record the negative result honestly and retain the verified safe path rather than weakening any gate.

| Phase | Target Milestone | Primary Deliverables | Exit Summary |
| --- | --- | --- | --- |
| **Day-0** | `0.4.x` (pre-0.5) | Fix `wcpg.py` `INT_MIN` feedback sign bug (`D0-01`), add Lean `biquadDenEval` equivalence & theorem naming (`D0-02`), remove dummy `[Q.one]` cascade vector stub (`D0-03`), align `README.md` with unpublished PyPI & verified scope (`D0-04`). | Zero known silent correctness bugs or false public claims on `main`. |
| **P0 / Phase 1** | `0.5.0` | Immutable scalar Q15/Q31 profiles, strict deployment API/CLI/Action with explicit migration, Q31 `postShift` auto-escalation, canonical deployment bundle (`dexted-dsp/deployment/v1`), profile-exact integer simulator & witness replay, independent partial-MAC/non-narrowing verification. | `HW-01` through `HW-07` closed for pinned scalar Q15/Q31 kernels; zero official scalar pilot false approvals; sample- and state-exact parity against pinned Arm CMSIS-DSP on host and the three QEMU Cortex-M models. |
| **P1 / Phase 2A** | `0.5.x` | Modular Lean 4 core (`Rational`, `Polynomial`, `Schur`, `Bernstein`, `DyadicCover`, `RationalSOS`), real-domain strict positivity, complete Bernstein reconstruction, mandatory Lean CI + `#print axioms` gate. | Core transfer-function consumer soundness formally verified over `ℝ` in CI with zero unapproved axioms. |
| **P1 / Phase 3A & 4** | `0.6.0` -> `0.6.x` | Eliminate `wcpg.py` `O(M^2)` `Fraction.gcd` bottleneck, port WCPG & fixed-point oracle to C++20, evaluate outward-rounded Adaptive Block WCPG against the accelerated baseline, run equal-contract benchmarks vs DSP peers (`WCPG`, Slycot, Gappa/FPTaylor) + FLINT factored-SOS lane. | >= 10x WCPG speedup on multi-stage cascades via engineering cleanup + native parity; honest multi-peer benchmark receipts with all competitor losses published. |
| **P1 / Phase 2B & 5** | `0.7.x` -> `0.9.0` | Lean 4 scalar DF1 WCPG & finite-word induction (`BIBO`, `FixedPoint`, `WCPG`, `Deployment`), frozen `1,000` -> `10,000`-case multi-oracle corpus, Tier-1 host/QEMU differential & sanitizer suite, 8 isolated-wheel workflows, optional Tier-2 physical Cortex-M board receipts. | Scalar deployment safety theorem linked in Lean CI; zero false approvals on locked 10k corpus; every advertised target backed by immutable receipts. |
| **P2 / Phase 6** | `1.0.0` | Frozen schemas & C ABI, reproducible wheel/sdist & installed CMake consumer checks, SBOM/provenance, migration guides, external review packet, maintainer-authorized release. | All Tier-1 mandatory gates (`G0`–`G6`) green; Tier-2 status honestly disclosed; explicit authorization obtained prior to public PyPI/GitHub release. |

---

## 4. Execution Status Ledger

| Checkpoint | Baseline Commit | Implementation Commit | Verified Evidence Path | Status |
| --- | --- | --- | --- | --- |
| Plan Set Initialized | `50f4ed4` (`0.4.0`) | *pending* | *pending* | `proposed` |
| Day-0 Hotfixes (`Order 00`) | `50f4ed4` | 0.5.0 source | [Scalar checkpoint](../../../validation/runs/deployment/20261208-073000-cmsis-scalar-release/README.md) | `verified locally` |
| Phase 1 (`0.5.0` Hardware Safety) | `50f4ed4` | 0.5.0 source | [Scalar checkpoint](../../../validation/runs/deployment/20261208-073000-cmsis-scalar-release/README.md) | `verified locally` |
| Phase 2A (`0.5.x` Lean Core + CI) | *pending* | *pending* | *pending* | `pending` |
| Phase 3/4 (`0.6.0`–`0.6.x` WCPG & Perf) | *pending* | *pending* | *pending* | `pending` |
| Phase 2B & 5 (`0.7.x`–`0.9.0` Validation) | *pending* | *pending* | *pending* | `pending` |
| Phase 6 (`1.0.0` Release Qualification) | *pending* | *pending* | *pending* | `pending` |

---

## 5. Complementary Historical Records

Keep the following dated records untouched as provenance (do not rewrite their historical evidence):

- [20261206-roadmap-to-93-library](../20261206-roadmap-to-93-library/README.md) — `0.2.0` -> `0.3.0` completed engineering milestone.
- [20261206-dsp-recognition-roadmap](../20261206-dsp-recognition-roadmap/README.md) — `0.2.0` modernization snapshot.
- [20261203-adoption-readiness-plan](../20261203-adoption-readiness-plan/README.md) — First-use friction audit and CLI/approval latency targets.
- [20261203-mathematics-first-research-program](../20261203-mathematics-first-research-program/README.md) — Checkpoint `0.07` state ledger and early Crouzeix/DFT screens.
