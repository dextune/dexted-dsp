# RP-A02: Checked factor-1 screen on a line

Scheduled checkpoint: 2026-12-01 14:15 KST. Actual VM start:
2026-12-01 05:12:55 UTC. Tested unchanged production and research code
at `ca44a8ee28bc23b4d4da869c154930f91f833878`. Only the test harness
in this evidence bundle implements the candidate check.

| Matrix and strict cap | Established radial / polygon | Checked factor-1 | Exact direct FLINT |
|---|---|---|---|
| Previously exposed scalar point, 1/4 | No pass / No pass | Pass, bound 1/8 | Pass |
| Previously exposed horizontal segment, 1/4 | No pass / No pass | Pass, bound 3/16 | Pass |
| Rotated quadratic, 5/64 | No pass / No pass | No pass, bound 5/32 | Fail |
| Same rotated quadratic, 85/512 | No pass / No pass | Pass, bound 5/32 | Pass |
| Same-spectrum nonnormal impostor, 85/512 | No pass / No pass | Refused, structural check fails | Fail |
| Rotated non-diagonal Hermitian case, 1/2 | No pass / No pass | Pass, bound about 0.395285 | Pass |

The screen recovered four strict passes versus none under either established
bound on these specific inputs. FLINT direct also passed the same four.
This is six matrix-polynomial-cap tuples from five distinct pairs, not six
independent samples. Two pairs were selected deliberately from the prior
run's missed strict passes. The other pairs are new designed controls, not
an external or blind holdout. Do not pool counts with the earlier seven-case
run or infer a field pass rate, general advantage, or a speedup.

## What prevented false passes

For the scalar case, check every entry against the claimed scalar matrix
and bound the coefficient matrix evaluated at that single point. For the
affine case, put `D = |d|^2 > 0` and `K = conj(d) (A - cI)`. Exact
Hermiticity of `K` gives `A = cI + d(K/D)` with `K/D` Hermitian.
Exact PSD checks of `D I ± K` put the spectrum of `K/D` in `[-1,1]`.
A unitary transformation then gives blocks `P(c + d λ)`. The largest
block norm bounds the tensor operator with factor 1 on this checked class.
This is an application of the spectral theorem, not a stronger general
Crouzeix constant. The screen checks the two half-intervals via exact
Bernstein coefficient identities and checked coefficient norm bounds.

The rotated segment has four vertices in the existing fixed-direction
enclosure. Requiring a two-vertex polygon would miss this case. The sample
quadratic has zero at both endpoints and a true interior peak of 5/32,
so endpoint-only sampling would falsely pass the 5/64 cap. At 85/512 the
normal matrix passes but the same-spectrum nonnormal impostor fails the
independent exact direct decision and is refused by the structure check.
Zero directions, perpendicular forged directions, and false half-width
intervals were rejected on each applicable tested tuple. FLINT powers
and Horner agree entrywise; the exact strict comparison uses positivity
of successive leading minors of the real Gram gap.

## Reproduce and next action

At the tested revision, obtain the archived command from this evidence
commit. Set `PYTHON` to an interpreter with Python 3.12 and
`python-flint==0.9.0`; use a host where CPU 0 is allowed. From the repo root,
run [the frozen command](reproduce.txt), then:

```sh
PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  timeout 150 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -p 'test_matrix_quotient*.py'
```

Both commands exited zero; 106 regression tests passed. There were zero
timing trials. Independent serialized verification, representative corpus
coverage and performance remain open. Keep the general established bound
and do not enable conditional factor 2. Next, preregister a larger frozen
set with matrix-valued symbols, wider intervals and borderline targets
before designing an independent wire consumer.

[Preregistration](preregistration.md) · [Exact records](controls.jsonl) ·
[Regression log](tests.log) · [Environment](environment.txt) · [Manifest](manifest.json).
