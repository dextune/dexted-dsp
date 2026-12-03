# Deployment-gate replacement benchmark protocol

## Decision and scope

Replace the offline binary decision “every represented SOS denominator is Schur-stable and whole-band gain is strictly below its ceiling” in an audio release workflow. SciPy remains the filter designer, CamillaDSP the audio processor, AutoEq the preset source, and CMSIS-DSP the embedded implementation. Python-control provides a competing numerical whole-band estimate and SymPy supplies an independently expressed exact oracle.

The acceptance gate requires zero Dexted DSP false approvals against SymPy and records every nondecision. Runtime replay is a separate gate. The test does not predict field frequency of failures or prove target-device fixed-point behavior.

## Locked case selection

- Take nine named AutoEq public presets at one pinned commit. Use both 44.1 and 48 kHz and two delivery models, binary32 and the Direct Form I Q15 exporter. The stock preset preamp stays in effect and the strict cap is 1.0. Test every listed input, including outputs whose header is blocked. File hashes identify the upstream originals.
- Use six designed audio test cases as a separate group. Include below-limit and above-limit narrow-band cases, a standard crossover, a standard input DC blocker, and an exact equality policy boundary. These fixtures test decision boundaries and offer no sample of field incidence.
- Replay a stereo CamillaDSP pipeline derived from the public Sennheiser HD 650 preset using offline generated samples. Compare both the candidate and the verified correction with SciPy audio output at the same represented coefficients.
- Replay the public Audio-Technica ATH-M50x preset through the scalar CMSIS-DSP Q15 and F32 kernels. Fixed-point input is low amplitude. Apply the documented export policy and independently verify the emitted coefficients. Retain the initial result and separately test Q15 after a verified AutoEq correction to a −1 dB pre-quantization cap. Use the AKG K371 at 44.1 kHz, identified as an approved Q15 candidate in the decision comparison, as an additional positive runtime control. Keep it separate from the fixed production decision cohort.

## Comparators and timing

All decision methods see the same normalized coefficient values after representation conversion and the same strict gain ceiling. SymPy independently counts exact rational roots of the polynomial gap on the closed interval. SciPy comparison uses `freqz_sos` at 512 or 16,384 intervals including both endpoints and a separate exact Schur check. Python-control uses a series-connected state-space realization and a Slycot peak solver, plus the same exact stability precheck. It declines decisions within a small relative comparison guard of the limit and records solver exceptions or warnings as inconclusive.

Run seven interleaved, seeded, warmed repeats per case on one logical CPU with BLAS threads set to one. Include per-case stability checking, method-specific preparation and proof rechecking. Exclude file I/O, environment startup, external fixture quantization and independent oracle execution from comparative timing. Record prepared solver costs only if specifically measured. Include all outcomes in the timing distribution and report p50 and p95 in microseconds. Keep startup-free timings separate from command/runtime replay. A measured speed difference between distinct contracts does not extend to filter design or sample processing.

Fetch public dependencies locally at pinned versions and run offline measurements. Store hashes, input identities, raw observations and verdicts. Preserve upstream licensing and attribution. Third-party source, presets, generated filters derived from presets, and binaries are outside the committed benchmark artifacts.
