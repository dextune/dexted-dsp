<p align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="680">
</p>

# Dexted DSP

**Verify an IIR filter before you ship it.** Give Dexted DSP the final second-order section (SOS) coefficients and a gain ceiling in linear units. It checks that every section is strictly stable and that the cascade stays strictly below the ceiling across the whole frequency band. Share the resulting JSON proof with a second process for independent verification.

**Version 0.06** · Python 3.10+ · Optional C++20 library · [MIT](LICENSE)

## See the deployment results

| Tested workflow | What changed in the deployment |
| --- | --- |
| **Sennheiser HD 650 · CamillaDSP** | CamillaDSP accepted a configuration that exceeded the −0.5 dB gain policy. Dexted blocked it, inserted −2.31 dB, and independently verified the corrected YAML. CamillaDSP then processed 12,000 stereo frames. |
| **ATH-M50x · CMSIS-DSP** | At 48 kHz, the Q15 gate blocked the header, even after a headroom adjustment. Q31 and F32 passed and ran in the upstream engine. Q31 matched all 4,096 samples from the integer reference. |
| **AKG K371 · CMSIS-DSP** | At 44.1 kHz, Q15 passed and matched all 4,096 samples from the integer reference. |

[Walkthrough and exact commands](examples/20261203-verified-headphone-eq/verified-headphone-eq.md) · [Raw results and benchmark](validation/runs/deployment/20261203-081937-verified-headphone-eq/README.md)

## Try it without cloning

Install from the current GitHub main branch and run the built-in demo. The core Python package has no runtime dependencies.

```bash
python -m pip install 'dexted-dsp @ https://github.com/dextune/dexted-dsp/archive/refs/heads/main.tar.gz#subdirectory=src/python'
python -m dexted_dsp demo hidden-peak
```

In this constructed example, a 1,024-point grid reports a peak gain of 0.03974, below the ceiling of 1.0. The filter's actual peak gain is 2.0. Dexted DSP detects the violation.

For local wheel builds and offline installation, see the [package guide](docs/project/RELEASING.md#4-build-and-check-the-real-distribution).

## Check a filter and verify its proof

This SOS applies a gain of 0.5. The example checks the represented Float32 coefficients against a ceiling of 1.0 and writes a proof that another process can verify.

```bash
printf '%s\n' '[[0.5, 0, 0, 1, 0, 0]]' > sos.json
python -m dexted_dsp prepare sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output request.json
python -m dexted_dsp check request.json --output proof.json
python -m dexted_dsp verify request.json proof.json
```

Try `--max-gain 0.5` for a rejection at the strict boundary. In a deployment script, require exit 0 from both `check` and `verify`. Exit 1 means rejection, 2 means an input or verification error, and 3 means the check was inconclusive. [Portable SOS walkthrough](examples/20261203-portable-sos-proof/portable-sos-proof.md)

## Use it before deployment

| Workflow | What you can verify |
| --- | --- |
| SciPy SOS | Check exported coefficients at deployment precision and send a reviewer the request and proof. |
| CamillaDSP and AutoEq | Check supported static EQ pipelines and reverify the configuration after headroom correction. |
| CMSIS-DSP | Verify the quantized Q15, Q31 or F32 model before emitting a C header. |

Follow the [DSP integration guide](docs/guides/DSP_INTEGRATION.md) for supported formats and optional CamillaDSP YAML support. See the [deployment examples](examples/README.md) for complete workflows.

## What has been measured

All four methods agreed on 36 public inputs. In six designed edge cases, both SciPy grids missed two off-grid violations. Dexted agreed with the independent exact SymPy reference on all 42 cases.

| Strict gain decision | Public p50 / p95 | False approvals on designed cases |
| --- | ---: | ---: |
| SciPy · 512 intervals | 0.69 / 0.94 ms | 2 of 6 |
| SciPy · 16,384 intervals | 4.78 / 5.85 ms | 2 of 6 |
| python-control + Slycot | 2.41 / 3.25 ms | 0 of 6, one inconclusive |
| Dexted 0.06 + serialized proof recheck | 0.57 / 1.79 ms | 0 of 6 |

With the same 136 workloads on the same VM, 0.06 cut the warmed sweep from 264 to 181 ms in the confirmation run. All decisions and certificate hashes matched 0.05. Public approval p95 did not improve in the paired runs. [Raw data, first pairing, and timing scope](validation/runs/deployment/20261203-081937-verified-headphone-eq/README.md)

The whole-band limit applies to sinusoidal gain in the ideal model at the represented coefficients. The separate BIBO bound covers zero-state peak gain for arbitrary bounded inputs in exact arithmetic. Accumulator overflow, saturation and rounding on a target require device-specific validation.

[All evidence](validation/README.md) · [Python and CLI reference](docs/guides/USER_GUIDE.md) · [Native build](docs/guides/TESTING.md) · [Mathematical contract](docs/research/MATHEMATICS.md)
