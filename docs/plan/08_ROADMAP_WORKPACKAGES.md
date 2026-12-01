# 08. Schedule, responsibilities, and detailed work packages

[Document home](README.md) · [Acceptance gates](09_ACCEPTANCE_AND_ADVERSARIAL_REVIEW.md)

## 1. Planning assumptions and resources

This schedule is a **team planning baseline**, not a promise of automatic future work from this conversation or a guaranteed delivery date. D0 is the date on which product scope, staffing, and data access are approved. The schedule covers 24 relative weeks. Delays in obtaining customer data or external reviewers move the affected gates; they do not justify changing their status to passed.

The plan assumes **3.5 FTE in total**: 1.0 for core, 1.0 for mathematics/numerics, 1.0 for QA/data, and 0.5 for release/integration. At 24 weeks × 5 days × 3.5 FTE, gross capacity is 420 person-days. Allowing for meetings, leave, reviews, failed experiments, and unforeseen work, use 70% of that capacity, or 294 person-days, for assignments. This calculation does not guarantee customer response times, data permissions, or the availability of math reviewers. For a one-person project, recalculate both the schedule and the approach to independent review.

Until named owners are confirmed, list roles. Do not name external contributors who have not committed. Requirements approval, mathematical review, and release approval performed solely by the code authors do not count as independent industrial review.

## 2. Phases and exit criteria

| Weeks | Phase | Key deliverables | Exit criterion |
|---|---|---|---|
| W1–2 | Scope, partners, and baseline | S01–03, draft proof obligations, rights requests | G0: Freeze what industrial readiness means, the target contracts, and metrics |
| W3–6 | Core, consumer, and API boundaries | M01–04, A01/A03/A05, initial golden cases and fuzz tests | G1: Mathematical obligations, resource policy, and negative controls |
| W7–12 | Corpus, oracles, and streaming | D01/D02/D04/D06, T01–04, B01–03 | G2: Synthetic-case correctness, preservation of state, and groundwork for long-duration tests |
| W10–14 | Real data and lineage | D03/D05, product adapter, real holdout data | G3: Real data meets count, rights, and duration requirements |
| W13–18 | Measurement, hosts, and operations | B04/B05, T05–07, shadow deployment | G4: Cost, memory, cross-host, long-duration, and soak evidence |
| W17–20 | Release, security, and reproducibility | R01–04, CI tiers, provenance, rollback | G5: Distribution, security, and maintenance/operations checks pass |
| W19–22 | External review and customer acceptance | R05, U02, P01/P02 | G6: External review of correctness and acceptance |
| W23–24 | Defect resolution and release freeze | G01/G02, retesting, approval records | G7: All mandatory gates approved |

Overlapping weeks indicate parallel work. Do not approve dependent gates on the assumption that unfinished inputs will arrive. For example, even if core testing is complete by W12, G3 cannot close without rights to the real coefficients.

## 3. Work packages and verifiable completion criteria

PD is an initial estimate of development and review effort, not the waiting time or total elapsed duration. Refine the breakdown and estimates after D0. Relaxing a target requires separate change approval.

