# Dexted DSP 9.5+ Master Plan

**Mathematics-first DSP verification engine**
Dated: 2026-11-29 | Status: PLANNED | Scope: v1.0 and the mathematical research track

> The goal is not to duplicate existing DSP tools. Develop the adopted mathematical principles into algorithms suited to DSP structures, then demonstrate advantages in rigor, computational efficiency, verification cost and numerical stability.

This document supplements the [industrial transition plan](README.md) and [core implementation specification](core/README.md). It preserves IND/CR/CT/CW requirements and release gates and defines priorities and additional acceptance criteria for mathematical competitiveness and performance research. New targets, schedules, data volumes and scores are **plans**, not measurements or achieved results.

## 1. Goals and baseline

Dexted is a high-performance mathematical verification engine for represented DSP coefficients and explicit matrix models, not a real-time audio processing engine.

| Area | Qualitative assessment | Target |
|---|---:|---:|
| Core mathematical algorithms | 8.5 | 9.9 |
| Algorithmic competitiveness | 5.5 | 9.8 |
| Correctness and verification | 7.5 | 9.9 |
| Computation performance | 6.0 | 9.7 |
| Memory efficiency | 5.5 | 9.5 |
| Numerical stability | 7.0 | 9.8 |
| Software architecture | 7.5 | 9.7 |
| Industrial applicability | 3.5 | 9.5 |
| Packaging and ecosystem | 5.0 | 9.5 |

The previous 6.4/10 overall assessment was a qualitative judgment of the source and public evidence, not an official score. Assess 9.5/10 or above using the evidence and mandatory gates in section 10 only.

### Baseline at publication

