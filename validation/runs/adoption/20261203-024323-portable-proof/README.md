# Portable proof and adoption benchmark · 0.04

Baseline `eaa68a65f2d5362aa8da193088aa617d6a7f3e48`. This manual run validates first use, an external-format handoff, and the recorded decision budgets on Linux x86-64.

## What now works

SciPy SOS arrays, AutoEq imports and supported channel-specific CamillaDSP configurations use the same representation and gain options for checking and detached verification. The prepare command writes the normalized request with the represented coefficient precision and caller's gain cap. Installed-package tests cover changed inputs and policy, source format changes, failure preservation, and exit codes. The walkthrough starts with a checked-in SciPy SOS array.

A 64-section fixture exposed a v2 producer exception at its expanded polynomial degree limit. It now reports UNKNOWN. The legacy gate reports a verification resource limit when a positive claim exceeds the v1 consumer's 32-section budget, preserving its previous refusal to approve those claims. The legacy checker remains the default. Earlier failed attempts and both completed benchmark sweeps are included.

## Matched decisions

The 136 inputs comprise 36 public AutoEq representation pairs matched by the frozen, independently audited coefficient hashes and 100 deterministic analytic fixtures. Forty analytic cases belong to the declared repeated-pole and Nyquist holdouts. These fixtures measure coverage at known strict boundaries and do not estimate public failure rates.

| Method | Public false PASS / UNKNOWN | Public verified or numerical approval p95 | Analytic false PASS / UNKNOWN | Holdout false PASS / UNKNOWN |
| --- | ---: | ---: | ---: | ---: |
| Dexted legacy with independent checker | 0 / 0 | 8.19 ms | 0 / 10 | 0 / 4 |
| Dexted hybrid with independent checker | 0 / 0 | 726.49 ms | 0 / 17 | 0 / 8 |
| SciPy 512-interval grid | 0 / 0 | 2.78 ms | 4 / 0 | 4 / 0 |
| python-control/Slycot | 0 / 0 | 7.76 ms | 0 / 20 | 0 / 10 |

All methods agreed on the public tier. The four incorrect grid approvals occurred on designed exact equality cases. The Dexted UNKNOWN results in this run occur at 64 sections. Both exact lanes have zero false rejections on resolved cases. The legacy public approval p95 falls below the proposed 10 ms budget on this host. The starter CLI p95 was 154 ms across 15 fresh subprocesses on the same host.

The legacy lane completed one 136-input in-process sweep in 0.75 s. The corresponding hybrid, sampled-grid and numerical sweeps took 4.94 s, 0.35 s and 2.72 s. This sweep includes all outcomes. Across 30 profiles on approved public inputs, median legacy generation cost was 1.64 ms and independent verification cost was 4.97 ms. Timing for cases with finite verified approvals excludes UNKNOWN decisions from approval-latency percentiles. The benchmark process peaked at 179,616 KiB RSS, including numerical dependencies and retained trials. This figure is not the verifier's per-request memory consumption. [Raw trials](trials.json) · [earlier completed sweep](first-completed-trials.json) · [methodology](../../../../benchmarks/competitive/adoption-gate-protocol.md)

## Local deployment and installation

- The installed wheel passed 310 unit and integration tests, with four environment-dependent skips. Five native CTests and the installed C and C++ consumers passed. Wheel and sdist install checks passed in clean Linux virtual environments.
- Five automated clean-environment trials with the local wheel completed the first demo, the proof handoff, negative verdict and budget exhaustion check. The median first result was 3.94 seconds on one Linux host with the local wheel already built. Independent first-time developer trials and Windows validation remain open.
- CamillaDSP 3.0.1 replayed the corrected HD 650 stereo configuration for 12,000 frames. CMSIS-DSP 1.17.0 replayed the approved AKG K371 Q15 and ATH-M50x F32 headers through its x86-64 scalar code for 4,096 samples each. The Q15 result matched the integer reference exactly. Both unapproved ATH-M50x Q15 variants stayed blocked.
- The evidence includes checksums of the tested wheel and sdist, raw observations and tool output. The checked build uses local distributions. Windows, a public distribution, independent adopter trials, and Arm DSP/MVE device behavior have separate acceptance evidence requirements.
- Historical missing document links and repository layout issues remain visible in the audit logs. This run introduced zero new missing local targets.

## Replay

From the repository root with the pinned dependencies and public AutoEq checkout described in the [0.03 replay](../../deployment/20261203-020022-eq-gate-replacement/README.md):

```bash
python -m pip install ./src/python -r benchmarks/competitive/deployment-requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/runners/adoption_gate.py --autoeq ../autoeq --output /tmp/dexted-adoption.json
python dev/tools/validation/portable_start_smoke.py /path/to/dexted_dsp-0.4-py3-none-any.whl
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/runners/deployment_replay.py --autoeq ../autoeq --cmsis ../cmsis-dsp --camilla /path/to/camilladsp --output /tmp/dexted-runtime.json
```
