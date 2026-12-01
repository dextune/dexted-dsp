# RP-A02: Matrix-valued affine-Hermitian strict-cap controls

Checked normal-matrix geometry closed all 12 strict positives in 12 candidate-frozen synthetic pairs. It closed 12 targets that neither established general bound closed. Exact direct FLINT closed the same 12. There were no false accepts and no production change or timing claim.

| Cohort | Distinct pairs | Cap tuples | Exact direct FLINT | Established radial | Established polygon | Checked factor 1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Designed controls | 2 | 4 | 1 | 0 | 0 | 1 |
| Candidate-frozen synthetic | 12 | 36 | 12 | 0 | 0 | 12 |

The new cohort combines six noncommuting linear symbols and six quadratic interior peaks, with dyadic rotations, phases and offsets. Each pair has targets immediately below, at, and immediately above its analytic norm. Drivers and protocol were hashed before fixture generation. These are selected known-answer families, not blind or representative field data.

## Exactness and negative controls

For D=|d|² and K=conj(d)(A-cI), exact Hermiticity and PSD of rDI±K imply A=cI+dH for Hermitian H with spectrum in [-r,r]. Diagonalizing H yields blocks P(c+dλ), also for noncommuting coefficient matrices. On either half interval the Bernstein weights are nonnegative and sum to one, so the largest coefficient matrix norm is a valid cap. Independent polynomial identity and coefficient-cap checks support the result. The FLINT oracle matches Kronecker powers and Horner entrywise and uses exact leading real Gram minors for a strict cap.

In the designed Pauli case, the two blocks (12Z±5Y)/64 square to 169I/4096, giving norm 13/64. Exact caps 51/256 and 52/256 fail; 53/256 passes. The termwise bound 17/64 misses the positive target. A false half-width is rejected. The same-spectrum nonnormal impostor cannot use this route. Across the admitted pairs all 39 zero-direction, perpendicular-direction and false half-width claims were refused. Endpoint-only caps would falsely accept 12 generated target tuples. A bound not closing a target is inconclusive, not a failure verdict.

Conditional factor-2 lanes remain separate: 0 extra radial and 0 extra polygon strict targets in the generated cohort versus their corresponding established bounds. The result does not authorize either conditional path in production.

## Reproduce

Tested public revision 4215ba0c35adeb3ec61a380a89718496f31d27d9 (tree 362e684e50a295739b3d5e4e81def1e96127544e), actual UTC start 2026-12-01T08:15:00Z. Set PYTHON to an absolute Python 3.12 interpreter with python-flint 0.9.0, EVIDENCE to the absolute archive path, then run from the tested repository root:

    sha256sum -c "$EVIDENCE/source.sha256"
    (cd "$EVIDENCE" && sha256sum -c frozen.sha256 && sha256sum -c fixture.sha256)
    bash "$EVIDENCE/reproduce.txt"

All generator and test processes exited zero; 106 focused regressions passed. The progression gate permits independent research wire-consumer design, not production adoption. No native build, timing, external review/replication or Actions run.

[Protocol](preregistration.md) · [Fixture manifest](fixtures.json) · [Raw results](results.jsonl) · [Summary](summary.json) · [Manifest](manifest.json) · [Tests](tests.log) · [Tenth-checkpoint review](tenth-checkpoint-review.md) · [Documentation validation](docs-check.log).