- Python: represented FP32/FP64 coefficients, integer Jury and quadratic predicates, SOS Bernstein proofs and rational certificate checking.
- C++20: FP32 predicate and C ABI. Native FP64, portable proof generation and the independent native checker were incomplete at this baseline.
- Exact cosine-domain biquad peak intervals and SOS gain intervals. Rigorous Hz conversion and full SOS peak localization remained incomplete.
- Supports inputs of 1–32 SOS. Distinguish the existing industrial SLO scope and the extended range.
- The 2026-10-08 competitive benchmark used nine synthetic cases to show the value of a proof relative to simple SciPy and python-control sampling. The 1,200-case synthetic catalog oracle-only run is distinct from the 64 producer comparisons.
- The 2026-11-29 [numerical comparison pilot](https://github.com/dextune/dexted-dsp/commit/4ff810a9f03b206b27c7d9debcfcbe87246f28b3) used nine synthetic cases and 30 warm trials each. Medians of case p50 were 0.140 ms for SLICOT AB13DD, 0.179 ms for SciPy 1,024 grid, 0.681 ms for Dexted certify+reverify, 2.911 ms for SciPy 65,537 grid and 3.828 ms for dense+local. SLICOT and dense methods also found the constructed hidden peak. Output contracts differ and costs such as SLICOT preparation were excluded; this is not a general speed claim.
- The 50,000 generated nightly inputs are mainly fixed-seed biquad differential cases. External review, field coefficients, independent reproduction and actual adoption are separate open gates.

See [implementation status](../product/implementation-status.md), [existing performance contract](core/06_RESOURCES_AND_PERFORMANCE.md) and [competitive protocol](../../benchmarks/competitive/README.md). Reconfirm and freeze the precise source SHA at G0.

## 2. Mathematics and independent development tracks

| Method | Baseline status | Development direction |
|---|---|---|
| Jury stability criterion | Implemented | Exact stability margin and fast integer path |
| Exact quadratic positivity | Implemented | Fixed-width fast path and exact fallback |
| Bernstein subdivision | Implemented | Adaptive factored proofs and shared trees |
| Exact rational arithmetic | Implemented | Normalization, scale tracking and backend optimization |
| Polynomial root isolation | Partial biquad support | SOS Sturm/subresultant and exact boundary decisions |
| Complete Crouzeix inequality | Conditional research | Numerical-range and matrix-polynomial verification engine |

**Track A: Exact Algebraic DSP.** Product core for existing SISO IIR/SOS verification with fewer operations, less memory and smaller proofs.

**Track B: Crouzeix-based DSP.** Separate research engine for rigorous norm and error bounds on nonnormal matrices, common-base matrix polynomials and state transitions under explicit application conditions.

Keep dependencies separate. Failure in Track B must not weaken Track A guarantees. Dexted does not claim discovery of existing theorems. Evaluate research contributions by design, exact implementation, proof and independent measurements.

## 3. Track A — Exact Algebraic Engine

### 3.1 Mathematical contract and invariants

With c = cos(ω), the numerator and denominator squared magnitudes of each normalized real biquad are quadratics N_j(c) and D_j(c). Schur stability of every section implies D_j(c) > 0.

$$
Q(c)=\gamma^2\prod_{j=1}^{m}D_j(c)-\prod_{j=1}^{m}N_j(c)
$$

$$
\sup_{\omega}|H(e^{i\omega})|<\gamma
\iff Q(c)>0\quad\forall c\in[-1,1].
$$

Preserve exact represented coefficients, stability of the original sections, strict inequalities, endpoints and repeated roots. Unfinished or unverified findings are UNKNOWN. Numerical estimates are not proofs. Reverify any conclusion rigorously, even when guided by numerical candidates.

### 3.2 A01–A03: Exact arithmetic and factored polynomials

| ID | Implementation | Hypothesis and acceptance criteria |
|---|---|---|
| A01 | Checked 64/128-bit fast paths, arbitrary-precision fallback before overflow, common positive factors and exact scale normalization | Match every exact-reference result; record bit growth, allocations and fallback rate |
| A02 | Retain numerator and denominator factors and interval bounds; expand with a balanced product tree when needed | Reduce bit operations and peak RSS on the applicable cohort against unconditional expansion |
| A03 | Immutable prepared filters, cached N/D, incremental product tree and threshold batches | Reuse unchanged subtrees; improve over a full rebuild when one section changes or thresholds are swept |

Changing one section updates O(log m) tree **nodes**, not O(log m) arithmetic operations for polynomial multiplication. Sequential multiplication may win at small m; measure the crossover.

- Store primitive integer forms and exact scales separately. Remove only a positive common factor and retain the threshold and relative scale.
- Check fixed-width C++ operations before signed overflow or undefined behavior. Match the exact fallback for all inputs.
- Compare Boost cpp_int, GMP and FLINT on equivalent work; review licenses and build costs. Presume no backend winner.
- Key prepared objects by precision, coefficient order, bit identity and supported model. Do not reuse stale proofs after mutation.

### 3.3 A04–A05: Hybrid solver

1. Use exact Jury and quadratic predicates for a single-biquad fast path.
2. Try factored interval bounds before full expansion. Subdivide rather than divide when a denominator lower bound is not positive.
3. Apply normalized Bernstein/de Casteljau subdivision to unresolved intervals.
4. An exact nonpositive endpoint or rational witness proves FAIL.
5. Use exact Sturm/subresultant root counting for boundaries, tangencies, repeated roots and unmanageably large subdivision trees.
6. Return UNKNOWN on exhausted resources or incomplete verification.

Sturm fallback checks identically zero Q and endpoint roots first, then counts distinct interior real roots. Only a positive exact interior sign with no roots proves strict positivity throughout. Any root violates strict positivity. Make root existence and isolation certificates independently checkable.

Use numerical peaks and SLICOT only to order a search, never to decide its outcome. Mixed Bernstein signs alone are not a rejection proof. Seek completeness on supported polynomials with enough resources and report UNKNOWN under practical budgets. Test 1–32 SOS, f32/f64, sign cases, repeated roots, exact equality, pole cancellation and tiny positive gaps.

### 3.4 A06–A08: Proof engine and native SDK

| Feature | Requirement |
|---|---|
| Compact certificate | Compress common paths and interval covers; canonical encoding; measure bytes and verification cost |
| Shared proof tree | Consumer independently checks cover and integer calculations with fewer redundant conversions |
| Rejection certificate | Unstable Jury witness, nonpositive point or exact root-count witness |
| Incremental proof | Recheck input digest and affected region after changes; no unconditional proof reuse |
| Independent native consumer | Independent producer and consumer, compared against Python Fraction and an independent oracle |
| Native FP32/FP64 | Same IEEE represented coefficients/thresholds and C ABI error contract |
| Versioned format | v1/v2 compatibility and migration fixtures for new schemas |

Review any arithmetic primitives shared by producer and checker. Renaming the same implementation does not make an independent oracle. Retain legitimately accepted legacy certificates in regression tests; fail closed on invalid metadata and forged covers.

### 3.5 A09–A11: Application extensions

- **A09 Certified frequency mask (P1):** passband ripple, stopband attenuation and band-specific upper/lower bounds. Specify and verify directed endpoint enclosures in cosine coordinates and strict/non-strict comparison contracts.
- **A10 Certified SOS peak localization (P1):** isolate roots of the stationary polynomial N'D−ND' for R=N/D exactly. Include endpoints, flat response, ties and repeated roots. Use MPFR or rigorous ball arithmetic for outward Hz enclosure. Label missed tolerances partial.
- **A11 Robust quantization verification (P1):** compare design and deployed represented coefficients exactly; research robust stability and gain bounds across a quantization box. Separate Q15/Q31-style coefficient models from accumulator overflow and roundoff guarantees.

See the [core proof](../research/proofs/cascade.md) and [extension and roundoff design](core/10_EXTENSIONS_AND_ROUNDOFF.md).

## 4. Track B — Crouzeix-based Matrix DSP

### 4.1 Theorem, assumptions and qualification

Crouzeix–Palencia gives complete spectral-set constant K=1+sqrt(2). The pinned OpenAI preprint claims complete K=2. Treat K=2 as a product claim only after checking the statement, assumptions, version, axiom and trust dependencies of the Lean artifact, and independent proof check. Storing this plan is not evidence that a formalization exists or that the kernel accepted it. Validate the algorithm with the established constant too.

For A and a matrix-valued polynomial P(z)=Σ B_k z^k, use P[A]=Σ A^k⊗B_k and

$$
\|P[A]\|_2\le K \max_{z\in W(A)}\|P(z)\|_2.
$$

With the same W(A) and symbol bound, reducing K to 2 lowers the theoretical upper-bound multiplier by 17.16%. That is not a corresponding gain in actual error, wall time or maximum stability region. Exclude general rational transfer functions, time-varying A and arbitrary noncommuting bases unless separately proved.

Sources: [conditional proof](../research/proofs/crouzeix.md), [adapter design](../research/design-notes/openai-math-adapter.md), [pinned index](../research/openai-math/REFERENCES.md), [Crouzeix–Palencia](https://arxiv.org/abs/1702.00668), [pinned OpenAI manuscript](https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/A-direct-proof-of-the-complete-Crouzeix-inequality-September-26-2026/build/main.tex).

### 4.2 B01: Certified numerical-range engine (P0)

$$
h_A(\theta)=\lambda_{\max}\left(\frac{e^{-i\theta}A+e^{i\theta}A^*}{2}\right).
$$

Independently bound the Hermitian support in each direction to obtain a convex half-plane intersection enclosing W(A).

- Start with small represented real and complex matrices and a fixed dimension profile.
- Use exact rational directions or rigorous trigonometric enclosures.
- Compare Hermitian positive-semidefinite checks, exact or interval LDL*, and verified eigenvalue upper bounds.
- Choose polygon, disk or ellipse according to cost and tightness. Add directions adaptively; log certified bounds separately from sampled estimates.
- Include directions, support bounds, justification, enclosure, input identity and precision in the proof. A sampled polygon alone is not a proof.

### 4.3 B02–B04: Matrix polynomial, symbol bound and Crouzeix engine (P0)

- **B02:** bind matrix coefficients exactly. Compare Horner and Paterson–Stockmeyer. Preserve common-base Kronecker ordering and noncommuting coefficient order.
- **B03:** bound the maximum norm over a certified numerical-range enclosure. Prove conditions for adaptive complex interval/ball subdivision, singular-value and norm bounds, and appropriate maximum principles separately.
- **B04:** bind the theorem version and K in the proof; independently verify B01/B03. Distinguish scalar polynomial and complete matrix-valued polynomial types and dimensions.
- Rigorous backends such as Arb/FLINT are candidates; cross-check against the established exact reference and independent verified arithmetic.

Proposed APIs are certify_numerical_range(A, limits), bound_matrix_symbol(P, domain, limits), certify_matrix_polynomial(A, P, gamma, theorem, limits) and verify_matrix_certificate(proof, expected_A, expected_P, policy). Return certified scope, bound, method, resource status, proof and unmet assumptions. Names are proposals, not shipped APIs.

### 4.4 B05: Transient-response analyzer (P1)

$$
A=\begin{pmatrix}0.5&0.9\\0&0.5\end{pmatrix}.
$$

The eigenvalues are 0.5, the 2-norm is about 1.12268 and the numerical radius is 0.95. If K=2 is verified and valid in this model,

$$
\|A^k\|_2\le 2(0.95)^k.
$$

This decaying sufficient bound improves on the naive repeated norm bound 1.12268^k; it does not establish superiority to direct powers, suitable Lyapunov weighted norms or stronger numerical-radius bounds. A stable matrix can have W(A) outside the unit disk. Measure applicability and coverage on the full population.

Scope: fixed nonnormal transition matrices, finite-horizon transients and internal growth in explicit DSP realizations. Include forcing terms and initial conditions separately when modeling driven state equations.

### 4.5 B06: Perturbation-robustness analyzer (P1)

For common fixed A, H_t=P_t[A], symbol bounds q<1 and relative perturbations satisfying

$$
\|e_t(x)\|\le\epsilon\|x\|,
\qquad
\|x_T\|\le K(q+K\epsilon)^T\|x_0\|,
$$

a sufficient decay condition is ε<(1−q)/K. Given the same q, legitimate K=2 increases the sufficient perturbation radius by about 20.71% over K=1+sqrt(2); it does not show a larger maximum stability radius.

Prove the common-base and time-sequence assumptions and the bound on q. Verify the K^r growth rule for independent tensor axes and K=1 for normal axes under their own hypotheses. Compare Lyapunov, weighted norms, direct powers, verified SVD and relevant existing bounds.

### 4.6 B07–B08: Runtime roundoff and matrix filters (P1/P2)

B07 binds an explicit DF1/DF2/DF2T operation order, initial and input sets, FMA, rounding, FTZ/DAZ and saturation. Verify local error and invariant or finite-horizon state enclosure separately. A maximum frequency gain is not an arbitrary time-domain amplitude or clipping guarantee.

B08 is limited to admissible matrix-valued polynomials and supported DSP structures. General MIMO H∞, arbitrary nonlinear/adaptive filters, DNNs and real-time functional safety are separate research.

### 4.7 Track B stop and promotion rules

- Keep research status if any theorem or assumption check, numerical-range or symbol enclosure proof, or independent verifier fails.
- A slower and looser bound than a strong comparator (direct SVD, verified powers or Lyapunov) is not competitive solely because of its method name.
- Require preregistered, reproducible examples with tighter bounds or an equivalent rigorous result for less cost; publish total coverage and adverse cases.
- Track B receives no 9.5+ credit without practical gain and independent mathematical review. Track A can release separately under its own gates.

## 5. Performance targets

### 5.1 Relative targets (unmeasured)

| Measure | Target |
|---|---:|
| Verified pipeline latency versus Dexted baseline, same contract | 3–10× faster |
| Rigorous decisions versus exact SymPy | At least 5× faster |
| Ordinary low-order filters versus SLICOT estimate | Aim for no slower verified latency |
| Repeated filter or threshold checks | At least 10× faster |
| Proof reverification versus baseline | At least 3× faster |
| Peak RSS versus baseline | 50% less |
| Average proof bytes, equivalent contract | At least 20% less; 40% or more preferred |
| Eight-core batch throughput | At least 5× single-core |
| Ordinary UNKNOWN | At most 0.01% |
| False approvals or rejections against exact oracle | Zero in the evaluated population |

A numerical estimate and a verified proof are different outputs. Show their costs and quality separately. Give priority to comparisons against exact decisions or equivalent proof contracts. Do not omit the verifier, error paths, slow cases or required serialization to meet a target.

**2026-11-29 proof-size target revision.** Retain 70% reduction only as the old frozen stretch target, not a requirement. Review eligibility at a minimum 20% reduction, prefer 40% or more and report outcomes above 40% as measured. Preserve the same proof information, input binding, verification accuracy, error/UNKNOWN handling and size limits. Compare the ratio of total wire bytes, including framing. Compare first to the published Dexted canonical JSON, and separately preregister strong public certificate implementations and standard codecs with equivalent contracts when available. Report absence of equivalent external outputs; JSON savings alone do not establish external superiority. Measure p50/p95/p99 and RSS of compression, decompression and independent verification, and check existing operational SLOs. Keep compression optional. Do not alter the prior result that missed 70% or its raw observations. Test the revised criterion through independent replication and representative holdouts. Correctness, security, M0–M7 and other targets are unchanged.

### 5.2 Native verified pipeline absolute targets

| SOS count | Ordinary p95 (ms) |
|---:|---:|
| 1 | 0.05 |
| 2 | 0.10 |
| 4 | 0.50 |
| 8 | 2 |
| 16 | 10 |
| 32 | 50 |

These are stretch targets. Freeze host, precision, cohort and request boundary at G0; measure separately from existing SLOs. Include producer, proof and independent verifier in the prepared warm path. Report cold start, parser, optional peak inspection, I/O and worker supervision both separately and end-to-end. Do not hide FP32/FP64 or high-Q, near-equality and adversarial results by pooling them.

### 5.3 Comparators and experimental design

| Tool | Comparison scope |
|---|---|
| SciPy freqz_sos | Sampled response accuracy and cost |
| Dense plus adaptive/local search | Strong numerical baseline |
| SLICOT AB13DD | Numerical norm estimation |
| SymPy | Exact rational root count |
| FLINT | Exact polynomial and root algorithms |
| Arb/MPFR | Rigorous interval/ball bounds |
| Existing Dexted Python/C++ | Regression and attribution |
| Verified SVD, direct powers, Lyapunov | Track B norm and robustness bounds |

Ablate fixed width, factorization, product trees, caching, normalization, hybrid fallback, compact proofs and checker optimizations separately. Attribute end-to-end changes and investigate improved p95 with worse p99, RSS or UNKNOWN.

- At least 30 untrimmed warm observations per case and method, separate cold runs and isolated RSS.
- Record input hex, threshold, CPU/OS, compiler/flags, libraries, threads, source SHA, fixture digest and seeds.
- Report p50/p95/p99 grouped by family, section count and precision, along with proof bytes, nodes, bit widths, fallback rates, throughput, false accepts/rejects, UNKNOWN, timeouts, unresolved oracle and NOT_RUN.
- Keep errors and timeouts in the ledger. Do not remove failures or adjust rankings to improve results.
- Reproduce on Intel x86-64, AMD x86-64 and ARM64. Distinguish shared VMs and dedicated hosts.
- Freeze deployment-data holdouts; do not tune against their results. Repeated measurements are not independent cases.
- For Track B compare tightness, coverage, preparation, amortized reuse, end-to-end cost and uncertainty.

## 6. Backlog and dependencies

| ID | Priority | Work | Prerequisites |
|---|---|---|---|
| A01 | P0 | Adaptive exact arithmetic | G0 |
| A02 | P0 | Factored polynomial engine | A01 |
| A03 | P0 | Incremental product tree | A01,A02 |
| A04 | P0 | Optimized Bernstein solver | A01,A02 |
| A05 | P0 | Sturm–subresultant solver | A01,A02 |
| A06 | P0 | Compact certificate engine | A04,A05 |
| A07 | P0 | Independent native verifier | A06 |
| A08 | P0 | FP32/FP64 native engine | A01,A04,A05,A07 |
| A09 | P1 | Certified frequency mask | A05,A06 |
| A10 | P1 | Certified SOS peak localization | A05,A06 |
| A11 | P1 | Robust quantization verification | A09,A10 |
| B01 | P0 research | Certified numerical range | G0/theorem review |
| B02 | P0 research | Matrix polynomial engine | G0 |
| B03 | P0 research | Certified symbol bound | B01,B02 |
| B04 | P0 research | Complete Crouzeix engine | B01,B02,B03/theorem gate |
| B05 | P1 | Transient-response analyzer | B04 |
| B06 | P1 | Perturbation-robustness analyzer | B04,B05 |
| B07 | P1 | Runtime roundoff analyzer | A11,B05,B06 |
| B08 | P2 | Matrix filter verification | B04 and separate scope approval |

Operational P0 adds CLI integration with a hardened parser, byte-bound inputs, duplicate-key rejection, immutable snapshots, proof metadata, worker timeout/RSS, artifact hash and policy, atomic deployment/TOCTOU handling, and typed error codes. Preserve current schema and ABI tests.

## 7. Target architecture

The module names below are logical, not an instruction to move existing files wholesale.

    core/
      exact_arithmetic/ polynomial/ bernstein/ sturm/ interval/
    verification/
      stability/ gain/ frequency_mask/ quantization/ certificate/
    matrix/
      numerical_range/ polynomial/ symbol_bound/ crouzeix/
      transient/ robustness/
    runtime/
      state_space/ roundoff/ supervised_worker/
    native/ python/ integrations/ benchmarks/ validation/

Python provides transparent references and research verification. C++20 provides optimized implementation and the native SDK. Keep producers and independent consumers separate and integrate incrementally with current CMake and Python layouts. Keep matrix research experimental and give it separate proof schemas.

Product flow: design → explicit quantization → deployed coefficient extraction → mathematical proof → independent verification → artifact/policy binding → final byte-hash check before deployment.

UNKNOWN, timeout, invalid input, unsupported and internal errors must block approval. Keep the default worker time and RSS policy in the [industrial resource contract](core/06_RESOURCES_AND_PERFORMANCE.md), and distinguish default and extended modes.

## 8. Verification and real-world evidence

| Measure | Target |
|---|---:|
| Unique synthetic and adversarial mathematics cases | 100,000+ |
| Cumulative fuzz inputs | 1,000,000+ |
| Real DSP coefficients with rights and lineage | 5,000+ |
| Frozen real-data holdout | At least 1,000 |
| Independent external projects | 3+ |
| Independent hardware classes | 3+ |
| Worker soaks | 24h ×3, plus 72h ×1 before release |
| External usability | At least 9 of 10 users interpret a verification outcome in 15 minutes |

Retain the 100,000 synthetic-case plan and propose raising real exports to 5,000. Do not label synthetic cases as field data or imply equivalent oracle coverage on all 100,000 or 1,000,000 cases. Count covered, uncertain and unexecuted cases. Stratify real Track A/B data by the corresponding model.

- Use exact rational, symbolic and interval oracles, adversarial mutations and FP32/FP64 native/Python comparisons.
- Add rotating seeds, minimized counterexamples, sanitizers, parser/native fuzzing and metamorphic checks to fixed-seed regression.
- Lean can formalize and kernel-check an explicit theorem. That is not formal validation of all executable code.
- Obtain independent mathematical review of proof obligations and witness checkers.
- Keep signal-processing duration and wall-clock worker soaks distinct. Preserve the 24-record, 76-record-hour, 192 streaming case and 608 filter-hour integration plan.
- Prioritize SciPy, CamillaDSP and JUCE/CMSIS-DSP integration. Do not automatically certify out-of-scope graphs, coefficient conventions or runtime rounding.
- Three internal demos are not three independent adoptions. Collect reproducible external builds or CI artifacts, user reviews and actual adoption records.

## 9. Proposed 24-week parallel schedule

This is a staffing and sequencing proposal, not a guarantee of successful research or external review.

| Work | Weeks | Deliverable |
|---|---|---|
| Mathematical specification and baseline | 1–2 | Proof obligations, frozen benchmark protocol and SHA |
| Exact arithmetic | 2–6 | A01–A03; bit and allocation ablations |
| Hybrid solver | 4–9 | A04–A05 and boundary completeness |
| Native proof engine | 6–11 | A06–A08 and portable proof |
| Numerical-range engine | 5–10 | B01/B02 and certified enclosure |
| Crouzeix engine | 9–15 | B03/B04 and independent theorem gate |
| Robustness and transients | 13–19 | B05–B07 and explicit models |
| Broad validation and optimization | 8–22 | Frozen corpus, differential tests, performance and soaks |
| External use | 16–23 | Integrations and independent users |
| Independent audit and release candidate | 21–24 | Reviewed proofs, release candidate and distribution |

| Phase | Goal | Proposed maturity |
|---|---|---:|
| 1 | Mathematical specification and benchmark baseline | 7.0 |
| 2 | Exact algebraic engine | 8.0 |
| 3 | Native hybrid solver | 8.5 |
| 4 | Verified Crouzeix execution engine | 9.0 |
| 5 | Broad performance, correctness and application evidence | 9.3 |
| 6 | External audit and release | 9.5+ |

Initial effort split is 80% mathematics, algorithms, performance and correctness and 20% external integration and product work. Mandatory operational and security gates in the industrial plan still apply.

## 10. Final 9.5+ assessment and mandatory gates

| Area | Points |
|---|---:|
| Mathematical correctness and proofs | 25 |
| Competitive computation | 20 |
| Practical Crouzeix contributions | 15 |
| Proof production and independent checking | 10 |
| Memory, security and sustained stability | 10 |
| Real integrations and user evaluation | 10 |
| API, distribution, documentation and reproducibility | 10 |
| Total | 100 |

Require both **at least 95 points and passage of every mandatory gate**. Do not approve by averaging qualitative scores or counting documents.

| Gate | Acceptance | Evidence |
|---|---|---|
| M0 Baseline | Freeze corpus, comparison contract, theorem version and host before testing | Baseline manifest, source SHA and protocol |
| M1 Soundness | Zero false accepts/rejects; zero UNKNOWN approvals; correct strict equality | Exact oracle ledger and independent review |
| M2 Core competitiveness | Independent review of section 5 and significant same-contract improvement | Raw samples, ablations, holdout and comparison report |
| M3 Proof | Reverify 100% of PASS proofs; reject tampering; preserve native and legacy compatibility | Consumer results, schema fixtures and security tests |
| M4 Matrix | Verify theorem, assumptions and proofs; show practical value versus strong comparators | Pinned artifact, verified enclosure, complete benchmark and external math review |
| M5 Resources | Hard limits and fail-closed behavior; RSS, soaks and faults | Supervisor tests, sanitizer/fuzz/soak ledger |
| M6 Adoption | At least three real external projects, external usability and field data | Independent integration artifacts and user evaluations |
| M7 Release | Official package, reproducible provenance, SBOM and stable API | Clean-install matrix and approved artifacts |

A single correctness defect blocks release. Stop or narrow experiments after adverse results or scope violations. Exposing a theorem through an API earns no Track B points without practical evidence and review. Missing external approvals, data or rights is BLOCKED; an internal AI review cannot substitute. Predeclare scoring details at G0, link each evidence ID, reviewer and tested SHA, and leave unsupported items unscored. Industrial G0–G7 still apply.

## 11. Execution and reporting

1. Freeze baseline → state invariants and counterexamples → reference implementation → optimization → oracle differential checks → independent checker → benchmarking → release gates.
2. Record the hypothesis, work ID, applicable conditions, arithmetic and bit complexity separately, raw before/after data, regressions and limits for every PR.
3. Measure A01/A02/A04/A05 bottlenecks and ablations first. In parallel, pursue exact support enclosures for B01 and the theorem audit for B04.
4. Preserve historical benchmark and validation artifacts. New runs use new paths, versions, source SHA and input digests.
5. A certificate verifies a mathematical claim about its model, not hardware safety or sound quality.
6. Distinguish PLANNED → IMPLEMENTED → EXECUTED → EXTERNALLY_REPRODUCED → APPROVED.

### Positioning

**Dexted DSP — high-performance mathematically verified DSP.**

Combine exact computing, performance, provable reliability and carefully scoped matrix methods. The test is whether the mathematics produces the same rigorous answer at lower cost or provides verifiable guarantees that numerical methods do not.

---

This is the archived 2026-11-29 assessment and 9.5+ roadmap, not a report of new algorithms, achieved targets, Lean replay, formal release or completed external audit.
