# 01. Current source assessment and design decisions

[Core specification home](README.md) · [Requirements contract](contracts/requirements.json)

## 1. Baseline and review method

The baseline commit is `9f6df34d45f418995dedf18e3b328524dd18ec6b`. We compared the existing master plan and streaming runner against GitHub's current `verify.py`, `peak.py`, `peak_region.py`, `inspection.py`, `native.py`, and the C++ cascade. The entries below describe the observed code structure and engineering work. This is not a vulnerability report claiming to reproduce an exploit or a correctness defect.

## 2. Existing functions and specific development gaps

| Existing file or function | Observed behavior | Development work and requirement ID |
|---|---|---|
| `model.py: Biquad.from_coefficients, from_sos` | Explicit f32 conversion, requires a0=1, consumes iterables | Read at most 7 values per row and 33 sections; isolate executable user iterators / CR-01 |
| `cascade.py: validate_sections` | Checks the limit of 32 after `tuple(sections)` | Prevent full materialization before the length check / CR-01 |
| `biquad.py: certify` | Exact Jury and strict quadratic decision | Preserve golden tests; prove boundary and positive-scale optimizations / CR-02 |
| `cascade.py: gap_polynomial, prove_positive` | Integer gap, dyadic cover, unknown | End-to-end input → gap → subdivision budget; preserve failure witnesses and reasons / CR-03, CR-04 |
| `verify.py: verify_cascade` | Binds caller input and checks a Fraction cover; not a dedicated sandbox | Cap parser bytes and numbers; bound the expected iterable; give the verifier an independent budget / CR-05 |
| `verify.py: verify_biquad` | Recomputes the original rational decision rather than checking all witness data | Preserve v1 behavior; require a strict witness contract only for the new hardened envelope / CR-06 |
| `inspection.py: inspect_sos, inspect_cascade` | Recomputes bounds separately after deciding | New decision-only facade; optional refinement must not overwrite the decision / CR-07 |
| `inspection.py: verify_inspection` | Checks regenerated legacy/v2 proofs, bounds, and regions | Reader must not let proof-supplied budgets override external policy / CR-05, CR-06 |
| `peak.py: bound_sos_peak_gain` | Witness lower bound, proved upper bound, and budget_limited | Preserve valid brackets on early exit; define the meaning of the relative-width field / CR-08 |
| `peak_region.py: localize_peak` | Exact c interval for a single biquad only; Hz is approximate | Stationary-point isolation for a whole SOS is a future API / CR-16 |
| `native.py: NativeCascade.check` | f32 only; returns status strings; materializes a tuple first | Bound rows; document ABI error codes and supported and unsupported combinations / CR-09 |
| `src/cpp/.../cascade.hpp: positive_over_interval` | Returns unknown immediately at the depth limit | Document how search policy differs from Python; verify traces / CR-09 |
| `benchmarks/competitive/runners/run.py: run` | Uses a bool per pilot case; asserts and stops on mismatch | Preserve UNKNOWN and errors; record terminal results for every planned case / CR-10 |
| `docs/plan/tooling/longrun.py: run_record` | Can certify a fixed reference SOS once with `--with-dexted`; 3 SciPy lanes | Diverse filter fixtures, expected rejection and unknown cases, engine adapters, and durable evidence / CR-11–13 |

The current producer accepts 32 sections, but the industrial ordinary-case performance contract covers 1–16. Python f64 support does not imply C++ f64 support. The new modules are specified here, not present in the library yet.

## 3. Design decision record

**CD-01 / P0:** Do not change the meaning of existing public entry points or v1/v2 proof schemas. Hardened network and file boundaries use a new facade and a versioned envelope. Do not retroactively apply the new consumer's strict wire validation to the existing dictionary API.

**CD-02 / P0:** Positive decisions rely solely on integer or rational evidence. Use float grids, fast analytic estimates, and external scalar norms only for choosing split order or comparing results. If an optimization changes the proof trace, record a new producer build; mathematical truth must remain the same.

**CD-03 / P0:** Adversarial Python objects are executable code, not data. A max+1 iterator check bounds the number of calls; it does not enforce a time limit if `next()` hangs. Send untrusted requests to the worker in a bounded byte format.

**CD-04 / P0:** Mathematical and execution results go in separate fields. Timeout, OOM, and cancellation are not gain failures. Every failure blocks deployment, but an implementation that returns UNKNOWN for all ordinary filters also fails the coverage gate.

**CD-05 / P0:** A verified decision includes proof generation, proof verification, and rechecking the input. Report generation and peak refinement have separate contracts and measurements. Do not quietly remove work from existing functions and then claim a speedup under the same benchmark name.

**CD-06 / Future:** SOS peak location and native proof export do not block the v1.0 gate. Exact rejection witnesses and stable C ABI error handling are core requirements. Treating every extension as P0 conflicts with the master plan's scope and is retired.

## 4. Compatibility freeze

Run the existing tests for `certify`, `certify_cascade`, `verify_biquad`, `verify_cascade`, `inspect_*`, `verify_inspection`, `GainBounds`, and `PeakRegion` unchanged. Preserve CLI exit codes 0/1/2/3, `a0=1`, strictly positive γ, and represented-coefficient semantics. Although `+0/-0` denote the same real number, distinguish them when binding deployment bytes.

For the new status object, propose that `bool(result)` raise an exception. Do not reverse the meaning of existing dictionary or bool results. Default public APIs must not automatically download or compile code, change the global floating-point rounding mode, or lift Python's global integer conversion limit.

## 5. Baseline revalidation artifacts

At the start of implementation, write the source blob inventory, Python wheel and native hashes, existing certificate file hashes, corpus membership, environment, and raw timing repetitions in a new run directory. Do not change `dexted_core_executed=false` in the previous `bootstrap-pilot.json` or alter the existing timing archive. If a core-file change breaks an old benchmark's source-hash audit, that is an expected signal to generate new versioned evidence.
