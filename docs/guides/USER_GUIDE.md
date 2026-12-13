# User guide: installation, API and integration


[Dexted DSP](../../README.md)

## 1. Decide whether the model fits

Use the library for a **fixed, real, normalized biquad** or a serial chain of 1–64 such sections (`--engine auto` uses `cascade/v1` for 1–32 sections and `cascade-partitioned/v1` for 33–64 sections, and `check_mask` verifies piecewise Hz frequency masks). A transfer check establishes strict denominator stability and tests the ideal linear response against the chosen limits. [Scalar Q15/Q31 deployment](../reference/cmsis-deployment.md) adds arithmetic bounds for the specified kernel and input range. It does not automatically inspect FLAMO/PyTorch graphs, parse FAUST/VST/ONNX, or silently alter coefficients.

Always export the **final deployed coefficients**, including normalization and float32 conversion choices. Test offline, before playback or deployment. No command in this guide plays sound or controls hardware.

## 2. Installation choices

Run these commands from the repository root. Choose one installation method per environment. The 0.7.0 release candidate is available from this checkout.

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m dexted_dsp --version
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install .
python -m dexted_dsp --version
```

The version command should print `0.7.0`. Activation is optional. Invoke
`.venv/bin/python` on POSIX or `.venv\Scripts\python.exe` on Windows.

### Install from a local wheel

On the build machine, run the following with Python 3.10 or later.

```bash
python -m pip wheel --no-deps --wheel-dir dist .
```

Copy the wheel to the target machine's `dist` directory. In a fresh environment,
install it without contacting a package index and confirm the installed version.

```bash
python -m pip install --no-index --no-deps dist/dexted_dsp-0.7.0-py3-none-any.whl
python -m dexted_dsp --version
```

Use `python -m pip install -e .` for editable development and
`python -m pip install ".[camilladsp]"` for CamillaDSP YAML support.
The wheel contains the Python runtime. Keep a full checkout for native builds,
firmware examples, test fixtures and benchmarks. See [package checks](TESTING.md#7-test-the-distributable-rather-than-an-editable-checkout) and [PyPA][PYPA].

### Choose a first workflow

| Goal | Where to start | What to check |
| --- | --- | --- |
| Find a narrow peak | `dexted-dsp demo hidden-peak` | Why a sampled grid can miss a gain violation |
| Build a Q15 or Q31 header | [Scalar deployment](../reference/cli.md#deploy-scalar-q31-and-check-quality) | Independent policy, coefficient digest and verified header |
| Evaluate audio quality | [Stereo example](../../examples/cmsis-realtime/cmsis-realtime.md) | Response error, SNR and silent-tail limits |
| Estimate processing cost | [Cortex-M tests](TESTING.md#scalar-cmsis-dsp-qualification) | Sample and state parity, then board-specific callback timing |

## 3. Input meaning: the most important contract

The filter is

$$H(z)=\frac{b_0+b_1z^{-1}+b_2z^{-2}}{1+a_1z^{-1}+a_2z^{-2}}.$$

| Entry point | Required order |
|---|---|
| `Biquad.from_coefficients()` | `[b0,b1,b2,a1,a2]`, five values |
| `Biquad(b=..., a=...)` | numerator `(b0,b1,b2)` and denominator `(1,a1,a2)` |
| `from_sos()` | SciPy layout `[b0,b1,b2,a0,a1,a2]`, with `a0==1` |
| CLI `type="cascade"` | Each `sections` row has **five** values, not SciPy's six |

No automatic `a0` normalization is performed. Normalize in your actual deployment pipeline, round, then supply those resulting values. Using another tool's sign convention without conversion can describe a different filter.

Python/JSON decimals first become finite binary64 numbers. `precision="float32"` explicitly rounds coefficients again to binary32; `precision="float64"` preserves parsed binary64 values. Those **represented binary rational values** are then certified exactly. It is not exact arithmetic on an intended decimal before parsing. The threshold remains binary64 even for float32 coefficients. NaN, infinity, complex values, booleans, strings and nonpositive limits are rejected. Requested float32 overflow is an error; tiny values can round to zero by that explicit conversion.

## 4. Python single-filter example and result interpretation

```python
from dexted_dsp import Biquad, certify, verify_biquad
f = Biquad.from_coefficients([0.25, 0, 0, -0.5, 0], precision="float32")
report = certify(f, max_gain=1.0)
print(report.status)
print(report.denominator_stable)
print(verify_biquad(report.as_dict(), f, max_gain=1.0))
```

Expected output:

```text
certified
True
True
```

| Single-filter status | Meaning |
|---|---|
| `certified` | Both strict conditions hold for this input |
| `denominator_not_schur` | Denominator failed strict disk stability |
| `gain_limit_not_met` | Stable denominator, but requested strict gain inequality failed |

The report is not an actual maximum-gain solver: `max_gain_limit` stores the **requested limit**. No actual peak frequency, dB headroom, or perceptual score is returned. `certify(Biquad.from_coefficients([1,0,0,0,0]),1.0)` fails because a constant gain exactly 1 does not satisfy `<1`.

Use explicit exceptions and rejection in applications:

```python
from dexted_dsp import Biquad, certify

