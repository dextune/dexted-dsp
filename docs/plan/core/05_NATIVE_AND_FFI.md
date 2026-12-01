# 05. C++ core, C ABI, and Python FFI implementation

[Core specification home](README.md) · [Current C++ API](../../reference/cpp-api.md)

## 1. Required v1.0 scope

Stabilize exact binary32 semantics, return codes, exception handling, and allocation policy in the existing `certify_cascade_f32`, C function `dexted_dsp_cascade_f32`, and `NativeCascade.check`. Do not add native certificate serialization, a native binary64 path, or real-time audio processing to the required scope. The Python producer and consumer are the mandatory evidence path.

## 2. Function-level implementation contracts

| Existing function | Additional specification and development | Tests |
|---|---|---|
| `decode_float`, `positive_double_ratio` | Raw bits → exact dyadic; table for signed zero, subnormal, maxfinite, and NaN | CT-03,24 |
| `detail::multiply`, `bernstein_scaled`, `split_scaled` | Add degree and size overflow checks, positive scaling, and budget checkpoints to the new context path | CT-08–13,25 |
| `detail::positive_over_interval` | Record stage and reason in telemetry; fix default depth-first order and the meaning of unknown | CT-25 |
| `certify_cascade_f32` | count 1..32; finite γ and coefficients; resource wrapper for the entire request | CT-24–26 |
| `dexted_dsp_cascade_f32` | Catch every C++ exception; preserve -2; document caller-visible buffer lifetime | CT-26 |
| `NativeCascade.check` | Bound section input, make f32 equivalence explicit, and map an unrecognized code to an internal error | CT-02,24–26 |

## 3. Status codes and search differences

Preserve existing codes `1=certified`, `0=condition_failed`, `-1=invalid`, `-2=internal/allocation error`, and `-3=unknown`. Do not use `if(code)`, since -3 would be truthy. The new wrapper treats only `code==1` as a positive candidate. Legacy code 0 does not distinguish stability failure from gain failure; a new telemetry API is needed to report the reason separately.

The current C++ implementation returns unknown immediately when one leaf reaches its depth limit. Python can search other leaves and find a counterexample. Python rejection and native unknown under the same budget are not by themselves a mathematical error. A conflict between conclusive decisions is an error. Budget-parity regressions require equal statuses only when implementations use the same policy and traversal order. Record mathematical agreement separately from solver coverage.

## 4. Memory, ownership, and reentrancy

The caller's `float*` must point to at least `5*count` valid float objects. A count check cannot make an invalid arbitrary pointer safe. Do not advertise the C API as a sandbox for hostile raw memory. Data is immutable during the call and remains caller-owned. The library does not retain or free the pointer.

Use per-thread budgets, contexts, and output objects. Prohibit shared mutable last_error buffers, polynomial scratch storage reused across requests, and process-wide rounding-mode changes. The binomial cache may contain only immutable tables; measure allocator and cache peaks. In the f32 binary parser, decode bits directly so arithmetic conversion does not discard subnormal values.

If the native result structure needs extension, introduce a new suffixed symbol with `struct_size`, `abi_version`, and reserved zero fields. Do not change the existing exported symbol signature. Fail on unknown future ABI versions. The Python ctypes wrapper declares argtypes, restype, and structure alignment, and tests canary buffers.

## 5. Build and runtime conditions

Freeze a support matrix for GCC/Clang/MSVC, Linux x86-64, macOS ARM64, and Windows x86-64, including compiler and Boost versions. Testing on three different OSes does not substitute for verification by three independent organizations. If raw import supports little- or big-endian data, supply separate conversion functions and fixtures.

Correctness builds must not use flags that change NaN or finite-value semantics, such as `-ffast-math`. Distinguish debug/release, ASan/UBSan, and supported sanitizer lanes. Report Windows combinations without sanitizer support as unsupported, not passed. Run malloc failure injection and sized-container overflow checks in an isolated harness.

## 6. Time limits and uptime claims

Boost arbitrary-precision operations can allocate memory, throw exceptions, and take input-dependent time. Do not promise a "hard 5 seconds" in-process. Native work must run under a process supervisor for the industrial hard-budget contract to apply. Killing a worker must leave the parent library consumer running and must not leave stale positive output.

## 7. Future native proof export

Future CW-23 proposes a two-call C API: the producer builds a vector of dyadic intervals, then the caller queries the size and supplies a buffer to fill. If a buffer is too small, return the required length and a dedicated error, not a partially valid certificate. Reject any change to input or policy identity between the length query and the second call. Include this feature in a production gate only after the independent Python consumer rechecks the native proof. It is not a v1.0 completion condition.
