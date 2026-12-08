# 05 — Phase 5: Tiered Validation Corpus, Target Qualification, and Independent Evidence (`0.9.0`)

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Previous:** [04-phase3-wcpg-and-performance.md](04-phase3-wcpg-and-performance.md)
- **Next:** [06-phase6-release-backlog-and-gates.md](06-phase6-release-backlog-and-gates.md)
- **Closes:** `BEN-01` (scale), `PROD-01` (target & integration evidence)

---

## 1. Tiered Frozen Validation Corpus

Scale corpus qualification in three disciplined stages so validation stays computationally tractable, legally clean, and auditable rather than stalling on an unachievable upfront target:

- **Stage A — Scalar Pilot (`1,000` unique cases):** Required before `0.5.0` to qualify Q15/Q31. Require zero false approvals/rejections and unresolved references on the pilot, at least 99% decisions and at most 1% `UNKNOWN` in each format/cohort. Performance tuning uses a separately pinned same-contract benchmark.
- **Stage B — Core Release Corpus (`10,000` unique cases):** **Mandatory for `1.0.0` (Tier-1 Gate G2).**
- **Stage C — Extended Industrial Corpus (`100,000` unique cases):** Stretch / nightly qualification tier as compute budgets and licensed public preset sources permit.

Repeated timing trials, audio sample lengths, and tamper mutations are counted **separately** from unique filter instances. Group holdouts strictly by originating design/preset family (>= 20% held out per cohort; document any exception) and lock holdout SHA-256 manifests before algorithm tuning.

| Cohort | Stage B (`10k` Mandatory) | Stage C (`100k` Stretch) | Required Diversity & Provenance Rules |
| --- | ---: | ---: | --- |
| Ordinary IIR/SOS | 2,500 | 25,000 | Butterworth, Chebyshev I/II, elliptic, parametric EQ, Linkwitz-Riley crossovers; 1, 5, 10, 20, 32, 48, 64 sections; 8–192 kHz. |
| High-order / high-Q | 2,000 | 20,000 | Off-grid narrow resonances, clustered and repeated poles ($r \to 0.9999$), near-unit-circle pole-zero cancellations, extreme bandwidths, exact strict-boundary fixtures ($\|H\|_\infty = \gamma$). |
| Public / licensed application filters | 2,000 | 20,000 | Real exported presets (e.g., W3C Audio EQ, ITU-R BS.1770, IEC 60098 RIAA, AutoEq/REW/CamillaDSP with explicit source, license, and **independent family grouping**). **Honest shortfall rule:** if fewer than 2,000 (or 20,000) distinct, license-clean, family-independent real presets exist, record the exact count and shortfall rather than silently substituting synthetic filters. |
| Fixed-point adversarial | 1,500 | 15,000 | Q15/Q31 `postShift` edge cases, `INT_MIN` feedback sign boundaries, near-unstable quantization shifts, Q31 `2.62` intermediate MAC wraparound, Q15 `postShift=15` 32-bit `__SSAT` boundary, worst-case matched-sign WCPG inputs, deadband limit cycles. |
| FDN and TV-SVF | 1,000 | 10,000 | Unitary/Hadamard/Householder/perturbed mixing matrices, absorption cascades, stable/unstable contraction, continuous `(g, k)` parameter boxes and modulation trajectories. |
| Boundary & malformed inputs | 1,000 | 10,000 | Invalid types (booleans, strings), NaN/Inf, exact thresholds, tampered manifests/proofs/headers, duplicate JSON keys, schema mismatches, resource-exhaustion payloads. |

### 1.1 Multi-Oracle Cross-Check & Outcome Accounting

Store generator commit, seed, source/license metadata, exact coefficient hex/raw integers, expected policy, train/holdout family label, oracle versions, and SHA-256 digests in a machine-readable corpus manifest. Never commit license-restricted third-party data.

- **Independent oracles:** SymPy exact rational root counting, FLINT exact polynomial root isolation, MPFR/Arb outward-rounded enclosures (where applicable), independent exact integer recurrence oracle, and pinned upstream `ARM-software/CMSIS-DSP v1.16.2` C kernels.
- **Disagreement rule:** Any Dexted-vs-oracle disagreement is marked `UNRESOLVED` and blocks release until root-caused. Never fabricate an expected oracle label from a Dexted output.
- **Mandatory metrics (never report percentages without denominators and unresolved counts):** `TP`, `TN`, `false_approvals` (must be `0`), `false_rejections`, `unknown`, `invalid_request`, `oracle_unresolved`, `tamper_rejected`, and per-cohort coverage. Explicitly note that `0` observed false approvals on a finite corpus is empirical evidence, not a universal probabilistic guarantee.

---

## 2. Two-Tier Platform & Target Hardware Qualification Matrix

Decouple **core library release readiness (Tier 1)** from **physical MCU board procurement (Tier 2)** so software safety releases are never held hostage by hardware availability, while strictly forbidding host or emulated runs from ever being advertised as physical silicon qualification.

### 2.1 Tier 1 — Core Software & Host Scalar Qualification (Mandatory for `1.0.0`)

