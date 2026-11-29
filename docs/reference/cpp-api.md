# C++20 / C ABI

Build with CMake >= 3.20, Boost headers >= 1.74, and a C++20 compiler.
The native predicates accept explicitly represented binary32 **or binary64**
coefficients and a positive finite binary64 threshold. They decide ideal fixed
real LTI biquad/SOS properties; they do not model runtime rounding.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
```

## Predicate entry points

| Coefficients | C++ header function | C ABI function |
|---|---|---|
| binary32 biquad | `certify_biquad_f32` | `dexted_dsp_biquad_f32` |
| binary64 biquad | `certify_biquad_f64` | `dexted_dsp_biquad_f64` |
| binary32 SOS | `certify_cascade_f32` | `dexted_dsp_cascade_f32` |
| binary64 SOS | `certify_cascade_f64` | `dexted_dsp_cascade_f64` |

Header functions are in namespace `dexted_dsp`. Include `biquad.hpp` or
`cascade.hpp` from `dexted_dsp/`. C clients include `dexted_dsp/c_api.h`.
Batch biquad functions `dexted_dsp_batch_f32` and `dexted_dsp_batch_f64`
accept `count` consecutive five-value rows and write `count` integer results.
Each row is `[b0,b1,b2,a1,a2]`, with `a0=1` implicit. The caller owns all
buffers and keeps them immutable during the call.

SOS functions accept 1–32 rows plus `max_depth` and `max_nodes`. The C++ defaults
remain 48 and 20,000; their maxima remain 128 and 100,000. All rows are checked
for finite coefficients before returning any early stability rejection.
A canceled unstable original section is still rejected.

| Return code | Meaning |
|---:|---|
| 1 | Strict gain and original-section stability certified |
| 0 | A mathematical condition failed |
| -1 | Invalid input or budget parameter |
| -2 | Exception/internal/allocation error, contained by C ABI |
| -3 | Cascade depth/node/integer budget exhausted; UNKNOWN |

Only `code == 1` is an acceptance. Negative integers are truthy in C/C++.
Header calls may throw allocation errors. The native predicates do not emit
portable proof objects; a predicate result alone is not an independently
verified proof pipeline.

## Arithmetic and resource contract

Input decoding reads IEEE bits, retaining subnormal values without float
arithmetic. The biquad decision first selects a conservative checked 64-bit
or 128-bit *magnitude* path when suitable, otherwise arbitrary precision.
Boost checked overflow restarts the calculation in `cpp_int`; there is no
signed native-integer overflow or modular-arithmetic acceptance. These types
also carry a sign bit and are not C/C++ two's-complement `int64_t`/`__int128`.
Define `DEXTED_DSP_DISABLE_FIXED_WIDTH` for an arbitrary-precision-only
same-contract ablation build.

The SOS engine removes only a shared positive integer factor from numerator
and denominator, preserving their relative scale. Each subdivided Bernstein
vector may separately lose positive content because only its sign is used.
Exact operations have a 262,144-bit intermediate budget with conservative
checks. Exhaustion is UNKNOWN. This is not a hard wall-clock or RSS limit;
process supervision remains necessary for hostile workloads. Fast-math builds
are rejected by the header.

[Arithmetic invariants and review scope](../research/proofs/native-exact.md).

## Optional Python native loading

```python
from pathlib import Path
from dexted_dsp import Biquad
from dexted_dsp.native import NativeBiquad, NativeCascade

library = Path('build/libdexted_dsp.so').resolve()
section = Biquad.from_coefficients([.1, 0, 0, -.2, .01])
assert NativeBiquad(library, precision='float64').certify(section)
assert NativeCascade(library, precision='float64').check([section]) == 'certified'
```

The default precision remains `float32`. That mode rejects coefficients that
would require implicit rounding. Binary64 uses a `double*` ABI without a
binary32 intermediate. Library paths must be explicit, existing and absolute;
no binary is downloaded automatically.

## Validation and installed consumers

`tools/native_precision_audit.py LIBRARY` compares both precisions with an
independently expressed SymPy rational root-count decision and scalar Fraction
reference. It reports UNKNOWN separately. This is a finite generated/analytic
corpus, not field data or an external mathematical audit. With a built library,
set `DEXTED_DSP_NATIVE_LIBRARY` when running Python unit tests to enable ABI
regressions in `tests/test_native_precision.py`.

The exported `DextedDSPConfig.cmake` resolves `Boost::headers` via
`find_dependency(Boost 1.74)`. Run
`python tools/native_consumer_smoke.py --build-dir build` to install to a
temporary prefix and build/run an external standalone C++ client.
[Consumer source](../../examples/native_consumer/CMakeLists.txt).

[Full API and CMake consumer instructions](API.md) ·
[Usage guide](../en/getting-started/USER_GUIDE.md)
