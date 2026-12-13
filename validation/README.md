# Validation evidence

[0.7.0 fixed Q31 and SIMD](runs/release/20261213-130044-cortex-m-q31-070/README.md) compares three scalar builds and vector input checks, and records the upstream Q31 Helium counterexamples.

[0.7.0 Cortex-M simulation](runs/release/20261213-124000-cortex-m-070/README.md) records scalar firmware replay on QEMU and Corstone-300, including stereo output, state and model timing for two filter lengths.

[0.7.0 host qualification](runs/release/20261213-120939-practical-070/README.md) records deployment coverage, verification latency and host stereo measurements.

[0.5.1 scalar release qualification](runs/release/20261208-085404-cmsis-scalar-051/README.md) records the linked Cortex-M build, family holdout, exact source and package identity, and untrimmed certification timing trials.

[0.5.0 scalar CMSIS-DSP qualification](runs/deployment/20261208-073000-cmsis-scalar-release/README.md) records the 1,000-case synthetic pilot, host kernel replay, and Cortex-M4/M7/M55 QEMU sample and state checks.

[0.07 verified deployment handoff](runs/deployment/20261203-190647-verified-deployment-handoff/README.md) includes distinct-channel execution, header identity checks, expanded exact comparison, and paired process timing.

[0.06 verified headphone EQ rollout](runs/deployment/20261203-081937-verified-headphone-eq/README.md) records the CamillaDSP correction, public Q31/F32/Q15 replays, independent exact comparison, and paired proof-generation performance.

[0.05 standalone release candidate](runs/release/20261203-041718-standalone-candidate/README.md) records wheel and source installation without a checkout, MIT notice inclusion, and proof round trips.

[0.05 v1 proof verifier benchmark](runs/performance/20261203-031959-v1-proof-verifier/README.md) records matched acceptance and certificate bytes, three implementation iterations, and installed release checks.

[0.04 portable proof and adoption run](runs/adoption/20261203-024323-portable-proof/README.md) contains 136 matched judgments, approval profiling, clean installation and DSP replays.

[0.03 EQ deployment-gate replacement](runs/deployment/20261203-020022-eq-gate-replacement/README.md) records the public preset decisions, reference checks, comparative timings, and offline DSP replays.

The [production-readiness run](runs/production/20261203-014618-production-readiness/README.md) records the source baseline, environment, third-party pins, comparison cases, failures, and observed results for the 0.02 change set. The [exact SymPy oracle holdout](oracle/reference_holdout_64.json) remains available for regression checks.

## Legacy benchmark paths and pruned raw logs

Concise run reports (`README.md`), SHA-256 provenance manifests (`manifest.json`), and benchmark comparison fixtures (`decisions.json`, `trials.json`, and `oracle/reference_holdout_64.json`) remain in the active repository tree. Bulky raw execution logs (`.log`) and compressed trial dumps (`.json.gz`) from `0.02` through `0.07` are preserved in Git history at commit `e1f2239` with SHA-256 digests recorded in each run's `manifest.json`. The active [benchmark index](../benchmarks/README.md) lists the available runners and linked historical evidence.
