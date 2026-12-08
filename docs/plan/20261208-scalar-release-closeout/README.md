# 0.5.1 scalar CMSIS-DSP release closeout

Baseline: `c24756fb264469e5de5a12110b460ed0b5391d4d`. The release scope is the pinned CMSIS-DSP v1.16.2 scalar Q15/Q31 DF1 software contract.

| Gate | Evidence for closure |
| --- | --- |
| Bounds | Approve the independently safe Q31 pole at 255/256 and nearby/repeated cases. Preserve rejection of independently witnessed violations and proof exhaustion. |
| Held-out application cases | Freeze upstream and repository fixture SHA-256s and split by family. Test Q15 and Q31 at the declared input envelope. Publish false approvals, independently safe refusals, missing reference labels, and production undecideds by cohort. Require zero false approvals and every sentinel to pass. |
| Performance | At least 30 complete in-process export-and-reverify trials per approval timing case. p95 thresholds of 0.5 s at 10 stages, 2 s at 32, and 5 s at 48 and 64. Time descriptive peak diagnostics separately. Preserve the 48-stage REW example as an application measurement, with its decision and latency regardless of outcome. |
| Firmware identity | Independently expected represented-coefficient digest, linked pinned scalar kernel objects, toolchain and flag receipts, final ELF identity and successful Cortex-M4/M7/M55 QEMU replay. |
| Release | Run installed Python and C++ checks, exact oracles, rational Lean vectors, upstream host and QEMU checks, and wheel/sdist validation against an identified source revision. Keep local platform results and hosted platform results distinguishable. |
| Documentation | Ship a runnable policy-to-firmware example, semver alignment, upgrade notes and linked evidence. Scope all firmware and Lean claims to checked obligations. |

The release run evaluates stock named presets with fixed ordering and their declared input envelope. Independent oracles can label an input unresolved. A production approval on an unresolved reference is published as such and cannot count as a reference-confirmed approval. Historical Dexted releases retain their own evidence.

## Executed checkpoint

The [release record](../../../validation/runs/release/20261208-085404-cmsis-scalar-051/README.md) pins the tested source commit, package checksums, 35 Linux validation steps, fixture outcomes, timing trials and the linked Cortex-M receipts. The scalar candidate met the declared safety and timing gates. The stock 48-section REW profile remains resource-limited under its tested envelope. The application table retains all unresolved and undecided cases.
