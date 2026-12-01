# 09. Release gates, approval evidence, and adversarial review

[Document home](README.md) · [Work packages](08_ROADMAP_WORKPACKAGES.md)

## 1. Gates, not scores

An internal self-assessment of 9.5 is not an industrial acceptance criterion. Block release if mathematical soundness, real data, provenance, external review, or deployment accountability is missing. Change approval status only on the basis of evidence and reviewer records.

`PLANNED`: Criteria exist, but work is not yet implemented. `IMPLEMENTED`: Code or data-preparation tools exist. `EXECUTED`: The designated corpus was tested in the specified environment with the specified source. `EXTERNALLY_REPRODUCED`: A party outside the authoring organization independently ran the work. `APPROVED`: The designated owner approved it after reviewing scope and unresolved issues. Do not count SKIPPED/NOT_RUN/BLOCKED as PASS.

## 2. Release gates G0–G7

| Gate | Required evidence | Mandatory passing conditions | Stop conditions / Approvers |
|---|---|---|---|
| G0 Scope and policy | Support contracts, customer requirements, preregistered metrics and hosts | Freeze IND targets, denominators, scope, and budgets | Unclear scope / PM + Math |
| G1 Core boundaries | M-ID proof obligations, input/proof limits, golden and mutation cases | No unsafe affirmative outcome; UNKNOWN fails closed | Strict inequalities undermined or resources unbounded / Math + Core |
| G2 Synthetic correctness | Results for 100,000 coefficient cases, oracle status for every valid case, proof for consumers | 0 false certifications on resolved cases; required unresolved cases are settled | Missing rows, circular oracle, or false certification / QA + Math |
| G3 Real data | 3,000 exports, 1,000 holdout cases, 3 partners, 20 real long-duration records | Rights, duration, lineage, and independent groups meet requirements | Synthetic data substituted for real data or rights unclear / Data + PM |
| G4 Execution and measurement | 24 records totaling 76h plus real long-duration records, 24h × 3 and 72h × 1 soak tests, 3 hosts | 0 deployment errors; baseline SLO, resource, and state tests pass | Misstated durations, hidden memory costs, or unfavorable cases removed / QA |
| G5 Release and security | Clean wheel/native installs, SBOM and provenance, incident and rollback plans | Support matrix, consumer checks, signing/provenance, and operating procedures in place | Source and deployed binaries differ / Release |
| G6 External acceptance | External correctness reproduction, mathematical and implementation review, 3 shadow projects, 10 users | Resolve P0 findings, meet 9/10 adoption target, and retain permissions | Reviewer lacks independence or customer impact unassessed / External + PM |
| G7 Final approval | Full evidence bundle, residual risks, support and release notes | All required gates APPROVED; 0 open P0 issues | High scores elsewhere are used to offset a critical shortfall / PM + Math + Release |

A PASS for the current documentation or tooling does not imply a full G2/G4 PASS. If only 6 pilot cases out of 24 ran, the remaining 18 are NOT_RUN. Without real field data and external review, G3/G6 are BLOCKED.

## 3. Requirements traceability

| Goal | Work packages | Key tests | Required artifacts |
|---|---|---|---|
| IND-01 | M01/M02/A03/T01/R05 | A-001–A-011 | Oracle/core/verifier case table, proof, external review |
| IND-02 | A01/A04/A05/T06 | A-009/A-012, C-003–C-008 | State-transition and deployment negative-test reports |
| IND-03 | S03/D02/D03 | Lineage and license audit | Real export manifest and holdout hashes |
| IND-04 | D01/T01/B01 | A-008/A-009 | Ordinary-case denominator, margin bins, and UNKNOWN counts |
| IND-05 | B02/B04/M06 | Timing protocol | Raw repetitions, p95/p99 by family, and host |
| IND-06 | M04/A05/B03/T07 | DoS, timeout, and RSS | OS memory and worker termination evidence |
| IND-07 | D04/D05/T03/T04 | B, full stream | Actual frames, input hashes, and engine identity |
| IND-08 | T06/T07 | C-001/C-002 | Monotonic 24h/72h logs and RSS trends |
| IND-09 | T05/B05 | Same inputs across multiple hosts | Independent organization report |
| IND-10 | R01/R02/R03 | Clean consumer environment | Artifact checksums, SBOM, and provenance |
| IND-11 | U01/U02/B06 | External user task | Anonymized observations and 9/10 result |
| IND-12 | R04/G01/G02 | Rollback drill | Incident plan, sign-off, and support policy |

