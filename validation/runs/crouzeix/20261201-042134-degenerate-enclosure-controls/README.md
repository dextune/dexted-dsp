# RP-A02: Complex-center and degenerate-enclosure controls

Scheduled for 2026-12-01 13:15 KST. Executed at 04:21:34 UTC on the Dot VM,
pinned to public revision `96b0be31a76c02d209511657ed12b6cc3c4ddd6c`.
Candidate code unchanged. Seven new synthetic, internally authored
candidate-frozen cases. The strict target of 1/4 was fixed before execution.

## Result

| Bound | Established factor | Conditional factor 2 |
|---|---:|---:|
| Radial quotient | 2/7 | 2/7 |
| Polygon, four subdivisions per edge | 2/7 | 2/7 |
| Exact direct FLINT with analytical cross-check | 4/7 | Not applicable |

Both experimental geometries pass the same two full-dimensional cases.
Across the four quadratic Jordan cases, the polygon bound is about 20.8%
smaller than the radial bound at the same factor; it is larger for the
non-normal two-channel case. Geometry and factor 2 add **zero** strict passes
at this target. Two comparator results equal the target and do not pass.
The previous six-case VM experiment found two additional polygon passes,
also with zero additional factor-2 passes. The populations, targets and VM
CPU profiles differ; do not pool or infer speed from either.

Exact FLINT power and Horner tensor evaluations agree on every case. Gram
checks accept each analytically known norm and reject a 1/1024 smaller
threshold. The analytical norms are respectively the single nonzero entry
of the squared weighted shift (weight squared), the single nonzero tensor
entry (1/4), the point value (1/8), and the largest absolute diagonal entry
(3/16). The enclosure check accepted the correct point and horizontal
segment forms, rejected each of seven missing-support and seven
missing-vertex mutations, and the Bernstein identity check rejected a
coefficient mutation. All 106 focused quotient regression tests passed.

## Why the two remaining cases matter

The point and segment are strict passes under direct FLINT but not under
either enclosure bound. For the point, the characteristic quotient of
`A = c I` leaves a nonconstant symbol even though evaluation at the sole
spectral point is sufficient. The established upper is about 0.301777;
the conditional upper is **exactly** 1/4 and cannot pass. The segment
upper is about 0.452665, or 3/8 conditionally, versus exact 3/16.

The next candidate to preregister is a **checked normal-matrix path**, not
an unconditional factor-2 change. For a scalar matrix, independently
check entrywise `A = c I` and bound the single channel matrix `P(c)`.
For an affine Hermitian segment, independently check `A = c I + d H`
with nonzero complex `d` and exact Hermitian `H`. The unitary
diagonalization of `H` turns the tensor polynomial into a block diagonal
operator with channel blocks `P(c + d λ)`; the bound for those blocks
uses factor 1 on a checked spectral enclosure. This is a proposed
application, not an implemented or serialized consumer. The method must
reject nonnormal impostors. For arbitrary polygons the established
Crouzeix–Palencia bound remains the safety baseline.

No timing trials, formal replay, external review, independent serialized
polygon consumer, deployment validation or production change.

## Reproduce

At the tested revision, from the repository root, set `PYTHON` to Python
3.12 with `python-flint==0.9.0` and use Bash on a host with CPU 0 allowed.
Retrieve the evidence files from the commit publishing this report, not
the earlier tested revision. Run [the frozen command](reproduce.txt), then:

```sh
PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  timeout 150 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -p 'test_matrix_quotient*.py'
```

[Preregistration](preregistration.md) · [Exact records](controls.jsonl) ·
[Regression log](tests.log) · [Environment](environment.txt) ·
[Candidate hashes](candidate-inputs.sha256) · [Manifest](manifest.json)
