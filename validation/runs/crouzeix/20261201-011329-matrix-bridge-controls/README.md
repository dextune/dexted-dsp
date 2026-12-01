# RP-A02: Application bridge and exact shifted-Jordan controls

Scheduled checkpoint: 2026-12-01 10:15 KST. Actual execution start: 2026-12-01 01:13:29 UTC (10:13:29 KST). Tested Git revision: `43f2bf1938d4126df1abbc87d2019722ef8dd6c8`. No source changes, timing, new formal kernel runs or production change.

## Result at the fixed strict gain budget of 1/2

Six candidate-frozen synthetic known-answer cases. Both exact FLINT tensor evaluations matched every analytical entry, Gram verified the exact norm and rejected the smaller reversal threshold, and 106 quotient regression tests passed. The analytical comparator identifies two strict passes, one equality, and three over budget.

| Bound | Established factor | Conditional factor 2 |
|---|---:|---:|
| Disk / radial | 0/6 | 0/6 |
| Outer polygon / four subdivisions per edge | 2/6 | 2/6 |

At the held-fixed established factor the polygon recovers two strict passes the disk bound misses. The result persists with the conditional factor, which adds no strict crossings at fixed geometry. The first conditional disk bound is exactly 1/2 and does not count. These are synthetic one-step operators, not field prevalence or a speed comparison. Direct FLINT also distinguishes all six; the experiment does not show an advantage over FLINT. The previous VM checkpoint used 14 different exposed cases and found zero marginal strict gains from factor 2. Do not pool the populations.

## Mathematical bridge (application derivation, self-review)

Let A be an n-by-n complex matrix and P a polynomial with m-by-m coefficient matrices, with m,n positive. Define P[A] on the base-space-first tensor product by summing A^k tensor B_k. For the chosen center c write F(w)=P(w+c) and let q be the checked scalar annihilator of A-cI. Entrywise polynomial division yields F=R+qH. Under tensor evaluation, q acts as q(A-cI) tensor I_m, which commutes with all channel factors and is zero. Therefore P[A]=R[A-cI]. This establishes equality only after evaluation (or when q(w)=0), not a pointwise identity of the symbols on the enclosure. Matrix coefficient commutativity is not required.

Let K be the certified half-plane intersection in the original coordinates. The consumer checks exact nonnegative Hermitian factorizations for each support, so for unit x each half-plane contains x*Ax. Cardinal normals make K bounded. Enumerate feasible vertices exactly; after shifting K by -c, partition its full boundary into segments. On each segment, verify the entrywise degree-d polynomial identity at d+1 distinct exact nodes. Its degree-d Bernstein coefficients with respect to the segment parameter are matrices; their weights sum to one and are nonnegative on the real unit interval. Verified coefficient spectral norm bounds imply a boundary bound U by the triangle inequality. If K degenerates to a segment or point, the coverage must include that entire set; there is no open planar domain on which to invoke maximum modulus.

For a full-dimensional polygon, for every fixed pair of complex unit vectors u,v of channel dimension, z -> u*R(z)v is a holomorphic scalar polynomial. Maximum modulus on the polygon interior and continuity give |u*R(z)v| <= U on the closed polygon. Taking the supremum over the two vectors yields the spectral operator norm bound. Taking a scalar Rayleigh quotient alone would instead give only a numerical radius bound for a nonnormal channel matrix. The complete Crouzeix–Palencia theorem on A-cI gives ||P[A]|| <= (1+sqrt(2))U; use a verified outward rational multiplier. A constant remainder needs factor 1 by the tensor identity. Factor 2 for arbitrary nonconstant cases remains conditional on the upstream complete theorem and project qualification. Checking this bridge and the small controls is neither a new formal replay nor independent external review.

The experimental polygon screen checks its enclosure, reduction, segment polynomial identities and Gram bounds; it does not furnish a supported serialized polygon certificate with an independent consumer. The six 2x2 controls do not cover degenerate polygon implementations, arbitrary channels or release qualification. Next, preregister a richer frozen set with positive gain budgets independent of computed bounds, including a nontrivial complex-center case, higher degree, and explicit segment/point and geometry omission controls. Compare by identical correctness contract against FLINT before timing.

## Reproduce

At the tested revision, set `PYTHON` to a dedicated Python interpreter with `python-flint==0.9.0`. From that source root run the exact command in [reproduce.txt](reproduce.txt) using Bash and core 0. Regression command:

```sh
PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout 120 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -p 'test_matrix_quotient*.py'
```

Both exited 0. [Preregistration](preregistration.md) · [Exact inputs and outputs](controls.jsonl) · [Regression log](tests.log) · [Host and toolchain](environment.txt) · [Input hashes](input-sha256.txt) · [Manifest](manifest.json). An initial host inventory probe returned nonzero (`lscpu` lacked the CPU topology file in this VM); no tests had run. The recorded execution used `/proc` for that inventory instead.
