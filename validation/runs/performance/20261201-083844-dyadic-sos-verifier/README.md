# Continuous VM performance attempt: exact dyadic SOS verification

**The preregistered VM research gate passed.** Complete proof workflow p50 on the fixed 20-chain batch: 867.342 → 49.648 ms (17.47×); 865.465 → 50.508 ms (17.14×). This is a replacement verifier in an isolated harness, not a claim about the public package, Crouzeix, Exact DFT, or every DSP workload. Source was unchanged.

## What was measured

Five diagnostic passes found p50 stage totals of 12.930 ms producer, 1.347 ms canonical JSON encoding and decoding, and 901.544 ms verification on the positive subset. The observer introduced per-case timer overhead, and the separately instrumented cProfile is explanatory, not a source for speedup ratios. The first diagnostic run selected a missing optional field on a negative report and is preserved with its failing exit (local path redacted). The benchmark uses the corrected setup, fixed before timing.

A and B both regenerate the same proof via the unchanged production producer, encode/decode it, and invoke the respective verifier for the same positive cases. B keeps the existing metadata, input and strict acceptance checks, recomputes the target polynomial with the existing independent exact Fraction algorithm, then transforms it once into integer-scaled Bernstein coefficients. De Casteljau midpoint steps share parent coefficients and use only additions and power-of-two scaling. Coverage is verified with integer endpoints at a fixed common depth. A positive common scale preserves the sign and therefore strict inequalities. The experimental guard falls back to the unmodified verifier beyond 256 leaves or an 8,192-bit input-rational threshold. No wider budget is granted.

| Fresh VM process | Input/contract | A → B median | A → B p95 |
| ---: | --- | --- | --- |
| 1 | 20 source-derived chains | 867.342 → 49.648 ms (17.47×) | 963.448 → 58.453 ms |
| 1 | 3 short controls | 0.360 → 0.252 ms (1.43×) | 0.477 → 0.423 ms |
| 1 | A/A null, 8 pairs | 858.301 → 878.262 ms (0.98×) | 905.865 → 929.398 ms |
| 2 | 20 source-derived chains | 865.465 → 50.508 ms (17.14×) | 902.048 → 53.827 ms |
| 2 | 3 short controls | 0.355 → 0.263 ms (1.35×) | 0.483 → 0.433 ms |
| 2 | A/A null, 8 pairs | 844.267 → 851.727 ms (0.99×) | 918.257 → 901.267 ms |

The full and short lanes each have 30 pairs per process, two paired warmups, alternating AB and BA order, and reversed starting order. A/A null median drift was +2.33% and +0.88%. p95 and p99 are descriptive nearest-rank statistics; the A/A lane has only eight pairs. RSS in isolated lane processes (including interpreter and fixture preparation) was A 32204 KiB, B 32176 KiB, with a 1 MiB gate margin specified before evaluation. This does not establish memory use on unprofiled high-degree or large-cover workloads.

## Verification and remaining risks

71 equivalent decisions (20 source-derived, 3 short and 48 seeded synthetic controls), 644 invalid-proof/negative checks, and 120 coefficient tests against direct exact per-leaf recomputation agreed. Accepted inputs are not an independent sample of production, and the synthetic family intentionally uses pole-zero cancellation. Both candidates consume the same canonical v1 bytes; proofs were not rewritten. The unchanged source suite selected 472 tests with 31 skips; it is not a substitute for candidate qualification.

Do not integrate this harness as production. A future separately implemented candidate must qualify large-degree/deep/wide cover behavior, bounded memory with uncommon manifests, external cross-host replication, and full API/ABI and native platform testing as relevant. Keep the direct Fraction verifier as an oracle or fallback. No GitHub Actions, package release or source modification.

## Reproduce

Tested public revision 2763006651f27b7161cadb2225d2e5d0bd10bc0f, source tree e1f8d26e832eaa04d7e2117899c0d9786195cdf3, started 2026-12-01T08:38:44Z UTC. Set PYTHON to the pinned VM interpreter and EVIDENCE to the absolute archive path, then run from the tested repository root:

    sha256sum -c "$EVIDENCE/source.sha256"
    export PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
    for lane in preflight 0 1 rss-a rss-b; do
      timeout 125 taskset -c 0 "$PYTHON" "$EVIDENCE/bench.txt" "$EVIDENCE" "$lane"
    done
    timeout 80 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -v

[Preregistration](preregistration.md) · [summary](summary.json) · [pass 1 raw](bench-0.jsonl) · [pass 2 raw](bench-1.jsonl) · [differential checks](bench-preflight.jsonl) · [profile](profile.log) · [environment](environment.txt) · [manifest](manifest.json) · [documentation checks](docs-check.log).

[Complete unchanged-source regression log](tests.log.gz) (gzip).
