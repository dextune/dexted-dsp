# Compact transport archive — internal cross-review

## Outcome

The saved-data review passed for source `ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1`. All 37 frozen cases, 2,220 measured observations, 74 first calls and 370 warmups are present. No new transport timing observations were collected. This is a separate internal project review; it does not constitute external mathematical approval or an independent-host reproduction.

The aggregate wire total is **37,969 JSON bytes → 19,529 compact bytes**, a **48.565935% reduction**. The frozen 70% target remains unmet. Compact per-case p50 is slower in **37/37 cases**, with compact/JSON ratios from **1.030748 to 3.894422**. The corresponding p95 and p99 counts are 31/37 and 25/37; these 30-sample tail quantiles are descriptive and do not establish a latency SLO. All 37 compact frames are smaller; only two individual cases meet 70% reduction.

The byte total sums one retained proof per case. Its percentage is `1 - sum(compact bytes)/sum(JSON bytes)`, the ratio of mean sizes, rather than the mean of case percentages. The whole population remains in the denominator.

| Original status | Cases | JSON bytes | Compact bytes | Reduction |
|---|---:|---:|---:|---:|
| certified | 31 | 33,175 | 16,485 | 50.308968% |
| condition_failed | 5 | 4,040 | 2,568 | 36.435644% |
| denominator_not_schur | 1 | 754 | 476 | 36.870027% |
| unknown | 0 | — | — | — |

No UNKNOWN case occurs in this measured corpus. Rejection rows time the strict-PASS consumer returning false; independent rejection-witness validation occurs outside that timed boundary. The review checked all six rejection witnesses separately.

## Checks performed

- Matched all 31 recorded source files against both public-source Git blobs and the review checkout; checked the complete source manifest and fixed fixture digest.
- Independently parsed every compact header and bounded zlib stream, checked exact original JSON bytes and SHA-256, and compared the public decoder result.
- Reconstructed caller coefficients, precision, threshold and input digest from the frozen fixture. Rechecked all 31 PASS and six rejection claims with the separate rational consumers.
- Checked every observation result, wire/JSON byte length and hash, positive integer time, method membership, trial ID and warmup count.
- Recomputed rank interpolation using exact rational arithmetic; a tolerance of 1e-12 ms absolute / 2e-15 relative applies only to the saved floating-point millisecond display. Mathematical certificate checks use exact arithmetic.
- Recomputed all byte and status aggregates; checked the standalone summary against the full archive.
- Confirmed that the original compressed archive and standalone summary hashes were unchanged after review.

## Mutation checks

All **12** temporary mutated archives were rejected: empty source manifest, false source hash, false source revision, dropped timed sample, dropped warmup, forged PASS witness, forged rejection witness, wrong input digest, false approval, zero elapsed time, corrupt quantile and corrupt aggregate. The three proof mutations were re-encoded with consistent frame hashes, lengths and byte aggregates; their rejection reached the mathematical/input consumer instead of relying on a stale transport checksum. Original evidence was never modified.

## Provenance and reproduction

Measured archive: `proof-transport-ac11e6-v1.json.gz`. Its compressed SHA-256 is `70c2630289956c4e309882a7cef51b557a9850177653713b732b13250bbc1f2b`; its raw JSON SHA-256 is `27402d353f12eb9884b7a808fc9a23ce166b853c892e81ebb07f2ad990912165`. The standalone summary SHA-256 is `a5e08c793aa7aa313a04361f78dc8d014bb3913fefb1f1b7a263ab4c5e983b6c`.

Machine-readable checks, all 37 per-case comparisons and mutation rejection reasons are in [the review result](2026-11-29-proof-transport-crossreview.json). [The v2 manifest](2026-11-29-proof-transport-crossreview.manifest.json) records an observed audit execution with 35 input hashes before and after, exit status zero and the review result digest. It passed the installed computation-audit manifest validator. Manifest paths are relative to the original containing workspace; the repository worktree is identified inside the manifest.

The [reusable review script](https://github.com/dextune/dexted-dsp/blob/ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599/tools/review_proof_transport_archive.py) is pinned to the measured source. Run it with the measured source files unchanged and a new output path:

```sh
PYTHONPATH=src python tools/review_proof_transport_archive.py validation/proof_transport_v1/20261129-ac11e6.json.gz --summary validation/proof_transport_v1/20261129-ac11e6.summary.json --output /tmp/new-proof-transport-review.json
```

This review used the `mathbox:computation-audit` checklist. It establishes consistency and the specified finite acceptance checks for this archive. It awards no mathematics score or release gate, and it does not cover network I/O, worker supervision, RSS, authentication or broader proof populations.
