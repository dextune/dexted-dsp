# Verified headphone EQ rollout · Dexted DSP 0.06

The verified deployment outputs ran in CamillaDSP 3.0.1 and CMSIS-DSP 1.17.0 on Linux x86-64. Read the [end-to-end use cases](../../../../examples/20261203-verified-headphone-eq/verified-headphone-eq.md) for the exact acceptance boundary and practical commands.

| Use case | What the VM observed |
| --- | --- |
| Sennheiser HD 650 · CamillaDSP | The config loader accepted the 48 kHz stereo pipeline with an intentional +1.5 dB edit. The −0.5 dB gain policy rejected it. A −2.31 dB correction passed, the proof verified in a separate CLI invocation, and changing the verifier ceiling caused rejection. CamillaDSP processed 12,000 corrected stereo frames, within 7.23e−14 of the SciPy output. |
| ATH-M50x · CMSIS-DSP | The 48 kHz Q15 export yielded no header. An exact witness was near 337.65 Hz, where SciPy evaluated gain as 1.04654 against the 1.0 ceiling. Q15 remained blocked after targeting −1 dB before quantization. Q31 and F32 were approved, compiled with upstream kernels, and ran 4,096 samples each. Every Q31 sample matched the independent integer MAC reference. F32 differed from the F64 SOS reference by at most 2.75e−5. |
| AKG K371 · CMSIS-DSP | The 44.1 kHz Q15 output compiled and ran. Its 4,096 samples matched the independent integer MAC reference exactly. |

[Completed replay, exits, witnesses and output hashes](replay-006-witness.json) · [Standalone CLI log](standalone-cli.log)

## Same-input comparison

Nine pinned public presets produced 36 inputs across 44.1 and 48 kHz and F32/Q15. Each method used the same represented coefficients and strict ceiling of 1.0. All methods approved 10 and rejected 26, in agreement with the independent exact SymPy reference. The reference results, coefficient hashes and method verdicts matched 0.03 and 0.05 for all 42 public and designed cases.

| Decision method | Public p50 / p95 | Public reference matches | Designed false approvals | Designed unknowns |
| --- | ---: | ---: | ---: | ---: |
| SciPy, 512 intervals | 0.693 / 0.936 ms | 36/36 | 2 | 0 |
| SciPy, 16,384 intervals | 4.775 / 5.846 ms | 36/36 | 2 | 0 |
| python-control 0.10.2 with Slycot 0.7.1 | 2.414 / 3.248 ms | 36/36 | 0 | 1 |
| Dexted 0.06, including serialized proof recheck on approval | 0.573 / 1.793 ms | 36/36 | 0 | 0 |

Public times pool approvals and rejections. Each case has seven interleaved warmed trials on one logical VM CPU, with BLAS pinned to one thread. Timings cover the gate evaluation and its stability check. They exclude file I/O, process startup, quantization, and the exact oracle. The two designed off-grid violations are demonstrations of a sampling failure mode. The public cohort had no false approvals by any method. [0.06 per-case data and all raw timings](deployment-006.json) · [0.05 re-run](deployment-005.json) · [comparison protocol](../../../../benchmarks/competitive/deployment-replacement-protocol.md)

## Proof-generation performance

The producer now reuses two degree-only integer tables and uses mapped integer addition during midpoint subdivision. The first table applies the binomial expansion of `c = 2t − 1`. The second applies the same Bernstein basis transform and positive least-common-multiple scaling as 0.05. Addition, shifts, witness traversal order, resource limits, and independent verifier checks retain their prior semantics. The table cache holds at most eight degrees, indexed only by degree.

| Same-VM measurement | First paired run | Confirmation |
| --- | ---: | ---: |
| Mixed sweep of 136 cases | 275.54 → 193.61 ms | 263.85 → 181.31 ms |
| Public approvals p50 | 1.481 → 1.324 ms | 1.464 → 1.308 ms |
| Public approvals p95 | 1.927 → 2.069 ms | 1.708 → 1.712 ms |

