# Verified deployment handoff · Dexted DSP 0.07

The [example](../../../../examples/20261203-verified-deployment-handoff/verified-deployment-handoff.md) records two paths executed on Linux x86-64 with CamillaDSP 3.0.1 and CMSIS-DSP 1.17.0.

- The public HD 560S and HD 599 presets ran on distinct channels with different filter order and gain placement. The left channel was initially rejected and the right approved. The edited left channel passed, both detached proofs verified, and the corrected engine output matched the independently assembled SciPy channel models to a maximum absolute difference of 3.10e−14 over 12,000 stereo frames.
- For the ATH-M50x F32 header, the example build verified the binary coefficient bundle against its caller policy and pinned digest. It staged only header bytes matching the trusted export and pinned hash. The changed coefficient bytes, two edited-header attempts, a policy change, and the earlier approved header were refused. The accepted header then compiled and ran against the vendor's scalar implementation on 4,096 samples. Existing Q15 and Q31 positive and negative cases ran again. [Replay results](installed-replay.json)

The v1 checker still approves at most 32 sections. A 33-section positive claim returned exit 3 without replacing the existing header. A definite unity-gain equality under a strict ceiling returned exit 1. These are separate conditions in the [runtime tests](regression.log).

## Expanded public comparison

All four methods agreed with the exact reference on all 60 public inputs. The 42 inputs retained from 0.06 also matched coefficient hashes and verdicts. On the designed controls the exact Dexted gate matched 6/6.

| Decision method | Public p50 / p95 | Designed false approvals | Designed unknowns |
| --- | ---: | ---: | ---: |
| SciPy, 512 intervals | 0.694 / 1.149 ms | 2 | 0 |
| SciPy, 16,384 intervals | 4.868 / 7.680 ms | 2 | 0 |
| python-control with Slycot | 2.238 / 4.225 ms | 0 | 1 |
| Dexted 0.07 with serialized proof recheck | 0.505 / 1.703 ms | 0 | 0 |

Each method received the same coefficients and strict ceiling. Fifteen pinned public presets were represented at 44.1 and 48 kHz in F32 and Q15. Six additional designed controls specify boundary and off-grid behavior. SymPy provided the independent exact reference. The trials were warmed, interleaved and limited to one logical CPU. The times omit quantization, I/O, process startup and the exact reference. [Per-case inputs, decisions and timings](expanded.json)

## Startup and in-process checks

| Paired measurement | 0.06 | 0.07 |
| --- | ---: | ---: |
| Fresh CLI p50 | 70.32 ms | 53.02 ms |
| Fresh CLI p95 | 90.54 ms | 65.48 ms |
| Peak child RSS, maximum of 30 trials | 14,848 KiB | 13,440 KiB |
| Warm public approval p95 | 1.658 ms | 1.450 ms |
| Warm sweep, 136 cases | 180.63 ms | 176.61 ms |

The startup benchmark ran 30 alternating pairs on one logical VM CPU, with subprocess creation, file parsing, proof construction, independent replay and JSON reporting included. The approved input is the checked-in compensating cascade. Both installed wheels emitted byte-identical output. The in-process run measured 136 frozen inputs and retained all decisions, proof states and canonical certificate hashes. The latency change being optimized was import and CLI startup. The warm movement is observed timing variation on this host, with no arithmetic changes or general tail-latency claim. [Fresh-process samples](cold.json) · [Paired in-process samples](paired.json.gz)

## Research

The [exploratory Crouzeix comparison](crouzeix.json) used three public SOS cascades, their transposed direct-form II states and matrix powers at steps 1, 8 and 32. An exact rational rectangle for each numerical range comes from row-sum bounds on the Hermitian parts. The squared bound uses a rational upper value for the [Crouzeix–Palencia constant](https://arxiv.org/abs/1702.00668). This enclosure proved zero contractions in nine comparisons. Its upper values were approximately 2.53 to 1.79e13 times the direct binary64 norm estimates. Median exploratory computation times were about 1.93 ms for the enclosure and 0.089 ms for the direct numerical estimate. The direct estimates have no interval-error bound here. The first experiment failed at Python's decimal integer formatting limit and was repeated with exact hexadecimal numerators and denominators. [Initial log](crouzeix-first.log)

The prior exact four-bin DFT and repeated-pole checks also reran. Exact grid values do not establish a strict inequality between grid points. Neither research computation changes the release predicate. [Math replay](math.log)

## Reproduce

Set up the pinned upstream inputs and runtime binaries using the [0.06 replay commands](../20261203-081937-verified-headphone-eq/README.md#reproduce-on-linux-x86-64). Use the 0.07 checkout and install its wheel. Keep generated files outside the repository. Use new output paths.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python benchmarks/competitive/runners/deployment_replay.py --public-q31 --handoff \
  --autoeq "$work/autoeq" --cmsis "$work/cmsis" --camilla "$work/camilla/camilladsp" \
  --output "$work/handoff-007.json"
python benchmarks/competitive/runners/deployment_replacement.py --expanded \
  --autoeq "$work/autoeq" --output "$work/expanded-007.json"
python benchmarks/competitive/runners/crouzeix_sos_screen.py \
  --autoeq "$work/autoeq" --output "$work/crouzeix-007.json"
git worktree add --detach "$work/v006" 8d6a226f84229516f45cdb6c603ed1b35d296a63
python -m pip wheel --no-deps -w "$work/wheel-006" "$work/v006/src/python"
python -m pip wheel --no-deps -w "$work/wheel-007" ./src/python
python -m pip install --no-index --no-deps --target "$work/installed-006" "$work"/wheel-006/*.whl
python -m pip install --no-index --no-deps --target "$work/installed-007" "$work"/wheel-007/*.whl
python benchmarks/competitive/runners/cli_cold_compare.py --base "$work/installed-006" \
  --candidate "$work/installed-007" --input dev/examples/compensating_cascade.json --output "$work/cold-007.json"
python benchmarks/competitive/runners/v1_verifier_compare.py \
  --baseline "$work/v006" --autoeq "$work/autoeq" --output "$work/paired-007.json"
```

The wheel completed 318 tests with 314 passes and four skips. Five native tests, installed C and C++ consumers, wheel/sdist metadata, a clean sdist install and the repository documentation checks passed. Historical results remain in their original evidence directories. The test scope is offline x86-64 runtime and represented coefficient arithmetic. Arm DSP/MVE and actual target accumulator, clipping and roundoff guarantees need separate target evidence. [Manifest](manifest.json)
