# Core engineering specification

**Version:** 1.0 · **Dated:** 2026-10-08 · **Source baseline:** `9f6df34d45f418995dedf18e3b328524dd18ec6b`
**Status at specification:** SPECIFIED / IMPLEMENTATION_NOT_STARTED. This is a design and verification specification, not evidence of the new APIs, performance targets or 76-hour core integration test.

[Industrial master plan](../README.md) · [Prior mathematical plan](../02_MATHEMATICS_AND_CORE.md)

## Purpose

Identify the exact files and functions, invariants and counterexamples for each change. The correctness contract remains limited to fixed real-coefficient LTI models; longer input records do not broaden the theorem's domain.

The required industrial v1.0 path is bounded input → exact decision → independent proof consumer → resource isolation → coefficient binding → integration with the actual processor. Full SOS peak localization and native proof serialization are follow-up features; device arithmetic error remains separate research. Earlier suggestions are not all P0.

## Design chapters

| Document | Implementation decisions |
|---|---|
| [01 Baseline and decisions](01_BASELINE_AND_DECISIONS.md) | Existing functions, gaps, required versus follow-up work and fixed contracts |
| [02 Algorithms and invariants](02_ALGORITHMS_AND_INVARIANTS.md) | Jury, integer gap, Bernstein, strict equality, gain bounds and proof obligations |
| [03 Python implementation](03_PYTHON_IMPLEMENTATION.md) | Function I/O, bounded iteration, cancellation, immutable inputs and pseudocode |
| [04 Certificates and verifier](04_CERTIFICATES_AND_VERIFIER.md) | Wire format, parser limits, witnesses, legacy adapters and decision table |
| [05 Native and FFI](05_NATIVE_AND_FFI.md) | ABI, ownership, lengths, exceptions, threads, precision and UNKNOWN handling |
| [06 Resources and performance](06_RESOURCES_AND_PERFORMANCE.md) | SLO by section count and precision, end-to-end budgets, RSS and equivalent-contract comparison |
| [07 Long-run core integration](07_LONGRUN_CORE_INTEGRATION.md) | 24 records, 76 hours, at least 8 filters, 192 record/filter runs and negative controls |
| [08 Test matrix and oracles](08_TEST_MATRIX_AND_ORACLES.md) | Case IDs, exact expected statuses, sign, repeated roots, tampering and fault injection |
| [09 Work packages and gates](09_WORK_PACKAGES_AND_GATES.md) | 24 subtasks, prerequisites and avoidance of double counting against the 45 parent work packages |
| [10 Extensions and roundoff](10_EXTENSIONS_AND_ROUNDOFF.md) | SOS stationary roots, ties, directed Hz intervals and rounding/state model |
| [11 Runbook, review and sources](11_RUNBOOK_REVIEW_AND_SOURCES.md) | Runnable versus proposed commands, external evidence and adversarial review |

## Machine-readable contracts

[Requirements](contracts/requirements.json) links requirements, tests and work. [Budgets](contracts/budgets.json) records planned budgets. [Long-run matrix](contracts/longrun-matrix.json) combines the 24 records with the filter matrix. [Analytic cases](contracts/analytic-cases.json) are small exact-coefficient examples, not industrial data.

The audit fails on missing IDs, dependency cycles, conflicting parent targets, unsupported completion claims and missing manifests. An audit pass is not industrial qualification.

## Start and finish criteria

Freeze the baseline commit, policy budgets, golden certificates, independent oracle and before-change performance. Every implementation PR starts with requirement IDs and failing tests. Never reuse an existing ID with a new meaning.

Record `SPECIFIED → IMPLEMENTED → TESTED → EXTERNALLY_REVIEWED → APPROVED`. Relaxing correctness to avoid UNKNOWN, silently redesigning a filter, or treating plausible SciPy output as CERTIFIED invalidates the release gates.
