# API references

Start with [input semantics and verification results](API.md). For a firmware integration, use the scalar policy and replay contract below.

| Language / interface | Entry point |
|---|---|
| Python biquads, cascades and deployment | [Python API](python-api.md) · [Q31 walkthrough](python-api.md#verify-a-q31-candidate-in-python) |
| C++20/C ABI and CMake integration | [C++ API](cpp-api.md) |
| Command-line tool, exit codes | [CLI](cli.md) |
| CMSIS Q15/Q31 policy, proof bundle, and migration | [Scalar deployment](cmsis-deployment.md) |
| Certificate fields and trust boundary | [Certificate format](certificate-format.md) |

Run examples from the repository root. The [CLI exit table](cli.md#exit-codes) distinguishes mathematical failures, invalid input and exhausted proof budgets.

## Inspection and bound APIs

[Inspection and peak regions](../product/inspection.md) · [CLI example](cli.md#inspection-and-peak-intervals) · [Mathematical enclosure proof](../research/proofs/peak-enclosure.md)
