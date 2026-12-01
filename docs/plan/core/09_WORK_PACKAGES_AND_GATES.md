# 09. Implementation sequence, function-level work, and parent-plan traceability

[Core specification home](README.md) · [Parent plan: 45 work packages](../08_ROADMAP_WORKPACKAGES.md) · [Machine-readable work breakdown](contracts/requirements.json)

## 1. Work definitions and estimation

CW packages **decompose** the existing master work breakdown; they are not 24 additional projects. Do not add parent person-days (PD) to the CW estimates. Do not assume the 24-week, 252-PD baseline can be extended automatically or is still feasible. In CW-21, reapprove capacity against the code audit, external dependencies, and actual estimates. This chapter fixes entry criteria, deliverables, and completion criteria without inventing precise estimates for individual functions.

Assignments are roles, not evidence that an external reviewer is already available. Mathematical changes require sign-off from someone other than the author. A P0 false-certification defect cannot be offset by scores elsewhere.

## 2. Work breakdown: 24 packages

| ID and priority | Scope and deliverable | CW prerequisites | Parent WBS | Completion criteria |
|---|---|---|---|---|
| CW-01 P0 | Inventory current source, legacy golden cases, and oracle baseline | None | S02,M03 | Freeze hashes, states, and execution boundaries; CT-18 |
| CW-02 P0 | Bounded input adapter and owning artifact | 01 | M04,A02 | All CT-01–04 pass |
| CW-03 P0 | Biquad witness contract and invariants | 01 | M01,M03 | Strict quadratic and Jury tests CT-05–07 |
| CW-04 P0 | SOS prepared polynomial and budget-aware subdivision | 02,03 | M04,M05 | CT-08–13; policy for zero and tangency unknown |
| CW-05 P0 | Typed results; separate reasons and execution status | 01 | A01,B01 | Enum truth table; reject misuse as bool |
| CW-06 P0 | Process supervisor and resource enforcement | 02,05 | A05,M04 | Parent recovery after a blocked next, OOM, or cancellation; CT-12/32 |
| CW-07 P0 | Hardened parser and independent consumer | 02,04,06 | A03,M02 | CT-15–19; independent of producer helpers |
| CW-08 P0 | Envelope writer, legacy readers, and golden cases | 03,07 | A03,R01 | Schema migration and binding to bits and caller |
| CW-09 P0 | Decision-only facade; separate optional bounds | 04,05,07 | A01,M06 | CT-14/20; separate measurement boundary for verified decision |
| CW-10 P1 | Positive scaling and cache optimization; benchmark | 09 | M06,B04 | Correctness first; compare p95, p99, RSS, and coverage |
| CW-11 P0 | Native ABI, bounded FFI, and errors | 02,05 | A06,T05 | CT-24–26; never treat -3 as true |
| CW-12 P0 | Fixture inventory and actual CoreAdapter | 07,08,11 | D01,D04,T01 | At least 8 valid filters and 4 controls; trace actual source calls |
| CW-13 P0 | Independent RuntimeAdapter and state snapshots | 12 | T03,A02 | CT-27/28; approved tolerances |
| CW-14 P0 | Scheduled case ledger and atomic partial evidence | 05,06 | B01,D06 | CT-32; retain not_run cases after fail-fast |
| CW-15 P0 | 24×8 long-run matrix and dwell/tail tests | 12,13,14 | D04,T03,T04 | CT-29/31; all 192 slots and an independent lane |
| CW-16 P0 | Mutation detector, TOCTOU, and deployment gate | 07,08,14 | A04,T02,T06 | CT-21/22/30; actual failure injection |
| CW-17 P0 | All-case oracle ledger and cohort/holdout audit | 04,07,14 | M02,T01,D02 | CT-36; distinguish unknown and unresolved; no leakage |
| CW-18 P0 | Isolated timings and RSS, censoring, and paired statistics | 09,11,14,17 | B02,B03,B04 | CT-33; two real comparators and all unfavorable results |
| CW-19 P0 | Differential checks across 3 hosts and 24h/72h soak | 11,15,16,18 | T05,T07,B05 | CT-34; disclose supported and unsupported enforcement |
| CW-20 P0 | Clean package, CI tiers, and rollback evidence | 08,16,17 | R01,R03,R04 | CT-35; full legacy and new facade regression |
| CW-21 P0 | Requirement and evidence audit, external math review, capacity reapproval | 17,18,19,20 | G01,R05,G02 | All required CR evidence and reviewers; otherwise BLOCKED |
| CW-22 Follow-up | SOS stationary-point isolation, ties, optional Hz | 04,07,17 | M05,M06 (extension) | CT-37/38/42; separate scope approval |
| CW-23 Follow-up | Native proof serialization and consumer cross-check | 08,11 | A06 (extension) | CT-39/40; leave existing ABI unchanged |
| CW-24 Research | Runtime interval, roundoff, and state-safety claims | 13,17 | M01,T04 (research) | CT-41; limited model and independent mathematical approval |

CW-12 depends on a partner providing real data, and CW-21 depends on external experts under R05. The CW dependency graph alone does not supply either. If the parent S03/D03/D05/P01/P02/G3/G6 requirements remain open, the industrial release stays blocked even if the CW packages are complete.

## 3. Recommended commit and PR sequence

First: CW-01–03 (failing fixtures, then adapter, then sign specification). Second: CW-04–08 (budgets, results, worker, parser, and versions). Third: CW-09/11/14/17 (facade, native, ledger, and oracle). Fourth: CW-12/13/15/16 (long runs with multiple filters and actual core calls, plus deployment attacks). Fifth: CW-18–21 (cost, equipment, endurance, and release review). Work on CW-10 in parallel once correctness foundations are in place, but never at the expense of fixing false certifications.

List `(CR,INV,CT,CW)` in each code PR. Include changed files and signatures, legacy impact, before-and-after raw evidence, and a rollback plan. Do not merge a PR that changes code, oracle, and acceptance thresholds together without separate approval. One commit's success does not automatically carry over to the next.

## 4. Core approval gates

**CG0 Contract freeze:** Approve baseline, ordinary cohort, worker limits, proposed signatures and schema, and gate authority. Identify goals as proposed requirements.

**CG1 Correctness and boundaries:** Execute every applicable mandatory core test among CT-01–26, trace all INVs, show zero legacy mismatches and zero false certifications, and fail closed with typed outcomes.

**CG2 Integration validation:** Trace calls to the actual installed core, complete the 192-slot schedule, validate input hashes, exercise the independent runtime, and detect negative controls. Missing actual filters or tolerances mean NOT_READY.

**CG3 Costs and recovery:** Establish SLOs by section count and precision, complete the ledger and censoring records, measure RSS, run on 3 hosts, and complete actual wall-clock soaks. Disclose hardware differences and unsupported combinations.

**CG4 External review and release:** Require external review, customer coefficients and real long records, parent G0–G7 evidence, approvers, a support contract, and rollback. Plans, test counts, and average scores are not substitutes.

CG gates are detailed core checklists for the parent G gates. The separate names do not reduce the 12 existing industrial targets.
