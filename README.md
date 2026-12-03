<p align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="680">
</p>

# Dexted DSP

**Verify an IIR filter before you ship it.** Give Dexted DSP the final second-order section (SOS) coefficients and a gain ceiling in linear units. It checks that every section is strictly stable and that the cascade stays strictly below the ceiling across the whole frequency band. Share the resulting JSON proof with a second process for independent verification.

**Version 0.05** · Python 3.10+ · Optional C++20 library · [MIT](LICENSE)

## Try it without cloning

Install from the current GitHub main branch and run the built-in demo. The core Python package has no runtime dependencies.

```bash
python -m pip install 'dexted-dsp @ https://github.com/dextune/dexted-dsp/archive/refs/heads/main.tar.gz#subdirectory=src/python'
python -m dexted_dsp demo hidden-peak
```

In this constructed example, a 1,024-point grid reports a peak gain of 0.03974, below the ceiling of 1.0. The filter's actual peak gain is 2.0. Dexted DSP detects the violation.

For an offline install from an extracted 0.05 candidate bundle, run `python -m pip install --no-index --no-deps ./dexted_dsp-0.5-py3-none-any.whl`. See the [candidate validation report](validation/runs/release/20261203-041718-standalone-candidate/README.md) for the file checksums and test results.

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

| Verification run | Observed result |
| --- | --- |
| [0.05 proof verifier](validation/runs/performance/20261203-031959-v1-proof-verifier/README.md) | All 136 decisions and certificate hashes matched 0.04. Public approval p95 fell from 11.63 ms to 4.07 ms in the same in-process benchmark. |
| [EQ deployment benchmark](validation/runs/deployment/20261203-020022-eq-gate-replacement/README.md) | Dexted DSP agreed with an exact reference on 36 public preset and representation pairs and six designed cases. Dense SciPy grids missed two of the designed resonances. The report includes CamillaDSP and CMSIS-DSP host replays. |

The whole-band limit applies to sinusoidal gain in the ideal model at the represented coefficients. The separate BIBO bound covers zero-state peak gain for arbitrary bounded inputs in exact arithmetic. Accumulator overflow, saturation and rounding on a target require device-specific validation.

[All evidence](validation/README.md) · [Python and CLI reference](docs/guides/USER_GUIDE.md) · [Native build](docs/guides/TESTING.md) · [Mathematical contract](docs/research/MATHEMATICS.md)
