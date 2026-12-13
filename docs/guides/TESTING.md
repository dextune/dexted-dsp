# Testing guide and expected outcomes


[Dexted DSP](../../README.md)

## 1. What each test covers

| Layer | Run or evidence | What a pass establishes |
| --- | --- | --- |
| Python regression | `python -m unittest discover -s dev/tests -v` | Behavior of the executed tests. Record skips separately. |
| Documentation | `documentation_smoke.py` | Positive examples and expected failure exits |
| C++ and C ABI | CMake, CTest and the native wrapper below | Compiled predicates, proof checks and conversion behavior |
| Independent math check | [SymPy holdout](../../validation/oracle/reference_holdout_64.json) | Exact comparison on the 64 frozen synthetic cases |
| Scalar deployment | [0.7.0 host qualification](../../validation/runs/release/20261213-120939-practical-070/README.md) | Decisions for the named presets and synthetic cases |
| Cortex-M firmware | [QEMU and FVP comparison](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) | Sample and state agreement for each specified build, including expected SIMD differences |

A passing test may confirm a refusal or an inconclusive result. Retain the
verdicts for individual filters. No simulation establishes a physical
audio callback deadline.

## 2. Minimal local test, no benchmark dependencies

Install the package as described in the [user guide](USER_GUIDE.md), then run from the repository root. For source-only local tests, set `PYTHONPATH=src/python`; do not set it when testing an installed distribution.

```bash
python -m unittest discover -s dev/tests -v
python dev/tools/documentation/documentation_smoke.py
python dev/examples/basic.py
python dev/examples/cascade.py
```

Expect the current discovery count and `OK`; report scope and skip reasons from the actual run. The documentation script returns JSON with `"status": "passed"` and the current check count. `dev/examples/basic.py` prints `certified` and a successful rational recheck. The cascade example reports individual failures but joint `certified`.

Test coverage includes strict equality, a hidden resonance, denominator boundary roots, unstable pole-zero cancellation, explicit float32 conversion, extreme finite values, malformed/complex inputs, randomized integer/Fraction agreement, forged certificate flags, invalid covers, resource exhaustion and CLI input preservation.

The core file contains a 2,500-case seeded exact comparison, up to 1,200 random bit-pattern attempts (nonfinite rows skipped), and 100 candidate compensation cascades. These internal loops are different from the saved benchmark's 4,096/2,048 datasets.

Run a focused regression:

```bash
python -m unittest discover -s dev/tests -p test_dexted_dsp.py -k hidden_peak -v
python -m unittest discover -s dev/tests -p test_dexted_dsp.py -k unknown -v
python -m unittest discover -s dev/tests -p test_dexted_dsp.py -k tampering -v
```

Each focused selection should run one test and succeed. A negative test succeeds because the checker correctly refuses or defers a mathematical claim.

## 3. Check all CLI exit paths

| Input / action | Expected status | Exit |
|---|---|---|
| `safe.json` | `certified` | 0 |
| `hidden_peak.json` | `gain_limit_not_met` | 1 |
| `budget_limited.json --max-depth 0` | `unknown` | 3 |
| Same budget example, `--max-depth 16` | `certified` | 0 |
| Malformed JSON or unsupported type | `invalid_input` | 2 |
| Verify certificate against different coefficients | `verified: false` | 1 |

`python dev/tools/documentation/documentation_smoke.py` automates these cases and asserts return codes. For manual inspection on POSIX use `echo $?` immediately after a command; in PowerShell use `$LASTEXITCODE`. Do not place expected-failure commands in an unhandled `set -e` block.

A status of `unknown` must remain rejected in deployment even if the same system passes after a larger budget. A failed gain test is not a general feedback-instability certificate.

