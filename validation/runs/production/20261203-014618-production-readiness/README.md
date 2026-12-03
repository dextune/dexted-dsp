# Production readiness · Dexted DSP 0.02

Baseline `1104bff84b5eb81b3ed8501e10ad5ce6b05d0912`. The manifest hashes the tested source changes, external inputs, and logs. This was a manual Linux x86-64 checkout and execution. Deployment acceptance requires an independently verified strict whole-band proof on the final coefficient representation. The impulse-law acceptance criterion is an exact linear enclosure, checked against an independently expressed rational recurrence, an analytic repeated-pole fixture and external SciPy traces.

## Results

| Gate | Observation |
| --- | --- |
| CMSIS-DSP scalar kernel | 128 Q15 and 128 Q31 samples agree exactly with a separate integer MAC reference. F32 differs from the SciPy F64 reference by at most about 1.06e-9. Generated headers compile as C99 and C++20 with vendor headers. |
| CamillaDSP v3.0.1 | 1,024 samples per channel across a routed stereo run and a reverified automatic correction run. Maximum absolute difference from SciPy below 7e-18. |
| AutoEq public presets | Exact Q31 gain cap 1.01 verified for Sennheiser HD 650 and AKG K702. SciPy sampled peaks about 1.00809. BIBO upper bounds 1.563917 and 1.424450, respectively. |
| BIBO repeated poles | The prior tail rule returned about 1.47 million for an exact L1 of 16,777,216. The new 64-sample upper enclosure is 16,777,216.000009. The independent Fraction recurrence also checks 48 seeded cascades. |
| Regression | 308 installed-wheel tests discovered, 304 passed and four skipped. Five native CTest cases and 12 documentation scenarios passed. |
| Product build | Python wheel and sdist built from source and installed into fresh environments. The CLI reports 0.02. The installed C/C++ CMake consumers pass. All 10 exported C API identifiers match the baseline and the shared-library ABI major stays 0. |

The first tail implementation enclosed the two external presets but gave upper bounds above 1e21. The final version uses the natural response in mean-power and divided-difference form and separately bounds each downstream section. The failed parser, early BIBO and research attempts remain in the logs.

The Crouzeix–Palencia experiment uses an established rational upper bound on the constant and an exact numerical-range disk for one nonnormal Jordan matrix. The disk method was faster in this small example, with a bound about 32,518 times the direct norm at power 32. The four-bin exact DFT recovered a DC value of 2 where SciPy FFT returned zero on the cancellation fixture. The rational transform was slower in this test. Both the exact DFT grid and the floating grid miss the separate off-grid gain violation. These observations preserve the production whole-band proof and do not evaluate the proposed general constant 2 or the exact-DFT power-saving algorithm.

## Adversarial checks

- Strict unity, an unrepresentable explicit Q15 shift, and nonzero Q15 padding do not produce a deployable header. Failed outputs preserve pre-existing files.
- Unsupported active AutoEq commands, unrecognized filter tails, duplicate YAML keys, inconsistent processing rates, and ambiguous CamillaDSP channel paths fail closed.
- The CamillaDSP edited configuration preserves the original active Gain and filter order. The command verifies the reparsed output against the same threshold before replacement.
- Layout and documentation checks were also replayed on the baseline. Link checks found 34 missing local references and zero new broken references. The baseline had 41 missing local references. Missing historical files were not counted as passed checks.

## Replay

From the repository root, provide the external checkouts and CamillaDSP binary. The work requires a C99 compiler, C++20 compiler, Python with the YAML extra, NumPy and SciPy. CMake and Boost are needed for the installed native checks.

```bash
git clone --branch v1.17.0 https://github.com/ARM-software/CMSIS-DSP.git ../cmsis-dsp
git clone https://github.com/jaakkopasanen/AutoEq.git ../autoeq
git -C ../autoeq checkout 7ae0f56d53074872b028649617a22bbb4232feb7
python -m pip install './src/python[camilladsp,bench,audit]'
python dev/tools/validation/production_integrations.py --cmsis ../cmsis-dsp --camilla /path/to/camilladsp-3.0.1 --autoeq ../autoeq
OPENBLAS_NUM_THREADS=1 python dev/tools/validation/production_math.py
cmake -S src/cpp -B /tmp/dexted-native -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/dexted-native -j 2
ctest --test-dir /tmp/dexted-native --output-on-failure
python dev/tools/build/native_consumer_smoke.py --build-dir /tmp/dexted-native
DEXTED_DSP_NATIVE_LIBRARY=/tmp/dexted-native/libdexted_dsp.so python -m unittest discover -s dev/tests -v
```

CMSIS-DSP sources remain under Apache-2.0, the separately executed CamillaDSP binary under GPL-3.0, and AutoEq files under MIT. External sources, presets and binaries are fetched for tests and are not bundled in this change. PyYAML remains a separate MIT-licensed optional dependency. The [Dexted DSP license](../../../../LICENSE) remains MIT.

The tested scope is the scalar host implementation, two public presets, and the stated static CamillaDSP subset. Arm DSP/MVE kernels, target-device overflow, hidden runtime configuration overrides, non-LTI processing, and hardware roundoff envelopes remain unverified. Documentation layout and historical-link checks still report missing pre-existing archives or project plan files. Their raw output stays with this run.
