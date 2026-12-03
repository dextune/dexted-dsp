# Internal review of the direct quadratic arithmetic guard

Reviewed revision: `ef342fb3011f426cd3216c6349f58daa250ceec0`.
Scope: `hybrid.py`, `prepared.py`, `verify_hybrid.py`, the new quadratic tests
and the corresponding proof-note changes. The source was held fixed during
review. This is a separate internal project-assistant review, not external
human sign-off or a formal verification of Python/Fraction.

**Primary verdict: computationally verified in the stated range.** No blocking
correctness or resource-budget defect was found. The arithmetic bound was
also independently derived from the actual direct expression sequence; finite
tests are supplementary evidence rather than its justification.

## Exact claim and control-flow obligations

The optimization applies only to the independently reconstructed quadratic
of one original section. It is not a shortcut for arbitrary polynomials,
prepared multi-section products, Sturm sequences or matrix bounds.

Before dispatch, the public consumer checks original Jury stability, caller
precision, the exact ordered coefficient hex values, gamma, input digest,
schema, method, strictness, report status, scope and resource-field types.
It validates its own bit/work limits. The fast helper additionally requires
the specified binary64 `sys.float_info` profile, finite built-in float
coefficients and gamma, at least 32,768 integer bits and 64 remaining scalar
work units. The public caller has already required positive gamma.

The helper reserves 64 units before arithmetic. Its expressions use at most
35 scalar rational arithmetic operations under the existing add/multiply
accounting convention. Comparisons have bounded integer cross-products and,
as elsewhere in this consumer, are not counted as scalar arithmetic calls.
No positive-leading-coefficient normalization or division by a polynomial
coefficient occurs. If any guard fails, the original checked Fraction path
remains available; a smaller caller budget is not silently increased.

The direct producer uses common-scale integer squared factors, removes only
joint positive numerator/denominator content, and applies the same primitive
gain-gap and strict quadratic criterion. Its gap construction and quadratic
arithmetic remain operation/bit checked. Input decoding and Jury preprocessing
retain their existing fixed-format behavior; this review does not reinterpret
those steps as new hard allocation or wall-clock guarantees.

Prepared single sections reuse their owned immutable factor pair. Reusing
their validated precision and input digest does not remove the consumer's
independent precision check or digest reconstruction. Existing v2 factorized
witnesses still verify through their original route; legacy v1 behavior is
unchanged.

## Independent integer-size reconstruction

For a finite guarded float x, `|x| < 2^1024`, and its reduced denominator
divides `2^1074`. The direct computation preserves dyadic denominators.

| Intermediate | Magnitude below | Denominator divides | Numerator magnitude below |
|---|---:|---:|---:|
| Any squared-factor coefficient | `2^2051` | `2^2148` | `2^4199` |
| Gamma squared times such a coefficient | `2^4099` | `2^4296` | `2^8395` |
| Any gap coefficient a,b,c | `2^4100` | `2^4296` | `2^8396` |
| Either quadratic endpoint | `2^4102` | `2^4296` | `2^8398` |
| `4ac` | `2^8202` | `2^8592` | `2^16794` |
| `4ac-b*b` | `2^8203` | `2^8592` | `2^16795` |

For example, the constant squared-factor term is `(x-z)^2+y*y`.
Its magnitude is below `2^2050+2^2048`, which is below `2^2051`.
The linear and quadratic terms are smaller. Multiplication adds dyadic
denominator exponents; reduction and addition cannot increase the reduced
denominator beyond their least common multiple.

The final vertex subtraction can create unreduced numerator cross-products
below `2^(16794+8592)` and `2^(16792+8592)`. Their sum is below `2^25387`.
The unreduced denominator product is at most `2^17184`. Earlier arithmetic
and comparison cross-products have smaller bounds. Thus 32,768 bits covers
the integer intermediates, not only the final reduced result. The bound
allows numerator coefficients, denominator coefficients and gamma to have
different extreme magnitudes; it does not assume moderate stable denominators.

Strict endpoint tests and the interior convex-vertex gap are unchanged.
An identically zero gap, endpoint equality or interior tangency remains a
rejection. Degree is reconstructed from the actual quadratic coefficients,
including constant and affine degeneracies, and the witness uses exact types.

## Executed finite evidence

All **4/4 new quadratic tests** passed in the held revision, including the
author's explicit strict/equality cases and mixed-range cases, low-cap
fallback, work reservation and retained v2 witnesses.

The separate review additionally exercised **80 exact cases**, with 27 strict
PASS outcomes and 53 rejections. Both binary32 and binary64 coefficients were
used. The cases couple subnormal denominator coefficients with largest/tiny
mixed numerator values, and use five binary64 thresholds spanning the
smallest subnormal, twice that value, one, the adjacent value above one, and
the largest finite value. Near-Jury-boundary stable denominators are included.

Every case agreed with the existing independent Fraction reference. The same
witness was checked at 32,767 and 32,768 bits, and again with the binary64-host
fast-path flag forced false. Results: **zero mismatches**. Full raw coefficient
hex values, threshold hex values, outcomes and source-file SHA-256 digests are
stored in the review record (archived path `../../../validation/reviews/2026-11-29-quadratic-guard-crossreview.json`).

The stored inputs can be replayed against the frozen source without regenerating
random data:

```python
import json
from pathlib import Path
from dexted_dsp import Biquad
from dexted_dsp.hybrid import certify_hybrid_cascade
from dexted_dsp.verify_hybrid import verify_hybrid_cascade, verify_hybrid_rejection

record = json.loads(Path("validation/reviews/2026-11-29-quadratic-guard-crossreview.json").read_text())
for case in record["cases"]:
    row = Biquad.from_coefficients(map(float.fromhex, case["coefficients_hex"]),
                                  precision=case["precision"])
    gamma = float.fromhex(case["gamma_hex"])
    report = certify_hybrid_cascade([row], gamma, precision=case["precision"])
    assert report["certified"] == case["expected_certified"]
    check = verify_hybrid_cascade if report["certified"] else verify_hybrid_rejection
    for bits in (32767, 32768):
        assert check(report, [row], gamma, precision=case["precision"], max_integer_bits=bits)
```

This review makes no speedup claim. Benchmarking must identify this source
revision and retain the complete frozen workload. Arithmetic bounds do not
establish hard runtime, resident-memory or physical deployment guarantees.
