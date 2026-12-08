# Dexted DSP — Engineering Plans Index

This directory is the canonical home for Dexted DSP engineering roadmaps, qualification plans, and dated historical planning snapshots.

Return to: [Documentation Hub](../README.md) · [Repository Rules](../../AGENTS.md)

## Directory Convention (`YYYYMMDD-<title>/`)

Every plan stored under `docs/plan/` **must** live inside its own dated subdirectory named `YYYYMMDD-<title>/` (lowercase kebab-case slug, matching `^[0-9]{8}-[a-z0-9]+(?:-[a-z0-9]+)*$`) with a `README.md` entrypoint. Large plans must be split into focused, numbered documents indexed from the folder's `README.md`.

- **No loose planning files** belong at the root of `docs/plan/` other than this `README.md` index.
- **Canonical language:** English only (checked by [check_documentation.py](../../dev/tools/documentation/check_documentation.py)).
- **Immutability of history:** Do not overwrite or rewrite evidence in historical plan folders when starting a new planning wave; create a new `YYYYMMDD-<title>/` folder and link backward for provenance.

## Active Plan Set

| Folder | Date | Scope | Status | Entrypoint |
| --- | --- | --- | --- | --- |
| `20261208-production-dsp-roadmap/` | 2026-12-08 | Multi-document `0.4.0` -> `1.0.0` production DSP engineering plan (Day-0 fixes, CMSIS-DSP hardware safety, staged Lean 4 formal verification, WCPG/native performance, tiered validation, release gates). | **Active (proposed, not executed)** | [README.md](20261208-production-dsp-roadmap/README.md) |

| `20261208-scalar-release-closeout/` | 2026-12-08 | `0.5.1` scalar release readiness and verified firmware identity | Active release closeout | [README.md](20261208-scalar-release-closeout/README.md) |

## Historical Plans Archive

| Folder | Date | Scope | Status | Entrypoint |
| --- | --- | --- | --- | --- |
| `20261206-roadmap-to-93-library/` | 2026-12-06 | `0.2.0` -> `0.3.0` engineering roadmap (`mask/v1`, `DiagnosticWitness`, stage scaling, C++20 `partitioned.hpp`/`peak.hpp`, 584-filter SymPy audit). | Completed historical milestone (`0.3.0`) | [README.md](20261206-roadmap-to-93-library/README.md) |
| `20261206-dsp-recognition-roadmap/` | 2026-12-06 | `0.2.0` modernization snapshot (SemVer, zero-dependency C++20 `BigInt`, CMSIS DF2T, REW) and external adoption goals. | Historical record | [README.md](20261206-dsp-recognition-roadmap/README.md) |
| `20261203-adoption-readiness-plan/` | 2026-12-03 | First-use friction audit, portable proof handoff (`0.03` -> `0.04`), and CLI/10-section p95 latency budgets. | Historical record (complementary UX/latency reference) | [README.md](20261203-adoption-readiness-plan/README.md) |
| `20261203-mathematics-first-research-program/` | 2026-12-03 | Checkpoint `0.07` research program and machine-readable ledger (`MATHEMATICS_FIRST_RESEARCH_PROGRAM.json`). | Historical record (evidence ledger preserved) | [README.md](20261203-mathematics-first-research-program/README.md) |
