# Verified deployment handoff

**Tested library:** Dexted DSP `0.07` on Linux x86-64, with CamillaDSP 3.0.1 and CMSIS-DSP 1.17.0.

This replay covers two decisions made immediately before deployment. The stereo example checks each channel against the caller's strict linear gain ceiling of 1.0. The firmware example stages the exact approved header bytes before compiling vendor DSP code.

## Check both channels of a stereo configuration

The replay took the pinned HD 560S and HD 599 AutoEq presets and configured them on separate channels at 48 kHz. It inserted a Gain after the first filter on the left and after the reversed filter sequence on the right.

| Case | Left gate | Right gate | CamillaDSP |
| --- | --- | --- | --- |
| Left gain +6 dB, right gain −6 dB | Rejected | Approved | Configuration loaded and 12,000 frames were processed offline. |
| Left gain changed to −6 dB | Approved and proof rechecked | Approved and proof rechecked | 12,000 frames processed, maximum absolute difference from independently constructed SciPy channels 3.10e−14. |

Omitting the channel returns an input error for this configuration. The correction in this example is an explicit change to the left channel. For a deployment with multiple distinct channel paths, check and verify every intended path with the caller's ceiling.

```bash
dexted-dsp check stereo.yml --channel 0 --max-gain 1.0 --output left-proof.json &&
dexted-dsp verify stereo.yml left-proof.json --channel 0 --max-gain 1.0 &&
dexted-dsp check stereo.yml --channel 1 --max-gain 1.0 --output right-proof.json &&
dexted-dsp verify stereo.yml right-proof.json --channel 1 --max-gain 1.0
```

## Bind the header that the compiler receives

The replay uses the ATH-M50x F32 export and an independently retained coefficient digest and caller policy. The existing artifact API decodes and rechecks the dense binary32 coefficient bundle. The example build also requires the incoming header to match both its pinned SHA-256 and the exact serialization from the trusted export. It copies the same bounded snapshot into a private build directory.

| Input to the example build | Result |
| --- | --- |
| Coefficient bytes edited | Rejected by the coefficient digest |
| Header literal edited, including an attempt using its new digest | Rejected before staging |
| Caller gain ceiling changed | Rejected during bundle verification |
| Earlier, independently approved header substituted | Rejected before staging |
| Intended header and policy | Staged, compiled and executed on 4,096 samples |

SHA-256 pins identify the release artifacts. The example obtains them from the trusted generation step. The scalar host replay and represented-coefficient proof have separate scopes. Target accumulator and clipping behavior require target evidence.

[Full reproduction commands and observed results](../../validation/runs/deployment/20261203-190647-verified-deployment-handoff/README.md)
