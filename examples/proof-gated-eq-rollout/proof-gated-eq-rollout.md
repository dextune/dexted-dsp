# Proof-gated EQ rollout

**Tested library:** Dexted DSP `0.03` with CamillaDSP `3.0.1` and CMSIS-DSP `1.17.0`.

Run a strict, offline gain and stability gate before applying a headphone EQ configuration or compiling an embedded filter. This workflow fits a configuration repository or firmware release script that currently approves an SOS response from a SciPy frequency grid or a numerical norm estimate. DSP execution stays in the target engine.

| Scenario | Replace this approval step | Deploy this output |
| --- | --- | --- |
| CamillaDSP headphone or monitor EQ | Sampled peak check on the editable pipeline | Corrected and independently verified YAML |
| Embedded EQ in CMSIS-DSP | Peak check on the pre-quantization design | Header approved after quantization and re-verification |
| SciPy crossover or input filtering | Plot or peak search used as a release decision | Existing normalized SOS coefficients plus a verified whole-band decision |

## CamillaDSP

Use a complete static filter pipeline with identical channel paths for automatic correction. The example operating policy is a strict model gain below −0.5 dB at the configured processing sample rate.

```bash
python -m pip install './src/python[camilladsp]'
dexted-dsp headroom candidate.yml --target-db -0.5 --apply-output corrected.yml &&
  dexted-dsp check corrected.yml --max-gain 0.9440608762859234 &&
  camilladsp --check corrected.yml
```

The replay builds a local stereo pipeline from the public Sennheiser HD 650 preset with an intentional +1.5 dB Gain. CamillaDSP's configuration check accepted the candidate. The gain gate blocked it and the correction inserted −2.31 dB, after which both checks passed. CamillaDSP processed 12,000 generated frames per channel. The corrected output agreed with SciPy to a maximum absolute difference of about 7.23e-14.

## CMSIS-DSP

Use the same sample rate as the deployed firmware and build from a verified header in a fresh output path. Compile only after a successful export so a prior header cannot substitute for the current build.

The historical header replay uses transfer-only export. For scalar firmware deployments, follow the [0.5.0 policy and proof-bundle workflow](../../docs/reference/cmsis-deployment.md).

```bash
dexted-dsp export-cmsis preset.txt --sample-rate 44100 --fmt q15 \
  --verification-level transfer_only --no-optimize-stages --safe-preamp --max-gain 1.0 --output filters.h
```

The replay compiled and ran the AKG K371 Q15 header at 44.1 kHz and the Audio-Technica ATH-M50x F32 header at 48 kHz using the upstream scalar functions. The Q15 case matched an integer MAC reference on 4,096 samples. The ATH-M50x Q15 header remained blocked after a −1 dB pre-quantization correction. That configuration remained stable, while the strict modeled gain gate remained unverified.

For a normalized SciPy SOS array, use `dexted-dsp check sos.json --format json --max-gain 1.0` and require exit 0. A nonzero exit requires a caller decision. The whole-band gate concerns exact represented coefficients. Device-specific clipping, accumulator overflow and roundoff require separate verification. The published replay runs offline on x86-64 and does not claim an external deployment or endorsement.

The [benchmark and reproduction commands](../../validation/runs/deployment/20261203-020022-eq-gate-replacement/README.md) include the source pin, dependencies, raw timings, decisions, and runtime outcomes.