def accept_exported_filter(values):
    try:
        f = Biquad.from_coefficients(values, precision="float32")
        result = certify(f, max_gain=1.0)
    except (ValueError, TypeError):
        return False
    return result.certified
```

This is a gate for the documented model, not a complete proof of the surrounding feedback system.

## 5. Serial cascades and SciPy

```python
from dexted_dsp import from_sos, certify_cascade, verify_cascade
sections = from_sos([
    [1.0, -0.75, 0.0, 1.0, -0.125, 0.0],
    [0.75, -0.09375, 0.0, 1.0, -0.75, 0.0],
], precision="float32")
proof = certify_cascade(sections, max_gain=1.0)
assert proof["certified"]
assert verify_cascade(proof, sections, max_gain=1.0)
```

The exact cascade transfer here is 0.75. Joint certification preserves frequency compensation; merely multiplying separate peak bounds may lose it. `from_sos` itself needs no SciPy import. `dev/examples/scipy_sos.py` optionally designs a Butterworth SOS with installed SciPy and checks the rounded sections at threshold 1.01.

Cascade statuses are `certified`, `denominator_not_schur`, `condition_failed`, and `unknown`. `condition_failed` has an exact nonpositive strict-gap witness. `unknown` means the resource budget did not produce a proof; it does not mean stable, unstable, or acceptable. Individual unstable sections are rejected even if poles appear algebraically canceled by other sections.

Use `check_filter` or the default CLI `check --engine auto` for cascades. The engine selects the proof format by section count.

| Sections | Default verifier | Explicit selection |
| --- | --- | --- |
| 1–32 | `dexted-dsp/cascade/v1` for cascades | `check_sos` or `--engine legacy` |
| 33–64 | `dexted-dsp/cascade-partitioned/v1` | `check_partitioned_sos` or `--engine partitioned` |

The legacy producer can generate a positive claim above 32 sections, but the legacy verifier cannot approve it. In that case `check_sos` reports `execution_status="resource_limited"` with `verified=False`, and `--engine legacy` returns exit 3. The partitioned verifier uses per-section quadratic bounds over a shared dyadic cover. The optional hybrid engine has separate algebraic work limits.

Default budgets are `max_depth=48` and `max_nodes=20000`, with maxima of 128 and 100,000. Increasing these budgets cannot change the v1 consumer's 32-section limit.

## 6. JSON CLI, saved certificates and expected failures

The normal input example is [safe.json](../../dev/examples/safe.json):

```json
{
  "type": "biquad",
  "precision": "float32",
  "max_gain": 1.0,
  "coefficients": [0.25, 0, 0, -0.5, 0]
}
```

```bash
python -m dexted_dsp check dev/examples/safe.json --output certificate.json
python -m dexted_dsp verify dev/examples/safe.json certificate.json
```

The check prints full JSON; verification prints `{"verified": true}`. The input path cannot be overwritten by `--output`. Create the parent output directory yourself. The [file limits](../reference/cli.md#file-limits) are 128 KiB for a filter request and 4 MiB for a proof. No input file is executed or sent to a service.

Run negative cases separately from a shell that stops on nonzero exit codes:

```bash
python -m dexted_dsp check dev/examples/hidden_peak.json
# Expected: gain_limit_not_met, exit 1.
python -m dexted_dsp check dev/examples/budget_limited.json --max-depth 0
# Expected: unknown, exit 3.
python -m dexted_dsp check dev/examples/budget_limited.json --max-depth 16
# Expected for this included example: certified, exit 0.
```

The last pair demonstrates why `unknown` is not a failure proof. Check status and exit code; do not grep the word “certified”, which could appear in a false-valued JSON field. Only successful certificates can be reverified. Keep original inputs, limit, certificate and package version together. Certificates are not signed; the checker reconstructs the mathematical condition and input binding.

## 7. C++ and C integration

Dependencies: standard C++20 compiler and CMake >=3.20 (zero external dependencies; no Boost required). Debian/Ubuntu example: `sudo apt-get install g++ cmake`. On macOS, install Xcode Command Line Tools and CMake; on Windows use MSVC 2022 and CMake. The Python core does not need these C++ build tools.

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
cmake --install build --prefix ./local-install
```

