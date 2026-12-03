# EQ deployment-gate replacement · Dexted DSP 0.03

Dexted DSP agreed with an independent exact SymPy reference on all 42 represented SOS inputs. The upstream CamillaDSP and CMSIS-DSP implementations executed approved outputs from public presets in local end-to-end replays. The replacement target is the offline strict gain and stability decision.

| Use case | Existing approval step | What was exercised |
| --- | --- | --- |
| Headphone EQ rollout | Sampled frequency response or a manual peak and config check | A Sennheiser HD 650 CamillaDSP configuration with an intentional +1.5 dB Gain. CamillaDSP accepted the YAML. Dexted rejected its gain policy, added −2.31 dB, reverified the correction and handed it back to CamillaDSP. |
| Embedded headphone DSP | Checking the design before coefficients are quantized | Actual F32 and Q15 header builds with upstream CMSIS-DSP. Two Q15 variants of the 48 kHz ATH-M50x chain were blocked. The 44.1 kHz AKG K371 positive control compiled and ran. |
| SciPy SOS release checks | A sampled threshold or a floating-point whole-band norm used as a binary release gate | Identical represented coefficients and strict ceiling for SciPy, python-control/Slycot and Dexted DSP. SymPy decided the reference condition with exact rational root counting. |

## Decisions and latency

Nine public AutoEq presets at 44.1 and 48 kHz, represented in F32 and Q15, produce 36 public cases. With a strict cap of 1.0, **all four methods approved 10 and rejected 26**. Four rejections were unstable Q15 denominators. These are outcomes under the selected release policy and representations.

| Decision method | Public cases correct | Public p50 / p95 (ms) | Public approval p50 (ms) | Designed false approvals / unknowns |
| --- | ---: | ---: | ---: | ---: |
| SciPy, 512 intervals | 36/36 | 1.49 / 2.77 | 1.58 | 2 / 0 |
| SciPy, 16,384 intervals | 36/36 | 8.60 / 12.34 | 8.71 | 2 / 0 |
| python-control with Slycot | 36/36 | 4.66 / 7.25 | 5.12 | 0 / 1 |
| Dexted DSP with proof recheck | 36/36 | 1.10 / 7.25 | 5.73 | 0 / 0 |

The six designed cases included two off-grid violations. For the first, the 16,384-interval grid measured 0.40205 and the numerical whole-band estimate was 1.03 against the strict cap of 1.0. Slycot's surrounding comparison rule deferred the exact unity boundary. Dexted decided all six cases in agreement with SymPy. The designed group illustrates an offline gate failure mode. It does not estimate how often such cases arise in public presets.

Timings are seven interleaved, warmed repeats on one logical CPU, with BLAS configured for one thread. They include exact per-section stability checks for the numerical methods, the SOS-to-state-space conversion for Slycot, and serialized proof verification for Dexted approvals. They exclude file I/O, Q15 preparation, process startup, and the SymPy oracle. Median approval-only cost is higher for Dexted than for the 512-interval grid or Slycot in this run. No general latency or throughput advantage is implied. [Per-case verdicts and all 1,176 time samples](decisions.json) · [protocol](../../../../benchmarks/competitive/deployment-replacement-protocol.md)

## Runtime evidence

| Output | Observed result |
| --- | --- |
| Corrected HD 650 CamillaDSP pipeline | 12,000 stereo frames at 48 kHz. Maximum absolute error vs. SciPy F64 SOS 7.23e-14. |
| ATH-M50x CMSIS-DSP F32 | 4,096 scalar samples at 48 kHz. Maximum absolute error vs. SciPy F64 SOS 2.75e-5. |
| ATH-M50x CMSIS-DSP Q15 | Header blocked both initially and after targeting −1 dB before quantization. |
| AKG K371 CMSIS-DSP Q15 | 4,096 scalar samples at 44.1 kHz. Zero differences vs. an independent integer MAC reference. Selected as a positive runtime control after the decision sweep. |

The modeled cap controls whole-band sinusoidal gain for the represented coefficients. The CamillaDSP replay uses local file capture and playback with generated low-level signals. The CMSIS replays use the Linux x86-64 scalar kernels. Hardware accumulator headroom, sample clipping guarantees, perceptual quality, and actual external deployments remain outside these observations. [Raw workflow outcomes](replay.json) · [initial replay](replay-initial.json) · [additional Q15 attenuation attempt](replay-attenuation.json)

## Reproduce locally

The installed benchmark versions are Dexted DSP 0.03, NumPy 2.3.5, SciPy 1.17.0, python-control 0.10.2, Slycot 0.7.1, and SymPy 1.14.0. The replays include CamillaDSP 3.0.1 and CMSIS-DSP 1.17.0. Use the matching public CamillaDSP binary for your platform. The manifest records the Linux x86-64 binary digest and run environment.

```bash
python -m venv /tmp/dexted-demo
. /tmp/dexted-demo/bin/activate
python -m pip install ./src/python -r benchmarks/competitive/deployment-requirements.txt
git clone https://github.com/jaakkopasanen/AutoEq.git ../autoeq
git -C ../autoeq checkout 7ae0f56d53074872b028649617a22bbb4232feb7
git clone --branch v1.17.0 https://github.com/ARM-software/CMSIS-DSP.git ../cmsis-dsp
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/runners/deployment_replacement.py \
  --autoeq ../autoeq --output /tmp/dexted-decisions.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/runners/deployment_replay.py \
  --autoeq ../autoeq --cmsis ../cmsis-dsp --camilla /path/to/camilladsp --output /tmp/dexted-replay.json
```

The repository stores original harnesses, results, hashes and links. It fetches public presets from AutoEq at the pinned revision. Third-party presets, source, derivative configurations, audio and binaries stay out of the committed run. Upstream names identify the inputs, comparators and runtime engines. No project endorsement is implied. [AutoEq license](https://github.com/jaakkopasanen/AutoEq/blob/7ae0f56d53074872b028649617a22bbb4232feb7/LICENSE) · [SciPy license](https://github.com/scipy/scipy/blob/v1.17.0/LICENSE.txt) · [python-control](https://github.com/python-control/python-control) · [Slycot](https://github.com/python-control/Slycot) · [CamillaDSP license](https://github.com/HEnquist/camilladsp/blob/v3.0.1/LICENSE.txt) · [CMSIS-DSP license](https://github.com/ARM-software/CMSIS-DSP/blob/v1.17.0/LICENSE)

## Validation state

The source baseline is `e4dbbd81ca0506d9c541e9b763de59c76776a337`. This was a manual research checkpoint. The installed Python distribution passed 304 tests with four skips. Five native CTest cases and both installed C/C++ consumers passed. The existing documentation layout, missing archived links and absent plan manifest checks remain open. The evidence manifest records actual process exits and the exact tested source and result hashes.
