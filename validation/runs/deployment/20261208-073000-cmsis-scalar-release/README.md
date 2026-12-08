# Dexted DSP 0.5.0 scalar deployment checkpoint

The code and receipts in this checkpoint are reviewed together. The audited starting revision was `2bddd6f3164a226994d5a6229536b5e4e2550e97`. This checkpoint qualifies the two pinned scalar DF1 profiles for software deployment verification and functional regression. The corpus and QEMU receipts identify the checked work. Physical board qualification, optimized DSP/MVE profiles, hard real-time behavior, and 1.0.0 gates remain separate.

- [Frozen synthetic corpus](corpus.json): 1,000 unique cases, 125 per format/cohort, with independent exact analytical or integer-reference outcomes.
- [QEMU replay](regression.json): Cortex-M4, Cortex-M7, Cortex-M55, Arm bare-metal GCC 14.2.1, QEMU 10.0.13, scalar CMSIS-DSP v1.16.2. Nine fixtures per target, 127 input samples per fixture, six block sizes, state comparison after every block, zero-state resets, and out-of-policy input refusal.
- [Host upstream C replay](host.json): official kernel build and five-format fixture replay. Transfer-only noise runs keep their historical analytical scope.

Reproduction commands and source pins are in the [testing guide](../../../../docs/guides/TESTING.md). The [deployment contract](../../../../docs/reference/cmsis-deployment.md) specifies the exact assumptions for each approval.