```cpp
#include <dexted_dsp/biquad.hpp>
int main() {
    const float coefficients[5] = {0.25f, 0, 0, -0.5f, 0};
    const int verdict = dexted_dsp::certify_biquad_f32(coefficients, 1.0);
    return verdict == 1 ? 0 : 1;
}
```

Return codes: `1` certified, `0` not certified, `-1` invalid input. The C ABI additionally catches exceptions and returns/stores `-2`. **Never cast these integer codes directly to bool:** negative error codes would become true. The header API can throw allocation exceptions. Do not use fast-math.

A CMake consumer uses `find_package(DextedDSP CONFIG REQUIRED)` and links `DextedDSP::dexted_dsp`; configure it with the installed prefix in `CMAKE_PREFIX_PATH`. The installed C API exposes binary32 and binary64 biquad, v1 cascade (1–32 sections), partitioned cascade (1–64 sections), and peak-bound entry points.

Optional Python native smoke check, Linux example:

```bash
python dev/tools/build/native_smoke.py "$PWD/build/libdexted_dsp.so"
```

The wrapper requires an explicit trusted absolute library path and refuses silent coefficient rounding. Library names/directories differ on macOS and Windows. See the [API contract](../reference/API.md).

## 8. CI integration without unsafe defaults

A deployment gate may run:

```bash
python -m dexted_dsp check dev/examples/safe.json --output certificate.json
python -m dexted_dsp verify dev/examples/safe.json certificate.json
```

Use your real exported coefficients in place of the example. Configure CI to stop on any nonzero exit status, including 3. The supplied GitHub Actions workflow tests Python, native code and builds; its presence is not evidence that hosted checks already ran. Do not publish a green badge until the actual repository workflow succeeds.

## 9. Troubleshooting

| Symptom | Check or remedy |
|---|---|
| `ModuleNotFoundError` or `dexted-dsp` not found | Activate the intended environment; use `python -m pip` and `python -m dexted_dsp` with the same interpreter |
| Float32 overflow / invalid coefficient | Inspect the exported finite real values; do not silently clamp them and reuse the old certificate |
| Unity-gain filter rejected | The limit is strict; choose an explicitly justified limit greater than the actual gain, not a hidden tolerance |
| `unknown` | Inspect node/depth limits and condition margin; increase within public caps or reject deployment |
| Saved proof no longer verifies | Check coefficient order, normalization, rounding, section order and identical threshold |
| C++20 compiler flags | Ensure C++20 is enabled and `-ffast-math` / `/fp:fast` is disabled |
| Native wrapper rejects coefficients | Explicitly convert the export to float32 before certification |
| A 33–64 section filter fails with exit 3 in legacy mode | Use the default `--engine auto` and verify the resulting partitioned proof |
| Header file exists after a failed export | Check the exit status. A refused export preserves any previous header. [Verify the expected digest and header](../reference/cli.md#deploy-scalar-q31-and-check-quality) before compilation. |
| `quality_passed` is null | Supply an explicit response, SNR or silence threshold to `measure-quality` |
| Headless plotting error | Use `MPLBACKEND=Agg`; set `MPLCONFIGDIR` to a writable directory |
| Benchmark numbers differ | Confirm versions, fixtures, CPU load, flags and thread settings; never replace correctness evidence with faster timings |

For a bug report attach the minimal coefficient JSON, expected condition, actual status, exact version, OS/compiler and logs. Do not attach private audio, credentials, or proprietary models unless authorized.

[OAI-README]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/README.md
[OAI-325]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/A-direct-proof-of-the-complete-Crouzeix-inequality-September-26-2026/build/main.tex
[OAI-DFT]: https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/An-explicit-power-saving-for-the-exact-discrete-Fourier-transform-September-25-2026/build/sections/introduction.tex
[CP-2017]: https://arxiv.org/abs/1702.00668
[SCIPY-FREQZ]: https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz.html
[PYPA]: https://packaging.python.org/en/latest/tutorials/packaging-projects/


## Prepare a portable request

A SciPy JSON array, AutoEq TXT file, or supported CamillaDSP YAML pipeline can be imported with the same options in prepare, check, and verify. The [portable SOS example](../../examples/portable-sos-proof/portable-sos-proof.md) shows the complete workflow. Prepare outputs the represented coefficients and explicit gain policy as a canonical request. With a deployed binary32 model, use the same explicit precision on import and recheck. Use a canonical request for isolated checks.

When verifying an original external file, supply any threshold, precision, sample rate, or channel override again. The verifier takes the expected threshold from the caller or request. A standard whole-band proof applies to those coefficients and threshold. Preserve the canonical request separately when the source format or sample-rate metadata matters to the deployment record.