| Platform / Environment | Required Evidence | Sanitizer & Compiler Policy |
| --- | --- | --- |
| **x86-64 Linux, Windows, macOS** | Full Python 3.10/3.12/3.13 test suite, C++20 `ctest` + installed CMake consumer, pinned `CMSIS-DSP v1.16.2` scalar Q15/Q31/F32/DF2T_F32/DF2T_F64 differential replay, and bit-exact integer-oracle parity across all replayed fixtures. Explicitly labeled **host-scalar evidence**. | Run ASan + UBSan + strict warnings (`-Wall -Wextra -Werror`, MSVC `/W4 /WX`) on **Dexted C++20 code** (`src/cpp/`). For **unmodified upstream Arm C kernels** (which contain legacy signed bit-shifts such as `acc_h << uShift` in `arm_biquad_cascade_df1_q31.c`), compile unmodified with `-O2`/`-O0` for differential bit-exact replay and document any upstream-C UBSan diagnostics separately rather than silently patching vendor source. |
| **Arm64 (Linux/macOS host)** | Native C++20 build, `ctest`, Python suite, and scalar CMSIS-DSP differential replay. Separate SIMD/NEON profiles require independent qualification. | Same compiler/sanitizer separation as x86-64. |
| **QEMU Cortex-M (Required Scalar Regression)** | Cross-compiled Q15/Q31 ELF on Cortex-M4, M7, and M55 with sample and per-block state parity and no-mutation rejection checks. | Record as emulated scalar functional evidence. |

### 2.2 Tier 2 — Physical Target Hardware Qualification (Additive Per-Target Receipts)

Advertise a physical MCU target as qualified **only after** its exact receipt bundle is recorded under `validation/runs/hardware/YYYYMMDD-HHMMSS-<target>/`:

| Target Board | Qualified Profile(s) | Required Physical Evidence |
| --- | --- | --- |
| **Cortex-M4 / Cortex-M7** | `cmsis-v1.16.2-df1-q15-scalar`, `cmsis-v1.16.2-df1-q31-scalar`, and later `cmsis-v1.16.2-df1-q15-dsp` | Exact MCU part/board revision, toolchain (`arm-none-eabi-gcc` / `armclang`) version and exact flags (`-mcpu`, `-mthumb`, `-O2`, `-DARM_MATH_DSP`), firmware ELF SHA-256, input/output/state trace SHA-256s, sample-for-sample and state-for-state parity against the exact integer oracle, and repeated 30-minute long-run streaming sessions recording peak error and resource use. |
| **Cortex-M55** | Distinct MVE/Helium profile (zero inherited scalar approval) | Exact Helium/MVE instruction-level profile model, physical M55 board execution traces, and intermediate accumulator/narrowing verification. |
| **RISC-V** | Portable C++20 integer oracle / C ABI smoke | Explicit portability receipt only; never marketed as CMSIS Arm hardware certification. |

**Target replay protocol (Tier 1 & Tier 2):**
- Compare every output sample and every final stage state register against the profile-exact integer reference across impulse, step, multitone, broadband noise, full-range alternating `±max_input`, matched-sign WCPG worst-case sequences, boundary `INT_MIN`/`INT_MAX` cases, and multi-block schedules (`blockSize = 1, 3, 16, 64, 512`).
- Record initial/reset state, `postShift`, raw coefficient bytes, and block-size schedule in `manifest.json`.
- If a physical board is unavailable during a release cycle, mark that target explicitly `BLOCKED (hardware unavailable)` in the release notes; never relax the gate or substitute host execution.

---

## 3. Independent Evidence, Peer Review, and Runnable Domain Workflows

### 3.1 Independent Review & External Reproduction

- Maintain an updated [independent review packet](../../research/review/INDEPENDENT_REVIEW_PACKET.md) covering the `dexted-dsp/deployment/v1` specification, exact partial-MAC WCPG derivation, Lean 4 Tier 2A/2B theorems, and locked benchmark protocols.
- Request at least one external DSP/formal-methods review and at least one independent current-source reproduction on a separate environment. Obtain explicit consent before attributing external reviewers or citing external adopters; strictly separate maintainer tests from third-party validation.

### 3.2 Eight Runnable Isolated-Wheel Domain Workflows

Provide reproducible example workflows under `examples/<slug>/<slug>.md` (following `check_repository_layout.py` conventions) covering representative DSP domains:
1. Embedded parametric EQ (`q31` / `q15` scalar CMSIS-DSP)
2. Multi-band digital crossover (Linkwitz-Riley / Butterworth high-order mask + stage scaling)
3. Hearing-aid-style low-precision signal processing (`q15` strict headroom & limit-cycle analysis)
4. Feedback Delay Network (FDN) reverb stability (`fdn/v1`)
5. Time-varying synthesizer TPT-SVF modulation box (`tv-svf/v1`)
6. Active-noise-control (ANC)-style group-delay and minimum-phase constraints (`phase-delay/v1`)
7. Automotive-style audio/sensor fixed-point biquad chain (`deployment/v1` rollback gate)
8. Industrial-control-style fixed-point compensator (`wcpg` bounded-input non-overflow)

> [!IMPORTANT]
> **Scope disclosure:** These workflows are representative numerical-engineering examples, **not** medical (IEC 62304 / FDA), automotive (ISO 26262), or industrial functional-safety (IEC 61508) certifications.

**Mandatory workflow contract:** Every workflow must execute cleanly from an **isolated installed wheel** (no `PYTHONPATH`, no hidden repo-relative state unless explicitly cloning examples) and demonstrate: (1) known input & external policy, (2) an accepted candidate with independent proof replay, (3) a rejected candidate preserving the last approved artifact generation, and (4) final output SHA-256 verification.