The [qualification manifest](manifests/qualification-gates-v1.json) supplies machine-readable goals, and the [work package manifest](manifests/work-packages-v1.json) supplies dependencies. Keep the documentation audit failing whenever figures in the tables and JSON disagree.

## 4. Adversarial review questions and required evidence

**“Did you achieve 0 false passes by returning UNKNOWN for every input?”** Check UNKNOWN and deployment blocks on the ordinary safe set separately from the correctness table. Reject a soundness figure without a coverage gate.

**“Did you keep only favorable examples from your own generated set?”** Check IDs frozen before the run, independent parent splits, lineage, and completion counts that retain failures and timeouts. Reject counting 30 repeated measurements as 30 independent cases.

**“Could the oracle and library share the same bug?”** Check distinct expansion and root-counting/positivity algorithms, analytically known cases, the import graph, and external mathematical review. Reinvoking the same function does not establish independence.

**“Was the long data actually a repeated short signal?”** Check the sample counter, input hashes, parent trace, generator recipe, and actual decoded frame count. Repetition may be reported as repeat stress, but not counted as a new real continuous recording.

**“Did you equate processing 24 hours of data with running for 24 hours?”** Check separate monotonic wall-clock evidence. A JSON value of 24 for material_hours leaves the soak gate at NOT_RUN.

**“Does the wording imply Dexted proved the precision of actual DSP processing?”** Check whether the proof covers only fixed real coefficients, which engine does the processing, and whether rounding, state overflow, and nonlinearity remain separate.

**“Are memory numbers low because native buffers were not counted?”** Check coverage of traced heap, RSS, baseline, isolated workers, and native instrumentation. Reject a pooled process high-water mark presented as incremental library memory.

**“Was a disadvantageous coefficient representation imposed on the comparator?”** Check SOS-to-polynomial conversion error, units, precision, initial model construction, and grid endpoints. Distinguish a defect in the library from limitations of an arbitrary sampling policy.

**“Even if the certification is correct, is the actual deployed file different?”** Verify the hash chain from export binary through decoded input and proof to final product payload, plus the TOCTOU negative test.

**“Did the average score of 9.5 hide a critical failure?”** Check each gate's P0 findings, unresolved issues, and external-review status. Self-scoring is not industrial approval evidence.

## 5. Defect priority and retesting

P0 includes false certification, a false deployment pass, acceptance of a forged proof, OOM or hangs that disrupt operations, exposure of sensitive data, and release artifact mismatch. Suspend affected deployment approvals immediately, then investigate the cause and impact. P1 covers missing a contracted ordinary-case SLO or UNKNOWN rate, incorrect mathematical rejection, and failures of mandatory compatibility or usability. Customer and planning approval are required to change supported scope.

Do not stop after passing one minimal regression. Document regression coverage for affected proof obligations, dtypes and families, certificate consumers, native builds, benchmark source hashes, and long-duration or operational paths. Do not delete prior failure logs.

## 6. Approval records

Use the [gate sign-off template](templates/gate-signoff.md) to record propositions, scope, source SHA, input hashes, execution status, external reviewer, unmet requirements, and the decision. A template with no date, names, or authorizing roles is not approval. Environment-specific exceptions require an expiration date, customer approval, and an impact statement. Do not allow exceptions for mathematically false certification.
