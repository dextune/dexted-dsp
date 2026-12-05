<p align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="680">
</p>

# Dexted DSP

**Verify an IIR filter before you ship it.** Give Dexted DSP the final second-order section (SOS) coefficients and a gain ceiling in linear units. It checks that every section is strictly stable and that the cascade stays strictly below the ceiling across the whole frequency band. Share the resulting JSON proof with a second process for independent verification.

**Version 0.08** · Python 3.10+ · Optional C++20 library · [MIT](LICENSE)

## See the deployment results

| Tested workflow | What changed in the deployment |
| --- | --- |
| **Sennheiser HD 650 · CamillaDSP** | CamillaDSP accepted a configuration that exceeded the −0.5 dB gain policy. Dexted blocked it, inserted −2.31 dB, and independently verified the corrected YAML. CamillaDSP then processed 12,000 stereo frames. |
| **ATH-M50x · CMSIS-DSP** | At 48 kHz, the Q15 gate blocked the header, even after a headroom adjustment. Q31 and F32 passed and ran in the upstream engine. Q31 matched all 4,096 samples from the integer reference. |
| **AKG K371 · CMSIS-DSP** | At 44.1 kHz, Q15 passed and matched all 4,096 samples from the integer reference. |

[Walkthrough and exact commands](examples/20261203-verified-headphone-eq/verified-headphone-eq.md) · [Raw results and benchmark](validation/runs/deployment/20261203-081937-verified-headphone-eq/README.md)

In 0.07, a two-channel CamillaDSP replay caught a gain violation on the left while the right passed. The CMSIS-DSP build replay blocked edited coefficients, an edited header, the wrong policy, and reuse of an earlier valid header. [Verified deployment handoff](examples/20261203-verified-deployment-handoff/verified-deployment-handoff.md)

The default v1 check can independently approve up to **32 sections**. If the producer finds a positive claim above that limit, the CLI returns **3** and withholds approval. A definite mathematical rejection returns **1**. [Input and proof limits](docs/guides/USER_GUIDE.md)

## Try it without cloning

Install from the current GitHub main branch and run the built-in demo. The core Python package has no runtime dependencies.

```bash
python -m pip install 'dexted-dsp @ https://github.com/dextune/dexted-dsp/archive/refs/heads/main.tar.gz#subdirectory=src/python'
python -m dexted_dsp demo hidden-peak
```

In this constructed example, a 1,024-point grid reports a peak gain of 0.03974, below the ceiling of 1.0. The filter's actual peak gain is 2.0. Dexted DSP detects the violation.

<p align="center">
  <img src="docs/project/assets/hidden-peak-vs-grid.svg" alt="Sampled frequency grid versus exact whole-band IIR verification" width="760">
</p>

See also [DSP quantization, pole-crowding, and stage-ordering failures](examples/20261206-dsp-quantization-failures/dsp-quantization-failures.md) for 96 kHz REW Q15 Schur breakdown, CMSIS-DSP DF2T exports, and +18.5 dB internal stage clipping mitigation. For local wheel builds and offline installation, see the [package guide](docs/project/RELEASING.md#4-build-and-check-the-real-distribution).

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
| CamillaDSP, AutoEq and REW | Check supported static EQ pipelines and Room EQ Wizard `.txt` presets, then reverify after headroom correction. |
| CMSIS-DSP (DF1 and DF2T) | Verify quantized Q15/Q31/F32 Direct Form I or F32/F64 Direct Form II Transposed models before emitting a C header. |

Follow the [DSP integration guide](docs/guides/DSP_INTEGRATION.md) for supported formats and optional CamillaDSP YAML support. See the [deployment examples](examples/README.md) for complete workflows.

## Measured in 0.07

All four methods agreed with the exact reference on **60 public inputs from 15 presets**. In six designed cases, both SciPy grids missed two violations. Dexted matched all six exact decisions.

| Same-VM check | 0.06 | 0.07 |
| --- | ---: | ---: |
| Fresh CLI p95, 30 pairs | 90.54 ms | 65.48 ms |
| Peak child memory | 14,848 KiB | 13,440 KiB |

The installed packages returned byte-identical CLI proofs on the cold input. The separate 136-input regression also preserved decisions and proof hashes. [Benchmark tables, raw data and replay commands](validation/runs/deployment/20261203-190647-verified-deployment-handoff/README.md)

The whole-band limit applies to sinusoidal gain in the ideal model at the represented coefficients. The separate BIBO bound covers zero-state peak gain for arbitrary bounded inputs in exact arithmetic. Accumulator overflow, saturation and rounding on a target require device-specific validation.

[All evidence](validation/README.md) · [Python and CLI reference](docs/guides/USER_GUIDE.md) · [Native build](docs/guides/TESTING.md) · [Mathematical contract](docs/research/MATHEMATICS.md)
