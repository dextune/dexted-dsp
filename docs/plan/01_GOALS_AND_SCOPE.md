# 01. Industrial qualification goals, customers, and scope

[Plan home](README.md) · [Sources and current evidence](11_SOURCES_AND_BASELINE.md)

## 1. What industrial use means

Passing one long audio file does not establish industrial readiness. It requires a defined input contract, a stable API, evidence based on actual customer coefficients, bounded resource use, reproducible releases, and responsibility for addressing defects. The target is **offline quality verification for non-safety-critical applications**. Functional safety qualification for medicine, automotive systems, aviation, or power generation requires a separate project.

### Initial customers and integration points

| Priority | User and workflow | Dexted integration point | How to assess adoption value |
|---|---|---|---|
| P0 | Audio plug-in and EQ developers | Certify final SOS coefficients when saving presets, exporting, or building | Track blocked gain violations and manual review time |
| P0 | Embedded audio and instrumentation DSP teams | Approve the coefficient blob that will ship in firmware | Confirm bitwise agreement with deployed coefficients and trace each decision |
| P1 | Industrial sensing and instrumentation filter teams | Verify calibration and filter settings before deployment | Distinguish long-running signal-processing issues from theoretical specification violations |
| Out of scope | General MIMO closed-loop safety and adaptive filters | Exclude from automatic approval in the first product | Do not claim support without a separate model and verification contract |

The initial adoption gate requires actual use by three customer projects. Their owners must understand how to handle rejection and UNKNOWN, and be able to check the deployed coefficient hash. Three in-house demo repositories do not count as three independent customers.

## 2. v1.0 support contract

### MUST: required for the first industrial release

Check a strict full-band gain limit and strict Schur stability of every SOS denominator for fixed-coefficient, discrete-time SISO IIR filters with real coefficients and normalized `a0=1`. Certify the final representation supplied by the user. Normalize, convert precision, or reorder sections explicitly before certification and bind the result again.

Apply the initial industrial performance SLO to filters with 1–16 SOS. Retain existing support for 17–32 SOS, but label high-order and boundary cases as extended or experimental. Accepting an input is not a guarantee of performance or a conclusive decision. Do not weaken correctness to fit a resource limit; return UNKNOWN when resources run out.

Python certificate generation, verification, reporting, and CLI are the reference implementation for the first official product. Declare formal support for the C++ f32 predicate only after it passes its separate support matrix and error/memory review. Native certificate generation is not a prerequisite for the first release. Binding the coefficients verified by Python to the coefficients executed by native code is mandatory.

### SHOULD: needed for practical adoption

Provide documented batch processing, per-job resource limits, cancellation and timeouts, failure reasons, audit logs, reproduction tools, clean-environment installation, a long-term support policy, and a certificate compatibility matrix. Show an integration that does not run arbitrary-precision certification in a real-time audio callback.

### LATER: extend only after testing separate hypotheses

Possible extensions include locating the whole-SOS peak with a rigorous frequency interval in Hz; proving runtime roundoff and state-overflow bounds; fixed-point support; automatic correction; adaptive, time-varying, and MIMO filters; GPU support; and runtime integration of new OpenAI mathematics results. Not all of these are prerequisites for an offline verification release.

## 3. Quantitative goals and ownership

**These are proposed requirements, not measured results. Freeze them after confirming customer requirements and reference hardware at G0.**

| ID | Goal | Measurement and acceptance | Failure response / owner |
|---|---|---|---|
| IND-01 | No false certification reaches deployment | Zero CERTIFIED cases that the oracle labels FAIL | A single case blocks release / mathematics owner |
| IND-02 | No inconclusive results pass deployment | Zero deployment approvals for UNKNOWN, timeout, or invalid input | Repair policy and integration tests / core and QA |
| IND-03 | Representative field data | 3,000 authorized product coefficient sets from ≥3 independent projects; fixed holdout ≥1,000 | Field-data gate remains open / data owner |
| IND-04 | Practical decisions for routine filters | UNKNOWN ≤0.1% on a predefined nonboundary set of ordinary 1–16 SOS filters | Improve the budget or algorithm; do not change the set after seeing results |
| IND-05 | Acceptable offline latency | Certification plus verification: 1 biquad p95 ≤5 ms; 8 SOS p95 ≤250 ms and p99 ≤1 s | Remeasure on the reference host and disclose misses |
| IND-06 | Bounded resources | Default core-worker RSS limit 256 MiB, job limit 5 s, and zero native failures escaping the worker | Fail closed on unbounded waits or OOM |
| IND-07 | Long-duration data | 24 synthetic records spanning 76 record-hours plus ≥20 field records of ≥30 minutes each | Insufficient length, uniqueness, or provenance means incomplete, not silently excluded |
| IND-08 | Operational durability | Three 24-hour worker soak runs and one 72-hour preapproval soak; no unexplained sustained RSS growth | Investigate leaks and rerun / release and QA |
| IND-09 | Third-party reproduction | Decision correctness reproduced on ≥3 hardware classes and by ≥1 external organization | Assess agreement on decisions and inputs, not matching timings |
| IND-10 | Release supply chain | Trace version, source, wheel, and native build; require SBOM, provenance, and every clean install to pass | Block release / release owner |
| IND-11 | Ease of adoption | ≥9 of 10 external developers check their own coefficients and diagnose a failure in 15 minutes | Improve docs, diagnostics, and examples; retest with new users |
| IND-12 | Operational responsibility | Approve owner, security contact, defect priorities, rollback runbook, and support scope | Do not label the release official |

Never advertise IND-05 or IND-06 without the input scope. Define nonboundary cases **before execution**, using margins for gain and stability returned by an independent oracle. If a goal is missed, narrow the supported scope or delay release rather than compromising correctness.

## 4. End-user workflow

`Design → quantize to deployment precision → extract exact coefficients → certify and independently verify → retain evidence → recheck coefficient hash just before deployment → deploy to the original DSP engine`.

A success response identifies the coefficients, gain limit, sample-rate metadata, tool version, and proof scope. A failure distinguishes gain violation, instability, invalid input, and an inconclusive result. Show both the benefit of avoiding false PASS decisions and the costs in latency, memory, and maintenance.

## 5. Separate business and engineering outcomes

Correctness comes from the confusion matrix against an oracle and the certificate recheck rate. Practicality comes from the UNKNOWN rate and end-to-end latency. Adoption value comes from defects caught during customer deployment, added review cost, and time spent diagnosing issues. Raising the unconditional PASS rate is not a goal.

Repairing or redesigning a filter is a separate feature. A rejected certificate does not automatically change audio. These studies do not prove better sound, prevention of hardware damage, or universally higher speed.

## 6. Release decisions

High scores elsewhere cannot offset a failed mandatory gate. Separate the code author from the final correctness approver. Mark a gate BLOCKED if the required external reviewer, customer data, or release authority is missing. Internal AI review can surface defects early but does not replace an external sign-off.
