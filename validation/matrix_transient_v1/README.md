# Finite matrix transient comparison: verified bounds, adverse baseline result

**The current numerical-range profile showed no advantage over the strong direct-power baseline on these frozen cases.** Both methods passed the finite exact checks. The direct baseline had lower observed median pipeline time in all 12 matrix/horizon pairs, and every nonzero terminal bound was tighter. These results do not satisfy the M4 promotion requirement of a practical advantage over strong baselines.

## Source, population and preserved evidence

The run used public source `249d7d8ca2b99245e58adc2689228e2745230f9d` in a separate worktree. The three experimental matrix implementation files were additionally checked against public source `8b2a8961e7df27fdd19abc3400dd621aa34ed028` and were unchanged. The [protocol](../../benchmarks/mathematics/MATRIX_TRANSIENT_PROTOCOL.md), [fixture](../../benchmarks/mathematics/matrix_transient_cases.json), [runner contract](../../benchmarks/mathematics/matrix_transient_contract.json) and [audit tool](https://github.com/dextune/dexted-dsp/blob/ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599/tools/matrix_transient_audit.py) were frozen before measurement.

The population is four real 2-by-2 represented-binary64 matrices, each at horizons 4, 16 and 64. The 348 matrix/horizon/power points include repeated powers across horizons; there are 260 distinct matrix/power indices. The cases are synthetic controls and counterexamples, not sampled field DSP data.

- [results.json](results.json): every proof, every raw timing, exact bound ingredients, diagnostic SVD values, and source hashes. SHA-256 `7cebe647a59b5942c65ff9deff0af91a5eb39ea60c66e8a6e6524fefac99c5ea`.
- [manifest.json](manifest.json): validated v2 provenance record, `run.status=completed`, exit 0, all input hashes unchanged, declared result present and hashed.
- [stdout.txt](stdout.txt) and [stderr.txt](stderr.txt): unchanged runner logs. Standard error was empty.

The runner observed a clean worktree before creating its output directory (`repository.dirty=false`). The child's `working_tree_dirty=true` records the new output logs already created by that runner. These are different observation points; no source file changed during the experiment.

## Exact checks and what they establish

There were 24 first invocations and 720 warm pipeline observations, with 30 untrimmed observations for every matrix/horizon/method. All certificate consumers accepted their matching outputs. Every serialized proof was deterministic across repetitions. The 72 wrong-horizon, zero-identity-bound and changed-matrix mutations were rejected.

A separate internal reviewer audited the saved archive without rerunning timings or extending the matrix population. The reviewer checked all 12 pair identities, trial coverage, proof hashes and byte lengths, recomputed the medians and nearest-rank quantiles, and matched the manifest/output/source hashes to the frozen public revision. This is an independent internal consistency check, not an external review or a new measurement run.

All 348 generic Fraction matrix powers matched independently derived triangular closed forms. Both bounds at every point passed the separate real 2-by-2 test that `u^2 I - P^T P` is positive semidefinite: **696 exact Gram checks, zero failures**. This establishes the finite upper-bound assertions without using SVD as an oracle. It does not establish universal correctness of the implementation.

Across all 348 power points, the numerical-range bound was strictly looser at 252 points and equal at 96 points; it was tighter at none. The equalities are the twelve identity bounds and the 84 positive powers of the zero control. At the 12 terminal points, there were nine strictly looser bounds and three zero-control ties.

The direct baseline computes the minimum of exact Frobenius squared norm and exact `norm1*normInf`, with an outward rational square root. Its consumer specializes the frozen upper-triangular family, using a separate closed formula. The numerical-range consumer instead checks exact support factorizations and its enclosure. The latter proof also supplies numerical-range information and an all-future sufficient decay criterion. Timings concern the common finite-bound request, not identical additional proof outputs.

## Observed bounds and pipeline times

The following bounds are decimal display approximations; their exact rational encodings are in the result. Times are medians of 30 observations on one shared virtual host. A ratio greater than one means the numerical-range pipeline took longer.

| Matrix | Horizon | Numerical-range upper bound | Direct minimum upper bound | Numerical-range p50, ms | Direct p50, ms | Time ratio |
|---|---:|---:|---:|---:|---:|---:|
| Jordan, off-diagonal 0.9 | 4 | 2.015882 | 0.4585984 | 22.372 | 0.376 | 59.53 |
| Jordan, off-diagonal 0.9 | 16 | 1.173636 | 0.0004399826 | 22.263 | 1.261 | 17.66 |
| Jordan, off-diagonal 0.9 | 64 | 0.1348363 | 6.245475e-18 | 25.651 | 4.713 | 5.44 |
| Jordan, off-diagonal 4 | 4 | 101.1531 | 2.001952 | 18.573 | 0.328 | 56.66 |
| Jordan, off-diagonal 4 | 16 | 7440288 | 0.001953244 | 18.755 | 1.109 | 16.91 |
| Jordan, off-diagonal 4 | 64 | 2.177869e+26 | 2.775568e-17 | 21.708 | 4.307 | 5.04 |
| Normal diagonal | 4 | 0.1508883 | 0.0625 | 19.710 | 0.326 | 60.43 |
| Normal diagonal | 16 | 3.683798e-05 | 1.525879e-05 | 20.058 | 1.003 | 19.99 |
| Normal diagonal | 64 | 1.308748e-19 | 5.421011e-20 | 20.313 | 4.032 | 5.04 |
| Zero | 4 | 0 | 0 | 20.850 | 0.286 | 72.98 |
| Zero | 16 | 0 | 0 | 21.298 | 0.860 | 24.76 |
| Zero | 64 | 0 | 0 | 21.565 | 3.343 | 6.45 |

For the master-plan example with off-diagonal `0.9`, the certified enclosing radius was approximately `0.9559217900303736`. At horizon 64 the numerical-range bound was about `0.1348363`, while the direct bound was about `6.245475e-18`: a terminal-bound ratio of approximately `2.158944e16`. The pipeline medians were 25.651 ms and 4.713 ms. The corresponding p95 values were 34.399 ms and 6.467 ms; p99 values were 37.281 ms and 6.694 ms. The first power has norm greater than one by an exact Gram check. Its float64 SVD diagnostic was approximately 1.1226812, and is not the proof of that assertion.

The numerical-range method returned `sufficient_decay=true` for this example. That flag describes eventual geometric decay because the verified radius is below one; it does not mean every finite reported bound is below one. Its horizon-4 and horizon-16 terminal bounds remained above one.

For the matrix with off-diagonal 4, the diagonal eigenvalues are exactly 1/2, so it is Schur stable. Its exact Rayleigh quotient at `(1,1)` is `5/2`, placing part of its numerical range outside the unit circle. The enclosure radius was approximately `2.5441978285332887` and the method correctly did not establish sufficient decay. At horizon 64 its bound was approximately `2.177869e26`, compared with the direct bound `2.775568e-17`. Failure of this sufficient criterion is not a claim that the matrix is unstable.

For the normal diagonal control, the numerical-range bound retains the factor approximately `1 + sqrt(2) = 2.414213562373096`, while the direct induced-norm bound is exact. For the zero control both bounds are exact at every power, but the numerical-range pipeline still performs its enclosure work. It was not faster in this control.

## Provenance and limits

The validated bounded run began at `2026-11-29T08:11:54.407840+00:00` and completed in 9.410 seconds of runner wall time. It used Python 3.12.14, NumPy 2.3.5, Linux x86-64, one CPU affinity slot and a requested one-thread numerical-library setting. The limits were a 2 GiB address-space cap, 120 CPU seconds per process and 180 wall seconds. Observed whole-process peak RSS was 30,769,152 bytes; this is neither the address-space cap nor a per-method memory comparison.

The host was shared, without an exclusive core, fixed frequency or controlled ambient load. The observed median ratios ranged from about 5.04 to 72.98. They are local engineering observations, not multi-host performance claims. All raw observations, including first calls and high tails, are preserved. With 30 samples the nearest-rank p99 is the sample maximum and does not provide a tail-confidence statement.

The numerical-range serialized proof was also larger in all 12 pairs. This reflects different proof structures and additional enclosure output, and is reported separately from validity and timing.

NumPy SVD values are unverified diagnostics outside timing and all acceptance decisions. The experiment uses the approved Crouzeix–Palencia constant only; it does not use or approve the conditional constant-two manuscript. Internal implementation review and finite exact cross-checks are not an external mathematical review.

## Reproduction and disposition

Check out the public run source in a fresh worktree and execute the documented audit tool with a new output path. The bounded manifest records the exact child command, software versions, inputs and limits. Validate that manifest against the frozen source worktree, rather than silently accepting current-source drift after later development.

The original four evidence files above are unchanged copies of the bounded runner's output. This interpretation was added after the run. The matrix source was not modified or optimized in response to the measurements. Keep the profile experimental: this finite comparison demonstrates correct conservative bounds on the stated cases, while leaving the M4 practical-advantage and external-review requirements unmet.
