# Independent v1 verifier performance · Dexted DSP 0.05

This manual run compares 0.05 with main at 857046ca2d386c0d9b71f43c787027a71309d3ac on the same Linux VM. It uses 36 public AutoEq coefficient representations and 100 analytic inputs from the [0.04 checkpoint](../../adoption/20261203-024323-portable-proof/README.md). The public inputs include ten verified approvals.

| Matched measurement | 0.04 | 0.05 |
| --- | ---: | ---: |
| Public approved gate p50 | 6.99 ms | 3.14 ms |
| Public approved gate p95 | 11.63 ms | 4.07 ms |
| Public independent verifier p50 | 4.93 ms | 1.13 ms |
| Public independent verifier p95 | 6.72 ms | 1.68 ms |
| Analytic approved gate p95 | 13.02 ms | 3.79 ms |
| Full sweep of 136 in-process checks | 745 ms | 571 ms |

Public gate p95 fell 65% and independent verifier p95 fell 75%. Timing excludes process startup and fixture preparation. Independent verifier timing starts from a parsed proof, and the gate measurement includes construction and serialized rechecking. All timings include the same policy and proof limits. VM timing varies between attempts. The same-version control gate p95 was 9.45 ms versus 7.61 ms for 0.04 on both sides, while the corresponding gate medians were 5.30 and 5.22 ms. The comparison above uses the final paired 0.04 and 0.05 run.

All 136 decisions, producer and consumer states, input digests and canonical certificate digests matched the baseline across the paired blocks. There were 50 verified approvals, 76 definite rejections and ten resource-limited decisions. The legacy checker keeps its 32-section approval limit. Native build support and the scope of the mathematical guarantee are separate from this performance change.

## Iterations

| Candidate | Matched public gate p95 | Matched independent verifier p50 | Observation |
| --- | ---: | ---: | --- |
| A · Bounded dyadic reconstruction | 8.31 → 3.89 ms | 4.02 → 1.19 ms | The original profile spent most of its time rebuilding the gap polynomial with Fraction arithmetic. The replacement constructs the same sign problem with scaled integers. |
| B · Exact midpoint traversal | 5.10 → 4.78 ms | 1.21 → 1.00 ms | Using mapped integer addition removes Python generator overhead in the midpoint recurrence. The mixed-outcome sweep in this pairing increased from 501 to 509 ms. |
| C · Bounded degree tables | 3.77 → 3.31 ms | 0.89 → 0.84 ms | Reuse only degree-dependent integer factors. Verifier p95 moved from 1.46 to 1.63 ms in this pass. |
| C · Confirmation | 3.70 → 2.86 ms | 0.92 → 0.70 ms | A second pairing confirmed the gate and checker gains. Verifier p95 moved from 1.78 to 1.61 ms. |

Each pair has its own baseline. The rows should not be added to derive the release improvement. The source diffs for the isolated iterations are recorded alongside the raw timings. Apply the zero-context diffs in the order dyadic, midpoint, and transform with git apply --unidiff-zero against the baseline checkout.

For ordinary binary64 inputs, each SOS denominator divides the common per-section power-of-two denominator used for that section. The independent verifier expands the magnitude polynomial from the represented numerator and denominator, then composes them with the caller's squared gain. The scaled gap differs from the Fraction gap by a strictly positive power of two. Its sign and degree are invariant under that scale. The verifier still validates the witness structure and recomputes the sign of its Bernstein controls. Exact midpoint subdivision uses the same integer sums as before. The memoized factors depend solely on polynomial degree and the cache is capped at eight entries.

Coefficients outside the bounded reconstruction window and covers above the shared traversal limit retain the Fraction path. Regression tests compare the reconstruction against the independent Fraction reference, including cancellations, extreme scales, strict boundaries and depth 128. Producer code, certificate schemas, and proof limits are unchanged.

## Replay

Use the baseline checkout and the pinned AutoEq and Python dependencies from [the deployment protocol](../../../../benchmarks/competitive/deployment-replacement-protocol.md). See [the paired measurement protocol](../../../../benchmarks/competitive/v1-verifier-protocol.md) for timing boundaries and acceptance criteria.

```bash
git clone https://github.com/dextune/dexted-dsp.git /tmp/dexted-04
git -C /tmp/dexted-04 checkout 857046ca2d386c0d9b71f43c787027a71309d3ac
python -m pip install ./src/python -r benchmarks/competitive/deployment-requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/runners/v1_verifier_compare.py --baseline /tmp/dexted-04 --autoeq ../autoeq --output /tmp/v1-verifier-results.json --profile
```

The verifier benchmark retains per-case outcomes, canonical certificate hashes and raw timing blocks in compressed JSON. The first-use run, wheel/sdist checks, installed-package tests and runtime replays have separate logs. The Linux replay exercises the existing host scalar CMSIS-DSP and file-based CamillaDSP paths. First-use logs describe automated trials with local wheels.


## Installed validation

The wheel passed 311 tests with four environment-dependent skips. Five native CTests, both installed CMake consumers and the 12 documentation smoke scenarios passed. The wheel and source distribution installed in clean local environments. Five local-wheel startup trials produced a median first result of 4.02 seconds. CamillaDSP and CMSIS-DSP replay outputs were checked again with the installed 0.05 wheel. Historical documentation layout and archive-link checks remain unresolved. This changeset introduced no new missing local targets.
