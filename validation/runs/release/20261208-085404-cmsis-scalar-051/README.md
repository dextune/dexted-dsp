# Dexted DSP 0.5.1 scalar release qualification

Tested source commit `561c424e78644b3e73edafe45b430d75162165e9` and Git tree `f0124703c4fff40ccac77791de458ba367452076`. The run completed on `Linux-6.18.64-x86_64-with-glibc2.41`. Python discovery reported 394 cases with 3 environment-dependent skips. The native CTest suites, installed CMake consumer, SymPy holdouts, pinned rational Lean checks, upstream host kernel replay, and isolated wheel and sdist checks passed.

## Frozen preset and synthetic evaluation

87 cases were run, including 78 family-held-out cases. Reference states for the holdout are 46 safe, 12 unsafe, and 20 unresolved. Production outcomes are 51 approved, 12 blocked, and 15 undecided. The independent reference cases include 0 observed false approvals. The repeated-pole review regression and all required safe sentinels were approved.

| Application holdout | Approved | Blocked | Undecided | Reference unresolved |
| --- | ---: | ---: | ---: | ---: |
| Q15 (11) | 0 | 4 | 7 | 7 |
| Q31 (11) | 3 | 0 | 8 | 11 |

An approval on an unresolved independent reference is reported separately in the raw data. The application input caps, frequency limits, and input SHA-256s appear per case.

## Fixed-order certification timings

| Stages | Q15 p95 (s) | Q31 p95 (s) | Limit (s) |
| ---: | ---: | ---: | ---: |
| 10 | 0.010 | 0.011 | 0.5 |
| 32 | 0.031 | 0.028 | 2.0 |
| 48 | 0.044 | 0.047 | 5.0 |
| 64 | 0.066 | 0.054 | 5.0 |

The timing paths use mild fixed-order cascades and include export and detached replay. Preparation, cold process starts, and descriptive scans have separate costs. The stock 48-section REW Q31 predeclared case returned `resource_limited` in 4.51 s in a single observation. The proof budget outcome withholds deployment approval.

## Firmware and distributions

Cortex-M4, M7, and M55 passed upstream scalar QEMU replay, including the externally pinned example header. Each build checked samples and states against its integer reference at every block partition and recorded the linked objects and final ELF. Replaying the retained build commands reproduced all three ELF hashes in fresh directories. Results cover functional emulation.

- [Raw qualification and all timing trials](qualification.json)
- [Firmware and linked-kernel build evidence](firmware.json)
- [Linux release checks and archive digests](release-run.json)
- [Reproduction and acceptance rules](../../../../docs/plan/20261208-scalar-release-closeout/README.md)
- [Separate REW descriptive diagnostics measurement](room-eq-diagnostics.json)
