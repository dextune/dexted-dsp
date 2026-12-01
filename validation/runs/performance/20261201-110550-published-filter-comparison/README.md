# Current Python SOS verifier: published filter comparison

Tested GitHub main `4eb5d0e3802e71015e2eac203a34ea0222330c66`. This is a documentation and evidence checkpoint: no package code or public API change.

## Matched latency

Median and 95th percentile in milliseconds for the **entire workload**. Each row shows previous → current. Proof generation and JSON serialization/deserialization are shared, and both recheck all positive proofs. The prior/prior row deliberately compares the same implementation against itself.

| Lane | Pairs/run | Run 1 p50 | Run 1 p95 | Run 2 p50 | Run 2 p95 |
| :-- | --: | --: | --: | --: | --: |
| batch | 20 | 856.61 → 51.84 | 900.06 → 55.95 | 861.99 → 51.02 | 892.30 → 57.83 |
| beocreate | 15 | 836.70 → 48.94 | 880.52 → 52.63 | 836.52 → 49.99 | 864.41 → 53.75 |
| webrtc | 30 | 17.44 → 1.44 | 18.06 → 1.53 | 18.24 → 1.50 | 19.16 → 1.82 |
| presets | 30 | 4.79 → 0.812 | 5.21 → 0.907 | 5.10 → 0.820 | 5.67 → 1.03 |
| prior-control | 6 | 844.24 → 850.00 | 854.12 → 873.59 | 920.56 → 888.07 | 931.72 → 943.49 |

The 20-chain batch is the **same exposed cohort** used in the previous integrated benchmark, run again in two fresh pinned processes. The separate family timings and the five miniDSP/CamillaDSP policy checks show why the batch speedup should not be generalized to a single short filter. The shortest workload includes both passes and rejections. No new memory measurement; see the previous integrated run for RSS. Controls measure noise, not speedup.

## Decision checks

The same represented coefficients and test caps go to the current verifier path, the archived previous verifier, the separate exact SymPy root-counting implementation, and two SciPy sampling grids. The current path rechecked all 28 positive proofs; all six exact rejections and all positive decisions matched the reference. No unknowns. A coarse-grid false pass is a sampled estimate below the cap paired with an exact non-pass.

| Family | Policy checks | Verified / rejected | Coarse false passes | Dense false passes |
| :-- | --: | --: | --: | --: |
| Beocreate | 17 | 16 / 1 | 0 | 0 |
| CamillaDSP | 2 | 1 / 1 | 0 | 0 |
| Synthetic | 9 | 7 / 2 | 1 | 0 |
| WebRTC | 3 | 2 / 1 | 1 | 0 |
| miniDSP | 3 | 2 / 1 | 1 | 0 |

The grids include DC and Nyquist. The dense grid made no decision errors on this cohort; its peak estimates are not certified bounds. One coefficient export or policy is a case, not a device or a deployment. We did not execute the vendor applications or test hardware. The CamillaDSP 44.1 kHz Free fixture has an exact peak of 213445411614377/190233423341657 (about 1.1220184543) under the recorded binary64 coefficients. The installed CLI certified and rechecked cap 1.125, rejected strict cap 1, and refused replay of the higher-cap proof under the lower cap. The miniDSP variants independently exercised two successes and one rejection. The Linux supervised worker verified its example while returning no deployment permission.

## Reproduce

From the repository root, with NumPy 2.3.5, SciPy 1.17.0, SymPy 1.14.0, and python-flint 0.9.0 available to the decision interpreter, assign the containing run directory to `EVIDENCE`. CPU 0 was pinned; adapt the CPU and the driver's affinity check only if your host requires it, and report that difference.

```bash
export PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
SYMPY_GROUND_TYPES=flint taskset -c 0 python3 "$EVIDENCE/compare.txt" decision
for rep in 0 1; do
  taskset -c 0 python3 "$EVIDENCE/compare.txt" "$rep"
done
taskset -c 0 bash "$EVIDENCE/install.sh" "$EVIDENCE"
python3 "$EVIDENCE/render.txt" "$EVIDENCE"
```

The first decision attempt timed out with the default Python rational backend; the successful retry used SymPy's FLINT ground types and the same exact root-count logic. The initial offline install succeeded, but its smoke driver failed to parse due to a missing parenthesis. The first outputs and exits are kept; the fixed driver then completed. Build logs only redact temporary/local path prefixes. No GitHub Actions, native benchmark, or non-Linux qualification.

[Protocol](protocol.md) · [Summary](summary.json) · [Cases](decision.jsonl) · [Raw 1](0.jsonl) · [Raw 2](1.jsonl) · [Installed CLI](installed.jsonl) · [Manifest](manifest.json)
