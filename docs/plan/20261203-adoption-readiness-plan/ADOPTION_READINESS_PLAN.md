# Dexted DSP adoption readiness

Reviewed 2026-12-03 at revision eaa68a65f2d5362aa8da193088aa617d6a7f3e48. The delivery and performance targets below are proposed criteria. Findings come from a fresh installation of 0.03, source inspection, and the recorded deployment benchmark.

## Adoption decision

Lead with an **offline deployment check for final IIR/SOS coefficients**. A developer should be able to take coefficients from an existing EQ design, apply a fixed gain policy, get an actionable decision, and give a second developer the same inputs and a verifiable proof.

The first audience is DSP developers who already export SOS filters from SciPy. Use CamillaDSP to demonstrate a corrected file going back into a working DSP engine, and CMSIS-DSP to demonstrate the approval step after quantization. Put the Crouzeix and Exact DFT material in the research section with its experimental scope.

## Adversarial findings

| Priority | A prospective adopter asks | Observation |
| --- | --- | --- |
| P0 | Can I try it now? | The wheel built from the reviewed revision installed in a fresh virtual environment. Its built-in demo gave a sampled peak of 0.03974 and an exact peak of 2. The README leads with source installation and several commands that require user-supplied files. The web demo loads an unpinned PyPI name, while the release guide describes the project as unpublished. The remote tag query was empty. |
| P0 | Can my colleague verify the proof I just made? | A plain SciPy SOS JSON array returned exit 2 with default check. Explicit format=json produced a certificate, but detached verify on the same input returned exit 2. An AutoEq TXT file similarly passed check and failed input parsing in verify. A canonical JSON object request worked for both steps. A proof made under a different threshold was rejected against the original request policy. The missing handoff is a portable canonical request with an explicit policy. |
| P0 | What is guaranteed? | The README uses a non-strict inequality in its headline math, while the executable policy uses strict inequality. It associates prefix gain with hardware overflow and presents a broad FLINT speedup. The current artifacts establish mathematical properties of represented coefficients and specific laboratory replays. The cumulative stage check measures modeled gain. The BIBO enclosure is a separate zero-state property. |
| P1 | Why add this when my existing check works? | All four methods agreed on the 36 public inputs. The grid missed two designed off-grid peaks. Slycot caught both, and its comparison wrapper deferred exact unity within its configured tolerance. Dexted agreed with the independent exact reference in all 42 cases and supplies a re-verifiable proof. The available data does not quantify the prevalence of preventable failures on public presets. |
| P1 | What will this cost my release job? | On the recorded x86-64 host and 10-section inputs, verified approvals measured 5.73 ms p50 and 8.56 ms p95. The 1.10 ms mixed-outcome median included 26 rejections out of 36. Approval medians were 1.58 ms for the 512-interval SciPy gate and 5.12 ms for python-control/Slycot. The exploratory CLI invocations took roughly 0.19–0.37 s each on this host, including startup. These invocations do not establish CLI tail latency. |
| P1 | What happens if deployment is blocked? | Local CamillaDSP and CMSIS replays show both verified outputs and blocked exports. The workflow needs an explicit recovery step for a rejected or inconclusive candidate, a pinned artifact and threshold, and an example that keeps the last approved deployment file in service until a new candidate passes. |

The installed CLI smoke returned 0 on canonical certification and detached verification, 1 on the demonstrated gain rejection and coefficient mismatch, and 3 on budget exhaustion. Browser readiness was assessed from source. The measurements represent local evaluation and earlier laboratory replays.

## Execution sequence

