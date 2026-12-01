# Validation evidence (historical)

These records document earlier **local** checks and must not be confused with GitHub Actions or independent mathematical certification. Existing log/JSON contents are preserved byte-for-byte across this reorganization.

| Dataset | Location | What it covers |
|---|---|---|
| Initial v0.1.0 records | [runs/v0.1.0/](runs/v0.1.0/) | Original Python/C++ checks, generated wheel, CMake integration, benchmark run, sanitizer and earlier comparison logs |
| Documentation refresh | [docs_refresh/](docs_refresh/) | Four-language consistency, packaging and re-run documentation checks |
| Rebranding review | [rebrand/](rebrand/) | Dexted DSP renaming, package rebuild and regression records |
| miniDSP FL12 exploratory regression | [minidsp_fl12/](minidsp_fl12/) | One field-reported filter, three coefficient representations; no hardware validation or production-corpus inclusion |
| Beocreate v11 exploratory qualification | [beocreate_banks/](beocreate_banks/) | Vendor-shipped coefficient banks replayed offline; no hardware validation or production-corpus inclusion |
| WebRTC AudioProcessing high-pass exploratory qualification | [webrtc_highpass/](webrtc_highpass/) | One upstream filter family at three source sample rates and an exploratory strict unity cap; no deployment validation |

Key original run: [benchmark_run.log](runs/v0.1.0/benchmark_run.log) · [original summary](runs/v0.1.0/summary.json) · [documentation summary](docs_refresh/summary.json) · [rebrand tests](rebrand/core-tests-final.log).

**Do not overwrite the original benchmark artifacts.** New scheduled attempts belong in unique, UTC-dated suite directories following the [run contract](../AGENTS.md#scheduled-run-contract). The authoritative frozen timing table is [benchmarks/results/benchmark.json](../benchmarks/results/benchmark.json).

## Dot VM research checkpoints

| Date (KST) | Evidence | Result |
|---|---|---|
| 2026-12-01 09:15 | [RP-A02 VM baseline](runs/crouzeix/20261201-001500-vm-baseline/README.md) | 106 tests passed; 14 exposed cases replayed; zero new strict target passes |
| 2026-12-01 10:15 | [RP-A02 application bridge](runs/crouzeix/20261201-011329-matrix-bridge-controls/README.md) | Six exact controls; polygon recovers 2/6 versus disk 0/6; no additional factor-2 passes; 106 tests pass |
| 2026-12-01 11:15 | [RP-B01 exact convolution](runs/exact-dft/20261201-021400-integer-convolution-feasibility/README.md) | 15 exact transform matches, 7 safe refusals; zero timing trials |
| 2026-12-01 12:15 | [RP-B01 source-corpus coefficient growth](runs/exact-dft/20261201-031751-source-corpus-coefficient-growth/README.md) | 346 exact products matched on 20 source-derived chains; zero fit the wider prime |
| 2026-12-01 13:15 | [RP-A02 complex and degenerate controls](runs/crouzeix/20261201-042134-degenerate-enclosure-controls/README.md) | 2/7 strict passes for both bounds versus 4/7 direct FLINT; 106 regression tests passed |
| 2026-12-01 14:15 | [RP-A02 checked affine-Hermitian controls](runs/crouzeix/20261201-051255-affine-hermitian-controls/README.md) | Four strict passes versus zero with the general bounds; same four direct FLINT passes; nonnormal claim refused |
| 2026-12-01 15:15 | [RP-B01 exact content normalization](runs/exact-dft/20261201-061819-content-normalization/README.md) | 346 exact products; no added prime coverage, unchanged v1 proof bytes for all 20 chains |
| 2026-12-01 16:15 | [RP-B01 paired exact SOS multiplication](runs/exact-dft/20261201-071820-paired-sos-multiplication/README.md) | Same 346 products and 20 reports; end-to-end p50 changes -0.05% and +0.20%; below the 5% gate |
| 2026-12-01 17:15 | [RP-A02 matrix-valued affine-Hermitian controls](runs/crouzeix/20261201-081500-matrix-valued-affine-holdout/README.md) | 12 strict positives; 12 missed by both established general lanes; [tenth-checkpoint review](runs/crouzeix/20261201-081500-matrix-valued-affine-holdout/tenth-checkpoint-review.md) |
| 2026-12-01, continuous VM run | [Exact SOS verifier prototype](runs/performance/20261201-083844-dyadic-sos-verifier/README.md) | Full workflow p50 867.342 → 49.648 ms (17.47×); 865.465 → 50.508 ms (17.14×); research only |
| 2026-12-01, continuous VM run | [Integrated Python v1 SOS verifier](runs/performance/20261201-090959-integrated-sos-verifier/README.md) | Full workflow p50 868.592 → 52.557 ms (16.53×); 894.727 → 52.691 ms (16.98×); source and installed package verified |
| 2026-12-01, continuous VM run | [Published-filter comparisons](runs/performance/20261201-110550-published-filter-comparison/README.md) | Same 20-chain workload: 16.52–16.90× p50; 34 exact decisions matched and 10 installed CLI checks |
| 2026-12-01, continuous VM run | [External SOS verification](runs/performance/20261201-112302-external-verifier-comparison/README.md) | 66/66 matched, 0 unresolved; SciPy and exact FLINT baselines; two pinned runs |
| 2026-12-01, continuous VM run | [Scale and preset validation](runs/performance/20261201-113309-scale-and-preset-validation/README.md) | 9,680/9,680 exact matches, 4,085 proofs rechecked; up to 32 SOS sections |

## Documentation replays

- [miniDSP FL12 pinned-checkout replay](runs/case-replay/20261201-034855-minidsp-fl12-archive/README.md): archived case reproduced on the Dot VM. Three exact verdicts, both positive proof reverifications and all saved numerical observations matched. Not a new research checkpoint.

- [Hidden-peak installation smoke test](runs/case-replay/20261201-055751-hidden-peak-install/README.md): the documented checkout-root path installed cleanly and reproduced the expected rejection. Not a new research checkpoint.

## Legacy benchmark paths

New results use `validation/runs/<suite>/YYYYMMDD-HHMMSS-<title>/` (UTC). The [benchmark launcher](../dev/tools/benchmark/run_evidence.py) creates each uniquely named run; see the [benchmark index](../benchmarks/README.md) for current runners. Do not add new loose files directly under `validation/runs/` or a suite.

The [original v0.1.0 reports](runs/v0.1.0/summary.json), [locked general benchmark](../benchmarks/results/benchmark.json), [competitive results](competitive-exact), [numerical pilot](../benchmarks/numerical/numerical-pilot-locked.json), and other previously named evidence directories stay at their original paths. The v0.1.0 folder accepts only its existing archive members. Older reports retain their tested code paths; replay from their pinned Git revision for exact reproduction. No historical timestamps were fabricated.
