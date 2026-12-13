# Security and assurance boundaries

Dexted DSP has no external safety certification. Do not use it as the sole control protecting people or equipment. The [transfer checks](reference/API.md) apply to the specified coefficient model. The [scalar deployment checks](reference/cmsis-deployment.md#arithmetic-and-runtime-contract) also cover defined finite-width arithmetic under a pinned kernel, initial state and input range. Device timing, peripheral behavior and the surrounding signal path require separate validation.

## Inputs and execution

The CLI reads local files and writes optional reports. Arbitrary-precision arithmetic can consume substantial resources. Use a separately resource-limited process for untrusted input and review the [file limits](reference/cli.md#file-limits) and [worker contract](reference/worker.md).

## Proofs and firmware

Proofs are unsigned. Verify them against independently supplied coefficients and thresholds. For fixed-point CMSIS-DSP, keep the policy and reviewed coefficient digest outside the candidate bundle. [Replay the bundle](reference/cli.md#deploy-scalar-q31-and-check-quality), check deployment approval and consume only the verified header bytes. Stop on every nonzero exit, including an inconclusive result.

Native raw pointer APIs require correctly sized caller-owned buffers and explicit handling of negative error codes. Load only trusted native libraries.

## Reporting

Use GitHub private vulnerability reporting when the repository offers it. Keep sensitive reproduction details out of public issues.