| ID | Priority | Owner role | Work / PD | Dependencies | Deliverable | Definition of done |
|---|---|---|---|---|---|---|
| S01 | P0 | PM/Math | Freeze scope and customer contracts / 3 | None | Approval of supported models and precisions, the industrial-readiness definition, and non-goals | Versions and approvers recorded for document 01 and the goal manifest |
| S02 | P0 | QA | Freeze current evidence and distinctions / 2 | S01 | Hash inventory of current source, benchmark, and CI evidence | Baseline preserves the distinct meanings of the existing 9/25/1200/64 cases |
| S03 | P0 | PM/Data | Recruit partners and secure data rights / 5 | S01 | Data and schedule agreements for 3 real projects | Named contacts and rights to obtain, retain, and reproduce samples |
| M01 | P0 | Math | Build proof-obligation traceability matrix / 5 | S02 | Links among M-01–M-10 propositions, code, and tests | A reviewer other than the author confirms scope and assumptions |
| M02 | P0 | Math | Strengthen the independent oracle / 6 | M01 | Separate polynomial expansion and exact root classifier | No reuse of shipping helpers; agreement on analytically known cases |
| M03 | P0 | Core/QA | Build boundary and legacy golden corpus / 4 | M01 | Regression fixtures for unity, ULP boundaries, instability, and v1/v2 | Old artifacts remain immutable; expected boundary truth is established |
| M04 | P0 | Core | Bound resources and inputs / 6 | M03 | Parser, iterable, and worker budget policy | Process is protected against unbounded iterables, oversized proofs, and timeouts |
| M05 | P1 | Math/Core | Provide exact rejection witnesses / 7 | M02, M03 | Dyadic gain witness and section-stability reason | Independently verify whenever possible; otherwise report a clear reason |
| M06 | P1 | Core | Optimize validated fast paths / 8 | M02, M04 | Scale reduction, caching, and separation of predicates from bounds | Every affirmative fast-path result passes the same verifier and oracle |
| A01 | P0 | Core | Define public status and error contract / 5 | S01, M03 | Verdict, reason, execution, and unknown status model | Existing exit codes preserved; truthiness cannot be used to signal pass |
| A02 | P0 | Integration | Build real export adapter / 6 | A01, S03 | Deployment-bit, precision, and normalization lineage | Recertify after transformation and rehash the product payload |
| A03 | P0 | Core | Enforce certificate consumer boundaries / 7 | M04, A01 | Schema validation, integer/cover caps, and mismatch checks | Reject every mandatory tampering negative control |
| A04 | P0 | Integration | Implement atomic deployment gate / 6 | A02, A03 | Artifact freeze, atomic output, and rejection of stale proofs | 0 false deployment passes under TOCTOU, process kill, or disk exhaustion |
| A05 | P0 | Core | Implement isolation, cancellation, and batch execution / 6 | M04, A01 | Bounded worker, job ID, and partial results | Subsequent jobs run normally after interruption; prior failures are retained |
| A06 | P1 | Native | Stabilize the native contract / 8 | A01, M03 | ABI, error, threading, and allocation table | 0 exceptions cross the C boundary; f32 verdicts match Python |
| D01 | P0 | Data/Math | Generate 100,000-case coefficient corpus / 7 | M02, S02 | Quotas for 5 strata, seeds, and raw hex values | Keep invalid and unknown denominators separate; preserve every ID |
| D02 | P0 | Data | Manage lineage and holdout / 4 | S03, D01 | Product/session group split and deduplication | 0 leakage of variants of the same parent across splits |
| D03 | P0 | Data/PM | Obtain 3,000 real coefficient cases / 10 | S03, D02 | Rights-approved immutable exports | Actual data from 3 partners and 1,000 holdout cases; shortfalls mean BLOCKED |
| D04 | P0 | QA/Data | Strengthen the 24-record long-duration corpus / 5 | S01 | 76h manifest, peak dwell, and event schedule | No short loops; verify frame counts, hashes, and seeds |
| D05 | P0 | Data | Obtain 20 real long-duration records / 8 | S03, D02 | Distinguish continuous from derived records and document source rights | Verify individual minimum durations, source lineage, and privacy |
| D06 | P0 | QA | Preserve lasting input and result evidence / 4 | D01, D04 | Content-addressed storage and retention | Another host can verify the same raw input |
| T01 | P0 | QA/Math | Cross-check core and oracle at scale / 7 | D01, M02, A03 | Resolved/unresolved status and proof for the full corpus | 0 unsafe certifications; 0 incomplete rows removed |
| T02 | P0 | QA | Run consumer/parser mutation and fuzz tests / 6 | A03, M04 | Attack fixtures and nightly fuzz report | All deliberate forgeries detected; process protected at crash/OOM boundaries |
| T03 | P0 | QA/Integration | Build a streaming adapter for a real engine / 7 | A02, D04 | float32/f64 and block-state comparisons | Detect state reset, shared channel state, and missing-frame negative controls |
| T04 | P0 | QA/Math | Test resonance, tails, and high-precision windows / 7 | T03, M02 | High-Q dwell, initial state, and tail bounds | Adequate settling analysis without misrepresenting pointwise peaks |
| T05 | P0 | QA/Native | Run differential validation across OSes and compilers / 5 | A06, T01 | Installation and native reports for 3 host families | Identical correctness on supported combinations; identify unsupported ones |
| T06 | P0 | QA/Integration | Inject failure, recovery, and TOCTOU conditions / 6 | A04, A05 | Evidence for C-003–C-008 | 0 paths that pass an incomplete artifact |
| T07 | P0 | QA/Release | Run 24h and 72h wall-clock soak tests / 8 | T03, T06 | Actual monotonic durations and RSS trends | Keep separate from virtual material duration and resolve interruption causes |
| B01 | P0 | QA | Eliminate status loss in benchmarks / 4 | A01, A05 | Per-case JSONL results with UNKNOWN preserved | No assertion abort that leaves only successful rows |
| B02 | P0 | Math/QA | Compare SciPy and control fairly / 6 | B01, D01 | SOS representation, units, and adaptive baseline | Declare precision, grid, and conversion cost; compare conditioning |
| B03 | P0 | QA | Measure isolated RSS and native memory / 5 | A05, B01 | Separate heap, RSS, retained memory, and native allocations | 0 high-water marks misattributed from another method |
| B04 | P0 | QA | Add hierarchical statistics and raw evidence audit / 4 | B02, B03 | Paired deltas, family quantiles, and cluster confidence intervals | Never count repeated measurements as independent cases |
| B05 | P0 | External/QA | Reproduce correctness on external hardware / 6 | D06, T05, B04 | External organization reproduces verdicts with the same source and inputs | Do not call another CI runner controlled by the author an external audit |
| B06 | P1 | UX/QA | Build evidence-based README and visualizations / 4 | B04 | Charts showing cost and unknowns, readable on mobile | Charts regenerate identically from raw data; blind comprehension, not layout alone, passes |
| R01 | P0 | Release | Validate clean installation and consumers / 6 | A03, A06 | Wheel/sdist/native install and license metadata | Examples run without source paths; no data payload included |
| R02 | P0 | Release | Establish supply-chain provenance and SBOM / 5 | R01 | Pinned build, hashes, attestations, and SBOM | Verify source-to-binary lineage without overstating assurance levels |
| R03 | P0 | QA/Release | Define CI lanes and retention / 4 | T02, B01, R01 | PR/nightly/weekly/release lanes and artifact policy | Skipped slow tests do not count as full passes |
| R04 | P0 | PM/Release | Define incident response, rollback, and support contracts / 3 | S01, A04 | Incident playbook and affected-version tracking | Rehearse rollback using a simulated false-certification incident |
| R05 | P0 | External/Math | Obtain external mathematical and implementation review / 8 | M01, M02, T01 | Independent review scope, findings, fixes, and signature | Review propositions and implementation obligations, not just test results |
| U01 | P1 | UX/Integration | Write installation, diagnostic, and product guides / 4 | A02, A04 | Real-coefficient explanations, UNKNOWN, units, and examples | Users can diagnose why their own coefficients fail |
| U02 | P0 | UX/PM | Test with 10 external users / 5 | U01, B06 | Observations, success rates, and blocked steps | 9/10 within 15 minutes; reassess with new participants after failure |
| P01 | P0 | Partner/QA | Run shadow deployment for 3 projects / 8 | D03, D05, A04, T06 | Run alongside the existing gate and collect actual defects and costs | No automatic impact on deployment without customer approval |
| P02 | P0 | Partner/PM | Evaluate canary rollout and adoption readiness / 5 | P01, T07 | Results for false blocks, triage, and rollback | Customer owner approves scope, cost, and reproducibility |
| G01 | P0 | QA | Audit requirements and evidence bundle / 4 | B05, R02, R05, P02, U02 | IND/M/A/B/C IDs → artifact trace | Flag every unrun, unmet, and externally blocked item |
| G02 | P0 | PM/Math/Release | Approve final G7 release / 3 | G01, R03, R04 | Sign-off for every mandatory gate and release notes | Owner approves; no averaging away critical gaps |