## 4. C++ build, C ABI and integration test

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
# Linux shared-library example:
python dev/tools/build/native_smoke.py "$PWD/build/libdexted_dsp.so"
```

Expected native output includes `native tests: PASS`; CTest reports the currently configured native suite and lists any failures. The wrapper prints 256 cases, zero mismatches and `implicit_rounding_rejected: true`. On other platforms locate the built library and pass its actual absolute path. The native benchmark is a separate build path, not a replacement for these interface tests.

Compiler warnings must be preserved. The original GCC/Boost inlining warning and original sanitizer evidence are described in [benchmark details](../benchmarks/BENCHMARKS.md). Re-running a passing CTest is not a proof that every compiler warning is harmless.

## 5. Audit saved benchmark evidence without timing anything

Use a dedicated environment for the archived dataset. A fresh checkout omits `fixtures.npz`. Reconstructing it requires Dexted DSP, NumPy 2.3.5 and SciPy 1.17.0. The [pinned requirements](../../benchmarks/biquad/requirements-bench-tested.txt) also install the plotting dependency. Use Python 3.12 or 3.13 for this workflow.

```bash
python -m pip install . -r benchmarks/biquad/requirements-bench-tested.txt
python dev/tools/benchmark/restore_fixtures.py
python dev/tools/benchmark/audit_benchmark.py
python dev/tools/benchmark/audit_benchmark.py --recheck-fixtures
```

The restore step checks the SHA-256 before writing the reconstructed dataset. The first audit checks the saved NPZ hash, 12 measured source hashes, raw-trial count, medians, paired ratios and count consistency. The second audit reloads the saved arrays with `allow_pickle=False`, recomputes **all 4,096** exact decisions with the integer and Fraction expressions, and checks family pass counts.

Expected fields include `status: passed`, `fixture_rows: 4096`, and, with rechecking, `exact_recheck_rows: 4096`. This does not independently recompute historical native timing or every baseline's historical confusion count. It verifies archive consistency and the current exact predicates.

A changed measured source hash is a useful failure. Restore the original source to audit that run, or create a new benchmark run for new code. Do not “repair” the audit by editing historical hashes to fit changed code.

## 6. Re-run benchmarks and regenerate charts

```bash
python -m pip install '.[bench]'
python dev/tools/benchmark/run_evidence.py --suite biquad --title smoke -- --n 32 --trials 3
python dev/tools/benchmark/run_evidence.py --suite biquad --title reproduction --figures -- --n 1024 --trials 9 --seed 20261007
```

Use one thread for OpenBLAS/OMP when reproducing the recorded configuration. The native C++20 library has zero third-party dependencies and builds directly on Linux (GCC/Clang), macOS (AppleClang), and Windows (MSVC). Read [BENCHMARKS.md](../benchmarks/BENCHMARKS.md) for exact distributions, timing exclusions and library versions.

Successful reproduction means: no exact-reference discrepancy, valid output artifacts, and an honestly recorded environment. **It does not require a faster timing result.** Do not repeatedly discard slow measurements until a desired headline appears. Keep before/after runs and compare the same fixture values and code revision.

To redraw only the archived graphs without rerunning the experiment:

```bash
python benchmarks/biquad/plot.py --results benchmarks/results/benchmark.json --out "$(mktemp -d)/redrawn-figures"
```

## 7. Test the distributable rather than an editable checkout

From the source root, create a separate environment and install a wheel built from this checkout:

```bash
python -m pip wheel --no-deps --wheel-dir dist .
python -m venv .wheel-test
# POSIX:
unset PYTHONPATH
.wheel-test/bin/python -m pip install --no-index --no-deps dist/dexted_dsp-0.7.0-py3-none-any.whl
.wheel-test/bin/python -m dexted_dsp --version
.wheel-test/bin/python -m unittest discover -s dev/tests -v
.wheel-test/bin/python dev/tools/documentation/documentation_smoke.py
# On Windows clear PYTHONPATH and use .wheel-test\Scripts\python.exe
```

Do not set `PYTHONPATH=src/python` for this test; that would hide an incomplete wheel. To rebuild from source, install the optional development build tools and use `python -m build --outdir dist src/python`, then `python -m twine check dist/*`. Building/checking is not publishing. Rebuild wheels after changing their README metadata.

## 8. External DSP integration and research

See the [integration guide](DSP_INTEGRATION.md) and the [validation evidence index](../../validation/README.md) for the pinned upstream versions, replay commands, raw results and platform scope. Run the CMSIS-DSP host kernels, CamillaDSP binary and public AutoEq input replay with `dev/tools/validation/production_integrations.py`. The independent Fraction time-domain reference and the small Crouzeix and DFT comparisons are in `dev/tools/validation/production_math.py`.

### Scalar CMSIS-DSP qualification

For a quick check from an installed checkout, run the CMSIS tests first.

```bash
python -m unittest discover -s dev/tests -p 'test_cmsis*.py' -v
```

The firmware harnesses require a clean Git checkout of each dependency.
Set `CMSIS_DSP` and `CMSIS_CORE` to their repository roots. The host timing
test only needs CMSIS-DSP and a C compiler with link-time optimization.

| Variable | Source | Required commit |
| --- | --- | --- |
| `CMSIS_DSP` | [CMSIS-DSP](https://github.com/ARM-software/CMSIS-DSP) | `d5717e454fec0337bef114a21f1d2d01d74f2701` |
| `CMSIS_CORE` | [CMSIS 6](https://github.com/ARM-software/CMSIS_6) | `b0bbb0423b278ca632cfe1474eb227961d835fd2` |

```bash
mkdir -p build/arm
python dev/tools/validation/measure_cmsis_realtime.py --room --compare \
  --cmsis-dir "$CMSIS_DSP" --output build/arm/host.json
```

For QEMU, install `arm-none-eabi-gcc`, its binutils, newlib headers
and `qemu-system-arm` with `mps2-an386`, `mps2-an500` and `mps3-an547`.
Adjust the newlib path to match your installation. The [single-preset
walkthrough](../../examples/cmsis-scalar-release/cmsis-scalar-release.md)
shows how to keep the firmware, linker map and per-board receipts.

```bash
set -eu
mkdir -p build/arm
python dev/tools/validation/verify_cortex_m_cmsis.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib
python dev/tools/validation/verify_cortex_m_stereo.py --compare \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --output build/arm/stereo.json
python dev/tools/validation/verify_cortex_m_simd.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --output build/arm/simd.json
```

For optional M55 replay, append `--fvp "$FVP"` to the last two commands.
Set `FVP` to the installed `FVP_Corstone_SSE-300_Ethos-U55` executable.
The [0.7.0 report](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md)
lists the compiler, emulator and model versions used.

- The firmware matrix checks nine built-in fixtures. A supplied bundle adds one. It compares output and every stage's four state registers across block boundaries.
- The stereo test checks 10 and 48 stages. QEMU covers functional parity. FVP adds model timing for scalar builds. The vector input check retains the scalar filter, and its timing is excluded.
- The SIMD audit runs the upstream kernels on padded arrays. A successful run **must reproduce** the Q31 Helium rounding counterexample and the room filter divergence. The report keeps `deployment_approved` false.

Before selecting a device clock, [measure the board](../../examples/cmsis-realtime/cmsis-realtime.md#physical-cortex-m-port) with the application audio path, DMA and interrupts enabled.

### Complete Linux scalar release check

From a clean committed checkout, install the Python `dev`, `audit`, and `camilladsp` extras, set `lake` from the pinned Lean toolchain on `PATH`, and install CMake, a C/C++ compiler, the Arm bare-metal compiler, and QEMU. Run:

```bash
python dev/tools/validation/run_scalar_release_checks.py \
  --output /path/to/fresh-release-receipt \
  --cmsis-dir /path/to/cmsis-dsp --core-dir /path/to/cmsis-core \
  --autoeq-dir /path/to/autoeq-inputs --fetch
```

The command checks native and installed Python packages, exact oracles, Lean vectors, host and linked Cortex-M firmware, the predeclared holdout, and the release timings. It emits the tested commit, exact package and artifact digests, step exits, and skips. Select `--performance-cpu` to pin the timed subprocess on Linux. See the [release protocol](../plan/20261208-scalar-release-closeout/README.md) for the timing scope. Hosted platform results use separate evidence.

## 9. Documentation and release checks

Run the documentation checks from the repository root. The final command uses the [benchmark environment from section 5](#5-audit-saved-benchmark-evidence-without-timing-anything).

```bash
python dev/tools/documentation/check_repository_layout.py
python dev/tools/documentation/check_links.py
python dev/tools/documentation/check_documentation.py
python dev/tools/benchmark/audit_benchmark.py
```

These checks validate local links, the required English documents, shared benchmark identity, required result tables, and archived source consistency. They do not evaluate editorial quality or prove the mathematics. No hosted GitHub Actions or independent external audit is implied.

Before publication compare the README numbers with the [0.7.0 qualification records](../project/RELEASING.md#070-practical-qualification). Retain raw logs, verify the wheel in a clean environment and record the hashes of the actual distribution files.


[OAI-README]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/README.md
[OAI-325]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/A-direct-proof-of-the-complete-Crouzeix-inequality-September-26-2026/build/main.tex
[OAI-DFT]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/An-explicit-power-saving-for-the-exact-discrete-Fourier-transform-September-25-2026/build/sections/introduction.tex
[CP-2017]: https://arxiv.org/abs/1702.00668
[SCIPY-FREQZ]: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz.html
[PYPA]: https://packaging.python.org/en/latest/tutorials/packaging-projects/