All 136 matched inputs retained their decision, proof and execution statuses, and canonical certificate SHA-256 across the pairings. The warmed sweep used the in-process API, with four paired blocks and three repeats per case per block. The same-version 0.05 control measured 292.42 and 287.77 ms for the sweep and 2.482 and 2.272 ms for public approval p95. This run shows a warmed batch improvement and a median public approval improvement. Public approval p95 increased in one pairing and was effectively flat in the other. Cold one-shot latency and maximum memory use were outside the performance measurements.

[Raw paired measurements](paired-optimized.json.gz) · [Confirmation](paired-confirmation.json.gz) · [Same-version control](paired-control.json.gz) · [Producer patch](producer-experiment.patch)

## Reproduce on Linux x86-64

Run from the 0.06 source checkout. The commands fetch the pinned public inputs and runtime engines locally. This repository carries the original harnesses, findings and hashes. Consult the upstream licenses for the [AutoEq project](https://github.com/jaakkopasanen/AutoEq/blob/7ae0f56d53074872b028649617a22bbb4232feb7/LICENSE), [CamillaDSP](https://github.com/HEnquist/camilladsp/blob/v3.0.1/LICENSE.txt), and [CMSIS-DSP](https://github.com/ARM-software/CMSIS-DSP/blob/v1.17.0/LICENSE). The run archives omit third-party preset bytes, generated audio/configurations and vendor binaries.

```bash
work=$(mktemp -d)
python -m venv "$work/venv"
. "$work/venv/bin/activate"
python -m pip install ./src/python -r benchmarks/competitive/deployment-requirements.txt

git init "$work/autoeq"
git -C "$work/autoeq" remote add origin https://github.com/jaakkopasanen/AutoEq.git
git -C "$work/autoeq" config remote.origin.promisor true
git -C "$work/autoeq" config remote.origin.partialclonefilter tree:0
git -C "$work/autoeq" fetch --depth 1 --filter=tree:0 origin 7ae0f56d53074872b028649617a22bbb4232feb7
git clone --depth 1 --branch v1.17.0 https://github.com/ARM-software/CMSIS-DSP.git "$work/cmsis"
mkdir "$work/camilla"
curl -fsSL https://github.com/HEnquist/camilladsp/releases/download/v3.0.1/camilladsp-linux-amd64.tar.gz -o "$work/camilla.tgz"
tar -xzf "$work/camilla.tgz" -C "$work/camilla"
sha256sum "$work/camilla/camilladsp"

export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python benchmarks/competitive/runners/deployment_replay.py --public-q31 \
  --autoeq "$work/autoeq" --cmsis "$work/cmsis" --camilla "$work/camilla/camilladsp" \
  --output "$work/replay.json"
python benchmarks/competitive/runners/deployment_replacement.py \
  --autoeq "$work/autoeq" --output "$work/decisions.json"
git worktree add --detach "$work/v005" 4ed354cad26d6e7ff2d0acd4f775e8cc6b318b88
python benchmarks/competitive/runners/v1_verifier_compare.py \
  --baseline "$work/v005" --autoeq "$work/autoeq" --output "$work/paired.json"
```

## Regression checks and limits

The installed wheel completed 317 Python tests, with 313 passes and four skips. Five native CTests, both installed native consumers, strict wheel/sdist metadata checks, and 12 documentation smoke checks passed. The math replay exercised the repeated-pole BIBO case, 48 direct-form Fraction reference cases, and the existing Crouzeix–Palencia and Exact DFT research comparisons. Those research results did not alter the production condition.

The model claim applies to exact arithmetic on the represented cascade. The runtime results cover the specific file stimulus and host kernels. Arm DSP/MVE, target accumulator headroom, sample clipping, and audible quality require their own validation. Repository-wide layout, plan-manifest, and archived-link checks still have known baseline issues. Their logs are retained with this run. [Manifest](manifest.json)
