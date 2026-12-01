# Dexted DSP industrial transition master plan

**Document version:** 1.0 / 2026-10-08
**Source baseline:** `main` at `0a2c1c4e87fa868c166953e9527a3ac721fe01c3`
**Status:** This is an implementation, testing and release plan, not a claim that its targets have been met.

## Goal

> Build an offline quality gate for deployed IIR/SOS filter coefficients. Within its specified scope, verify strict full-band gain and stability; block deployment when those claims cannot be decided; and let a third party reproduce the decision and identify the tool version.

The first release adds a mathematical check to existing design and processing tools. It is not a general DSP engine replacing SciPy or python-control, nor a real-time safety-certification product. Every mandatory release gate must pass; a self-assigned average of 9.5 is not a substitute.

## Three independent validation tracks

| Track | Test subject | Intended findings | Does not show |
| --- | --- | --- | --- |
| A. Coefficients and mathematics | Final f32/f64 SOS coefficients, thresholds and certificates | False certification, boundary failures, instability and forged proofs | Safety of every rounded operation on a real CPU |
| B. Long-running signals | Multiple inputs from 30 minutes to 24 hours and the actual processor | State resets, block-boundary artifacts, long-run error and nonfinite values | A proof for all inputs or frequencies |
| C. Operational durability | Worker, queue, files and deployment pipeline | Leaks, timeouts, restarts and bad deployments | Functional-safety certification of the complete product |

Do not replace A with long-file playback, or use A to waive B or C.

## Reading order

| Document | Decisions |
| --- | --- |
| [01 Goals and scope](01_GOALS_AND_SCOPE.md) | Customers, support contract, industrial scope and numeric goals |
| [02 Mathematics and core](02_MATHEMATICS_AND_CORE.md) | Proof obligations, independent oracle, UNKNOWN and resource bounds |
| [03 Architecture and API](03_ARCHITECTURE_AND_API.md) | Deployment gate, certificate, error model and C++ boundary |
| [04 Data and long runs](04_DATASET_AND_LONGRUN.md) | 100,000 coefficient cases, 24 long cases totaling 76 hours, and real data acquisition |
| [05 Test protocol](05_TEST_PROTOCOL_AND_ORACLES.md) | Three test tracks, failure injection, differential checks and leakage prevention |
| [06 Measurement and observability](06_BENCHMARK_AND_OBSERVABILITY.md) | p50/p95/p99, RSS, cost, confidence intervals and chart rules |
| [07 Security, release and operations](07_SECURITY_RELEASE_OPERATIONS.md) | Threat model, supply chain, release approvals and incident response |
| [08 Schedule and work packages](08_ROADMAP_WORKPACKAGES.md) | 24-week baseline, roles, dependencies and backlog |
| [09 Acceptance and adversarial review](09_ACCEPTANCE_AND_ADVERSARIAL_REVIEW.md) | G0–G7 stopping criteria, requirement tracing and review questions |
| [10 Runbook](10_EXECUTION_RUNBOOK.md) | Commands available now versus planned commands |
| [11 Sources and baseline](11_SOURCES_AND_BASELINE.md) | Verified repository state, official sources and missing evidence |

## Machine-readable material

[24 long-run records](manifests/long-signals-v1.json) · [Coefficient corpus plan](manifests/coefficient-corpus-v1.json) · [External source register](manifests/external-sources-v1.json) · [Qualification targets](manifests/qualification-gates-v1.json).

The [streaming toolkit](tooling/longrun.py) does not load whole records into memory. The default `smoke` uses 2 seconds, `pilot` actually generates and processes **six 30-minute records (3 hours)**, and `qualification` describes **24 records (76 hours)**. Processing 76 signal-hours faster than real time does not constitute a 76-hour wall-clock soak.

The tool's reference processor is SciPy. Only executions with `--with-dexted` invoke the installed library, and coefficient certification and floating-point signal processing remain separate claims. Real field recordings and product coefficients have not been acquired; synthesized data is no substitute.

## Status labels

Distinguish `PLANNED` → `IMPLEMENTED` → `EXECUTED` → `EXTERNALLY_REPRODUCED` → `APPROVED`. Record failures, missing data rights and unexecuted checks separately. Major industrial goals are initially `PLANNED`. The tool's executed results have a [separate evidence index](evidence/README.md).

## Core engineering specification

The [core specification](core/README.md) details the proposed file/function changes, mathematical invariants, proof/FFI/resource budgets, 24×8 long-run matrix, 42 tests and 24 work packages. These proposals are not evidence of industrial qualification.

## Mathematics-first continuation

[Follow-up execution plan](MATHEMATICS_FIRST_FOLLOWUP.md) · [Master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md) · [Execution ledger](MATHEMATICS_FIRST_EXECUTION.md).