Initial assigned work totals **252 PD**. Quantify the difference from the 294 PD of effective capacity. Record new work in the change log instead of hiding it by removing existing work. These figures are for initial capacity planning, not performance measurement.

## 4. Critical paths and reprioritization

The technical critical path is `S02→M01→M02/M03→A03→T01→R05→G01`. The field critical path is `S03→D02→D03/D05→P01→P02→G01`. If either is blocked, G7 waits. Recruit external experts and data partners before the final month.

If a performance objective is missed, prioritize the mathematically verified optimization M06, but do not skip A03 or false-certification tests. Keep native serialization, SOS peak-frequency localization, and fixed-point support off the first product's critical path. Repeated cosmetic README updates do not advance a core gate.

## 5. Completion checklist for every work package

Each package must specify the problem, supported scope, changed code and documentation, test IDs, raw evidence paths, performance impact, known limitations, a reviewer other than the author, rollback implications, and related goal IDs. Commit counts and lines of code do not establish completion.

Data work must record source rights, hashes, lineage, and counts. Test work must retain failures, UNKNOWN, and NOT_RUN. External review work requires the actual reviewer, review scope, findings, and resolution status. Even if a tool exists, do not mark the work EXECUTED until it has run on the required corpus.

## 6. Weekly operations and change management

Check signals for each gate weekly: new false certifications, unresolved oracle cases, UNKNOWN rates, open P0 issues, real data counts and duration, leaks and timeouts, missing rights, and external-review scheduling. Describe schedule risks using quantities and dependencies.

A change request must document the rationale, before-and-after criteria, customer approval, affected existing evidence, and the required retest scope. Do not remove a family or change precision simply because results are unfavorable while retaining the same protocol version. Increment both plan and results versions.

## 7. Candidates for later releases, not the first product

**v1.1 candidates:** native proof serialization, full SOS peak localization, stronger batch APIs, and additional OEM adapters. **Research candidates:** certified Hz transformation, runtime roundoff/overflow bounds, time-varying and MIMO models, and new OpenAI/math-based certification. Each candidate enters the roadmap only after defining a separate proposition, demonstrating customer value, and passing independent evaluation.
