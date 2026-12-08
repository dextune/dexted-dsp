# Verified headphone EQ rollout

**Tested library:** Dexted DSP `0.06` on Linux x86-64, with CamillaDSP 3.0.1 and CMSIS-DSP 1.17.0 scalar kernels.

Use this workflow when you import a parametric EQ preset, change gain in an audio pipeline, or change the coefficient representation in an embedded build. The acceptance policy is strict stability for every section and a whole-band gain below the specified ceiling for the represented cascade.

## CamillaDSP accepted the configuration. The EQ gate caught the gain violation.

The replay built a 48 kHz stereo pipeline from the public AutoEq Sennheiser HD 650 preset and added +1.5 dB to represent a deployment edit. The configured ceiling was −0.5 dB.

| Stage | CamillaDSP config check | Dexted gain policy | Runtime observation |
| --- | --- | --- | --- |
| Candidate with +1.5 dB edit | Accepted | Rejected, exit 1 | CamillaDSP processed the candidate offline for comparison. |
| Corrected pipeline | Accepted | Inserted −2.31 dB, checked final YAML, independently verified its proof | 12,000 stereo frames processed. Maximum absolute difference from SciPy F64 SOS was 7.23e−14. |
| Deliberately changed verifier ceiling | Same corrected YAML | Verified proof refused for the changed policy, exit 1 | A downstream checker cannot silently reuse this proof for a different ceiling. |

This workflow applies when a configuration loader succeeds and your deployment still needs a numerical policy. Given a supported static `candidate.yml` and CamillaDSP installed, the sequence is:

```bash
dexted-dsp headroom candidate.yml --target-db -0.5 --apply-output corrected.yml &&
dexted-dsp check corrected.yml --max-gain 0.9440608762859234 --output corrected-proof.json &&
dexted-dsp verify corrected.yml corrected-proof.json --max-gain 0.9440608762859234 &&
camilladsp --check corrected.yml
```

## The same ATH-M50x preset behaves differently after quantization.

The replay used the public AutoEq ATH-M50x preset at 48 kHz and a strict modeled ceiling of 1.0. It tried the stock Q15, Q31 and F32 exports with safe preamp enabled. A second Q15 attempt first targeted −1 dB before quantization.

| Preset and representation | Export verdict | Result from upstream CMSIS-DSP |
| --- | --- | --- |
| ATH-M50x Q15 at 48 kHz | Blocked on the gain gate, including the extra headroom attempt | No approved header was emitted. |
| ATH-M50x Q31 at 48 kHz | Approved after quantization, postShift 1 | 4,096 samples matched the independent integer MAC reference exactly. |
| ATH-M50x F32 at 48 kHz | Approved after quantization | 4,096 samples, maximum absolute difference 2.75e−5 vs. SciPy F64 SOS. |
| AKG K371 Q15 at 44.1 kHz | Approved after quantization, postShift 1 | 4,096 samples matched the independent integer MAC reference exactly. |

For stock Q15, an exact witness showed a ceiling violation near 337.65 Hz. SciPy evaluated the represented filter at that same frequency and estimated 1.04654 against the ceiling of 1.0. The headroom-adjusted Q15 export also had an exact violation witness, near 84.41 Hz. Check the representation you intend to ship. For this measured ATH-M50x input, Q31 is a supported fixed-point option when the target and performance budget permit it. On a target restricted to Q15, the failed gate gives a concrete reason to redesign the preset or change the deployment policy. Check any change before publishing its header.

The historical header replay uses transfer-only export. For scalar firmware deployments, follow the [0.5.0 policy and proof-bundle workflow](../../docs/reference/cmsis-deployment.md).

```bash
dexted-dsp export-cmsis preset.txt --sample-rate 48000 --fmt q31 \
  --verification-level transfer_only --no-optimize-stages --safe-preamp --max-gain 1.0 --output filters-q31.h
```

All runtime comparisons used low-level generated signals and the pinned host kernels. They demonstrate the export and execution path and do not establish hardware clipping, accumulator, roundoff, real-time or audio-quality guarantees.

[Exact replay commands, raw benchmark data and source pins](../../validation/runs/deployment/20261203-081937-verified-headphone-eq/README.md)
