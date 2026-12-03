<p align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="680">
</p>

# Dexted DSP

Check the final coefficients of an IIR filter before shipping an EQ preset or firmware update. Dexted DSP determines whether every supplied section is strictly stable and whether the whole cascade's gain stays **strictly below** a caller-set ceiling. An approval comes with a JSON proof that a second process can verify using the same coefficients and policy.

**Version 0.05** · [MIT](LICENSE) · Python 3.10+ · Optional C++20 library

## Try it from a checkout

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
python -m pip install ./src/python
dexted-dsp demo hidden-peak
```

The built-in example compares a 1,024-point grid with a whole-band check. The grid reports 0.03974, below the gain ceiling of 1.0. The filter's actual peak is 2.0. The demo shows the verdict and an interval enclosing the peak.

## Verify your own filter

Use the included [SciPy SOS fixture](examples/20261203-portable-sos-proof/sos.json) or put your own six-column SOS array in a JSON file. Prepare a portable request at the final coefficient precision, generate a certificate and verify it independently.

```bash
dexted-dsp prepare examples/20261203-portable-sos-proof/sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output request.json
dexted-dsp check request.json --output proof.json
dexted-dsp verify request.json proof.json
```

The fixture produces a verified approval. Repeat the preparation with `--max-gain 0.1` to see the same input rejected. In a release script, require successful exit codes from both `check` and `verify` before replacing the previously approved output. Exit 1 is rejection, exit 2 is an input or verification error, and exit 3 is inconclusive. [Approval and rejection walkthrough](examples/20261203-portable-sos-proof/portable-sos-proof.md)

## Use it before deployment

| Workflow | What the check covers |
| --- | --- |
| **SciPy SOS** | Freeze the coefficient precision and gain policy, then share the request and proof with a second reviewer. |
| **CamillaDSP and AutoEq** | Check a supported static EQ pipeline, compute modeled headroom and reverify the final corrected configuration. |
| **CMSIS-DSP** | Quantize and independently verify the resulting Q15, Q31 or F32 model before emitting a C header. |

The core Python checks use the standard library. Install optional CamillaDSP YAML support with `python -m pip install './src/python[camilladsp]'`. See [external formats](docs/guides/DSP_INTEGRATION.md) and [deployment examples](examples/README.md).

## What the evidence covers

[0.05 verification benchmark](validation/runs/performance/20261203-031959-v1-proof-verifier/README.md) matches 136 decisions and certificate hashes against 0.04. On public approvals, in-process p95 fell from 11.63 to 4.07 ms.

[0.04 adoption benchmark](validation/runs/adoption/20261203-024323-portable-proof/README.md) records 136 decisions. The legacy verified approval p95 was 8.19 ms for the public 10-section tier. The report shows the 64-section cases that reached checker limits, and the measured cost of independent rechecking.

[0.03 deployment benchmark](validation/runs/deployment/20261203-020022-eq-gate-replacement/README.md) records 36 public preset and representation pairs on which all four methods agreed, plus six designed edge cases. Dense SciPy grids missed two designed resonances. Dexted agreed with the independent exact reference on all 42 cases. The evidence includes approved-only latency, CamillaDSP replay, and CMSIS-DSP host scalar execution.

The checks concern the ideal model at the represented coefficients. The whole-band limit bounds sinusoidal gain. The separate BIBO bound covers exact zero-state peak gain under arbitrary bounded input. Target accumulators, saturation, rounding, and DAC behavior require device-specific validation.

[Verification and benchmarks](validation/README.md) · [Python and CLI reference](docs/guides/USER_GUIDE.md) · [Native build and tests](docs/guides/TESTING.md) · [Mathematical contract and research](docs/research/MATHEMATICS.md)