| Phase | Work | Completion criterion |
| --- | --- | --- |
| **P0 · Days 1–2** | Rewrite the landing page around one runnable example. Show an expected approval and an intentional block. Move broad speed and application claims into scoped evidence. Offer a tagged wheel and checksum after publication approval. Lead with the installed CLI unless a pinned browser build has been verified. | README commands work in clean Linux and Windows environments. Run five independent first-use trials with a median under 3 minutes to the first result. Display the package version and digest alongside any release download. |
| **P0 · Days 3–4** | Create a portable request for SciPy SOS and the documented external formats. Preserve final represented coefficients, the processing sample rate, and the caller's explicit gain cap. Publish a documented normalization/export path or extend verify to reparse the original format under the same explicit policy. | A developer can go from an existing input to a separately verified proof. Regression fixtures cover PASS, strict equality, instability, unsupported input, UNKNOWN, changed coefficients, changed cap, and a stale deployment output. Failed or inconclusive checks preserve the last approved deployment file. |
| **P1 · Days 5–7** | Benchmark a locked cohort of at least 100 public or permitted inputs with at least 25 held-out inputs grouped by preset family. Track 1, 5, 10, 20 and 64 section cases, and separate approvals, rejections, instability and UNKNOWN. Time format I/O, proof production, serialization, recheck, and process startup separately. Use identical coefficient bits and policy for the exact reference and numerical comparators. | Zero false PASS on every resolved held-out case. Keep any unresolved reference cases visible. Zero UNKNOWN on starter fixtures, with coverage and UNKNOWN reasons for every benchmark tier. Proposed initial budget on comparable x86-64 is p95 at most 10 ms for a verified 10-section approval. Measure the starter CLI against a 0.5 s p95 target on each advertised platform. Publish batch throughput, RSS, resource ceilings, and raw samples. |
| **P1 · Days 8–10** | Deliver a SciPy migration example, one CamillaDSP before/after walkthrough, and one CMSIS replay with an approved build and a blocked export. Ask representative developers to try their own inputs once authorized. Record feedback only with consent. | At least four of five first-time participants finish the starter task and at least three verify their own input within 10 minutes. Keep anonymized friction notes. Claim independent adoption when a user documents actual use and allows it to be cited. |

Profile the approved path before changing the solver. Measure whether the cost sits in input preparation, certificate production or independent checking. Evaluate prepared coefficients and the existing checked hybrid path on the same held-out suite. Keep the proof obligations and fail-closed behavior fixed.

## Minimum evidence a visitor should see

1. **One-minute starter.** Use a checked-in input with known output and an independent recheck. Link controls for approval, rejection and budget exhaustion.
2. **SciPy migration snippet.** Take an existing SOS array through normalization, policy, and detached proof. State the linear gain units and the exact point where coefficients are rounded.
3. **Two deployment receipts.** Use the HD 650 CamillaDSP example for correcting and verifying the file before executing it. Use the AKG K371 Q15 replay for approved host execution and the ATH-M50x Q15 case for blocked delivery. Identify the intentional Gain in the CamillaDSP fixture. Claim target-device overflow, saturation, or timing results once an identified target has been measured.
4. **Benchmark table.** Display approved-only p50 and p95, wrong approvals, inconclusive cases, and proof availability. Keep public and designed inputs in separate rows. Link the raw outcomes and timing inclusions. A short capture of the starter run can help once the CLI path is stable.

## Evidence and reproduction

- [Pinned README](https://github.com/dextune/dexted-dsp/blob/eaa68a65f2d5362aa8da193088aa617d6a7f3e48/README.md) and [browser demo source](https://github.com/dextune/dexted-dsp/blob/eaa68a65f2d5362aa8da193088aa617d6a7f3e48/docs/web-demo/index.html).
- [Deployment benchmark and raw trials](https://github.com/dextune/dexted-dsp/tree/eaa68a65f2d5362aa8da193088aa617d6a7f3e48/validation/runs/deployment/20261203-020022-eq-gate-replacement). The approval p95 uses the 70 Dexted timings for the 10 oracle-approved public cases.
- [Release and installation rules](../../project/RELEASING.md) and [tested workflows](../../../examples/README.md).
- The [SciPy SOS response](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz_sos.html) API samples a frequency response. The [python-control norm](https://python-control.readthedocs.io/en/stable/generated/control.linfnorm.html) API provides a numerical estimate. The [CamillaDSP configuration check](https://www.camilladsp.com/docs/camilladsp/4.1.x/) validates the configuration.

With a fresh installation, save the one-row SciPy array below as sos.json.

    [[0.5, 0, 0, 1.0, 0, 0]]

    dexted-dsp check sos.json
    dexted-dsp check sos.json --format json --max-gain 1.0 --output proof.json
    dexted-dsp verify sos.json proof.json

At 0.03 these commands exit 2, 0 and 2 respectively. With the following two-line AutoEq preset, check exits 0 and detached verify returns exit 2. Canonical request objects support detached verification and give exit 1 when the original input binding changes.

    Preamp: -6 dB
    Filter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1

## 0.04 execution status

The [adoption checkpoint](../../../validation/runs/adoption/20261203-024323-portable-proof/README.md) records the portable-request handoff, measured local first use, 136 comparison cases, and runtime replays. Independent participants, Windows, and public package publication have separate pending acceptance checks.
