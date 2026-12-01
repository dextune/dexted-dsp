# 11. Execution runbook, adversarial document review, and sources

[Core specification home](README.md) · [Program execution runbook](../10_EXECUTION_RUNBOOK.md)

## 1. Commands available in this specification revision

These **documentation and contract audits** use only the Python 3.10+ standard library. Run them from the repository root.

```bash
python docs/plan/core/tooling/audit_core_spec.py
python -m unittest discover -s docs/plan/core/tooling -p 'test_*.py' -v
python docs/plan/tooling/audit_plan.py
```

The specification audit checks the CR/INV/CT/CW links, dependency DAG, parent work-package mapping, budget alignment with existing industrial targets, 24×8 long-run accounting, finite values and raw-hex identity of analytic fixtures, and relative links. Store audit outputs in `core/evidence/`. These checks do not call the runtime core or execute the 76 hours of input or 608 filter-hours on the current machine.

## 2. Current Dexted-linked bootstrap commands

These require the existing library and NumPy/SciPy. This specification revision does not claim they were run.

```bash
python -m pip install ./src/python
python -m pip install -r docs/plan/tooling/requirements-tested.txt
python docs/plan/tooling/longrun.py run --profile smoke --with-dexted --out validation/industrial/core-smoke-new
python docs/plan/tooling/longrun.py run --profile pilot --with-dexted --out validation/industrial/core-pilot-new
```

Smoke covers 6 records×2 seconds. The pilot covers 6 records×30 minutes but uses **only the same fixed 2-section reference SOS**. These results do not complete the 8-filter matrix, independent runtime engine, real customer data, or 24h/72h wall-clock soaks.

## 3. Identify proposed commands that cannot run yet

`check_sos`, `parse_sos_payload`, `run_isolated`, `localize_sos_peak`, and the new runner under `benchmarks/industrial/` are implementation proposals. Do not describe them as runnable after installation. Freeze the new CLI name and flags after CW-05 and CW-12 review. Keep current documentation examples separate from future pseudocommands.

Prerequisites for the qualification run: an approved frozen set of 8 filters and 4 controls, all 24 records, the actual core artifact, an independent consumer and oracle, 4 runtime lanes, per-filter tolerances, a complete ledger schema, and resource enforcement. If anything is missing, record NOT_READY. A shorter smoke run is not qualification.

## 4. Adversarial review and how this specification responds

| Review question | Response or change in this specification |
|---|---|
| Does it present new functions as already implemented? | New functions and modules are PROPOSED and separate from the execution runbook. |
| Does an epsilon let strict equality pass in the name of better accuracy? | INV-02/04 and equality ULP golden cases; use only positive equivalence-preserving transformations for optimization. |
| Can the parser load an infinite iterator into memory? | Separate the limit+1 contract from supervision of a blocked next call. |
| Does a loop node limit bound total time and RSS? | Polynomial work, the consumer, and serialization share the total budget; document OS enforcement support. |
| Is native UNKNOWN versus Python REJECTED always a bug? | Distinguish different early exits from contradictory completed decisions. |
| Does a dyadic witness always exist if P only touches zero? | Show the (3c-1)^2 counterexample and separate unknown from an algebraic extension. |
| Does one long signal establish all frequency and runtime safety? | Separate A/B/C and H∞, sample peaks, state, and roundoff. |
| Is 24×8×4 misleadingly reported as 2,432 hours of new recordings? | Account for input 76h, filter 608h, lane 2,432h, and wall time separately. |
| Does it overwrite the old bootstrap to claim a core run? | Keep existing evidence immutable and retain dexted_core_executed=false. |
| Do 24 CWs get stacked on top of 45 WBS packages to produce a false schedule? | Map the decomposition, with no double-counting of PD; apply CW-21 re-estimation and approval. |
| Do follow-up features change the master v1.0 scope? | CR-16–18 do not block release; require separate approval of their models. |
| Is a green document audit called industrial approval? | Keep evidence.scope=documentation_contracts and industrial_qualified=false. |

This is an internal adversarial review, not an external mathematics reviewer's sign-off or a record of running the core tests. It clarifies requirements; it does not declare the industrial product complete.

## 5. Repository evidence examined

All observations are pinned to `9f6df34d45f418995dedf18e3b328524dd18ec6b`. A Git blob SHA identifies the exact material inspected; it does not validate an algorithm.

| File | Observed Git blob SHA | Observation |
|---|---|---|
| src/dexted_dsp/verify.py | f7f35a77470dc0b83666f8c69f6e2c84edb74619 | Independent rational cover; not a sandbox for hostile inputs |
| src/dexted_dsp/peak.py | d0b5a2723d04a0db8bb89af3001808fb9f3fed79 | Lower witness, proved upper bound, unknown and partial states |
| src/dexted_dsp/peak_region.py | 0106945025637b1f8de2e29812a5d60785b423bb | Stationary points for a single biquad; uncertified display Hz |
| src/dexted_dsp/inspection.py | 8080de4ba446fc49de860c067dca11f6ad617d1b | Decision plus optional computation; legacy and v2 reader |
| src/dexted_dsp/native.py | e26489ebe0192691f48071f9b2d55960be313a83 | f32 ctypes boundary; unknown state |
| cpp/include/dexted_dsp/cascade.hpp | 7cd56c6bc47ea34c8ea3762bdd905df320381696 | Early unknown; scope of C ABI and exceptions |

## 6. External primary sources checked on 2026-10-08

### S1

[SymPy Polynomials reference](https://docs.sympy.org/latest/modules/polys/reference.html): Official interfaces for QQ polynomials, count_roots, exact root isolation, and square-free tools. An API documented here is not a guarantee that our implementation is correct.

### S2

[SciPy sosfilt](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html): Official reference for SOS processing, state, and the transposed DF-II realization. The current reference may differ from the version in a frozen benchmark environment. Adding this documentation does not upgrade the dependency.

### S3

[SciPy freqz_sos](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz_sos.html): Numerical response at specified frequency points. Do not call a numerical check on a frequency array a mathematical full-band certificate.

### S4

[python-control frequency_response](https://python-control.readthedocs.io/en/latest/generated/control.frequency_response.html): Reference for discrete-time systems, time base, and frequency-response semantics. Comparisons disclose transfer-function conversion cost, conditioning, and whether compared SOS coefficients retain the same meaning.

### S5

[GNU MPFR manual](https://www.mpfr.org/mpfr-current/mpfr.html): Official description of correctly rounded multiple-precision operations and directed rounding. This is a candidate for Hz and roundoff extensions, not a claim that the current core uses MPFR.

Review the arguments for exact integer Q expansion, Jury conditions, Bernstein identities, and stationarity in [02](02_ALGORITHMS_AND_INVARIANTS.md), [10](10_EXTENSIONS_AND_ROUNDOFF.md), and the existing repository proofs together. External reference documents and passing tests are not substitutes for an independent mathematical audit.
