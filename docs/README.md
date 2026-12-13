# Dexted DSP — documentation hub

[Dexted DSP](../README.md) checks the coefficients you plan to deploy. Start with the [installation guide](guides/USER_GUIDE.md#2-installation-choices) and run the [examples](../examples/README.md) from the repository root.

## 0.7.0 release candidate

| Goal | Instructions | Expected result |
| --- | --- | --- |
| Check a filter | [CLI](reference/cli.md#check-and-replay-a-filter) · [Python](reference/python-api.md) | A certificate you can replay against the original input |
| Approve a scalar Q31 preset | [CLI](reference/cli.md#deploy-scalar-q31-and-check-quality) · [Python](reference/python-api.md#verify-a-q31-candidate-in-python) | A verified header and a separate quality verdict |
| Process audio blocks | [C integration](guides/DSP_INTEGRATION.md#scalar-q31-firmware) · [Stereo example](../examples/cmsis-realtime/cmsis-realtime.md) | Persistent per-channel state and explicit input checks |
| Test without a board | [QEMU and Arm FVP](guides/TESTING.md#scalar-cmsis-dsp-qualification) | Output and state comparisons, plus optional M55 model timing |

Read the [host results](../validation/runs/release/20261213-120939-practical-070/README.md) for preset approval, export latency and measured audio quality. The [Cortex-M comparison](../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) covers stereo blocks and the Q31 Helium mismatch. Physical board timing remains open.

## Find the right document

- [Project overview](project/OVERVIEW.md) · [Install and use](guides/USER_GUIDE.md) · [Test and reproduce](guides/TESTING.md) · [Publish a release](project/RELEASING.md)
- [Benchmark interpretation and archived numbers](benchmarks/BENCHMARKS.md) · [Mathematics](research/MATHEMATICS.md) · [Provenance](research/PROVENANCE.md)
- [Repository and run conventions](../AGENTS.md) · [Repository layout migration](project/REPOSITORY_LAYOUT.md)

## Shared canonical references

- [API reference and C++/Python contract](reference/README.md) · [Scalar CMSIS-DSP contract](reference/cmsis-deployment.md)
- [Formal derivations, proof limitations, OpenAI reference](research/README.md)
- [Architecture, changelog, legal notice and contributing](project/README.md)
- [Benchmark raw evidence and source snapshots](../benchmarks/README.md)
- [Validation logs and immutable historical evidence](../validation/README.md)

### Provenance and verification boundary

The runnable exact biquad/cascade predicates use classical mathematical methods. The external [OpenAI math research](research/openai-math/REFERENCES.md) provides an **assumed** Crouzeix theorem for a separate research note; it is not integrated into the published runtime or its benchmarks. Do not represent tests or mathematical notes as third-party certification.

Reference command: run `python dev/tools/documentation/check_links.py`, `python dev/tools/documentation/check_documentation.py`, and `python -m unittest discover -s dev/tests -v` from the repository root. Benchmark archive hashes are preserved; see the [repository layout migration](project/REPOSITORY_LAYOUT.md) for exact source pins.

## Practical workflows

- [Runnable 5-example performance showcase](../examples/performance-showcase/performance-showcase.md) — clipping, Q15 SNR, noise floor, mask leakage and 48-section export
- [Inspection API, exact gain bounds and proof schema](product/inspection.md)
- [Implementation gates and what remains unverified](product/implementation-status.md)
- [Reproducible hidden-peak demo](../dev/examples/hidden_peak/README.md)
- [Release-gate example](../dev/examples/release_gate/README.md)

## Current-source verification additions

- [Exact rational cosine-domain peak localization](research/proofs/peak-localization.md) — certified `cos(ω)` union, Hz approximation only
- [Designed-SOS pilot protocol and current-code measurements](../benchmarks/suites/PROTOCOL_V2.md) — synthetic pilot, not external validation
- [Standalone installed CMake consumer example](../dev/examples/native_consumer/CMakeLists.txt)

## Auditable DSP design workflows

- [Three-band EQ design → binary32 export → certified SOS proof](product/eq-workflow.md)
- [Reproducible 1,200-case **synthetic** W3C EQ catalog and exact oracle](../benchmarks/suites/EQ_CATALOG_PROTOCOL.md)
- [Mathematics reviewer request and proof obligations](research/review/INDEPENDENT_REVIEW_PACKET.md)

- [0.5.1 scalar release closeout](plan/20261208-scalar-release-closeout/README.md)

## Industrial qualification plan

[Master plan index](plan/README.md) · **[Active 2026-12-08 production DSP engineering plan set](plan/20261208-production-dsp-roadmap/README.md)** (split multi-document specification covering Day-0 fixes, hardware safety, staged Lean 4 verification, WCPG/native performance, tiered validation, and binary release gates). Historical plans: [2026-12-06 9.3+ roadmap](plan/20261206-roadmap-to-93-library/README.md), [2026-12-06 DSP recognition roadmap](plan/20261206-dsp-recognition-roadmap/README.md), [2026-12-03 adoption readiness plan](plan/20261203-adoption-readiness-plan/README.md), and [2026-12-03 mathematics-first research program](plan/20261203-mathematics-first-research-program/README.md).

24-case, 76-hour data plan (archived path `plan/04_DATASET_AND_LONGRUN.md`) · Runnable generation and validation runbook (archived path `plan/10_EXECUTION_RUNBOOK.md`) · Six 30-minute reference processor runs (archived path `plan/evidence/README.md`). Synthetic reference-processor checks do not replace industrial qualification or field-data validation.

## Contributing and security

- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Inactive GitHub workflow examples](../dev/github/README.md)
