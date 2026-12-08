# C++20 / C ABI

Build with CMake >= 3.20 and a standard C++20 compiler (zero external dependencies; no Boost required).
The native predicates accept explicitly represented binary32 **or binary64**
coefficients and a positive finite binary64 threshold. They decide ideal fixed
real LTI biquad/SOS properties; they do not model runtime rounding.

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
```

## Predicate entry points

| Coefficients | C++ header function | C ABI function |
|---|---|---|
| binary32 biquad | `certify_biquad_f32` | `dexted_dsp_biquad_f32` |
| binary64 biquad | `certify_biquad_f64` | `dexted_dsp_biquad_f64` |
| binary32 SOS (1–32) | `certify_cascade_f32` | `dexted_dsp_cascade_f32` |
| binary64 SOS (1–32) | `certify_cascade_f64` | `dexted_dsp_cascade_f64` |
| binary32 SOS (1–64 partitioned) | `certify_partitioned_cascade_f32` | `dexted_dsp_partitioned_f32` |
| binary64 SOS (1–64 partitioned) | `certify_partitioned_cascade_f64` | `dexted_dsp_partitioned_f64` |
| binary32 / binary64 frequency mask (1–64) | `certify_mask_band_*`, `verify_mask_band_cover_*` | `dexted_dsp_mask_band_*`, `dexted_dsp_mask_band_proof_*`, `dexted_dsp_verify_mask_band_cover_*` |
| binary32 / binary64 minimum-phase (1–64) | `check_minimum_phase_f32`, `check_minimum_phase_f64` | `dexted_dsp_minimum_phase_f32`, `dexted_dsp_minimum_phase_f64` |
| binary32 / binary64 group-delay (1–64) | `certify_delay_band_*`, `verify_delay_band_cover_*` | `dexted_dsp_delay_band_*`, `dexted_dsp_delay_band_proof_*`, `dexted_dsp_verify_delay_band_cover_*` |
| certified outward cosine/peak Hz enclosure | `cos_to_hz_enclosure`, `biquad_peak_hz_*` | `dexted_dsp_cos_to_hz_enclosure`, `dexted_dsp_biquad_peak_hz_*` |
| biquad / SOS peak enclosure | `bound_biquad_peak_*`, `bound_cascade_peak_*` | `dexted_dsp_biquad_peak_*`, `dexted_dsp_cascade_peak_*` |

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
Header calls may throw allocation errors. The predicate entry points do not emit
proof objects. Use the separate export functions below, then an independent
consumer, to obtain a verified proof pipeline.

## Arithmetic and resource contract

Input decoding reads IEEE bits, retaining subnormal values without float
arithmetic. The biquad decision first selects a conservative checked 64-bit
or 128-bit *magnitude* path when suitable, otherwise arbitrary precision.
Checked fixed-width overflow (`CheckedBigInt`) restarts the calculation in `BigInt`; there is no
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

## Native portable proof export

The additive `dexted_dsp_cascade_proof_f32/f64` C functions run the bounded
integer producer and export a complete dyadic cover into caller-owned memory.
The C++ `certify_cascade_proof_f32/f64` header functions return `CascadeProof`.
The original predicate entry points and their depth-first budget policy remain
unchanged.

For C, initialize `dexted_dsp_proof_info.struct_size` to its `sizeof` and
`abi_version` to 1. Pass nonoverlapping input, metadata and leaf buffers. A
`capacity=0, leaves=NULL` call is a sizing query. If a proof is found but the
capacity is insufficient, the return is `DEXTED_DSP_PROOF_BUFFER_REQUIRED`
(-4), `required_leaves` gives its exact size, and **no leaf is written**.
The maximum capacity is 50,000 leaves. The metadata includes mathematical
status, degree, node count, deepest visited node and separate flags for
established denominator stability, known degree and complete proof export.
A query's `math_status=1` is not a completed export. Only return 1 with the
`DEXTED_DSP_PROOF_COMPLETE` flag constitutes a complete output.

Every call recomputes from its current immutable input; the implementation
retains no cached proof or caller pointer. Caller input must remain immutable
through each call. If the caller changes input between query and fill, the
second call computes a new proof and may require a different buffer size.
The Python wrapper instead takes one owning represented-coefficient snapshot
and reuses the same native bytes for both calls. It validates sizing metadata
before allocating and rejects an inconsistent result. UNKNOWN, mathematical
rejection, invalid input and exceptions never export a partial cover.

```python
from dexted_dsp import parse_certificate_json, verify_cascade
from dexted_dsp.native import NativeCascade, NativeCascadeVerifier

producer = NativeCascade(library, precision='float64')
payload = producer.certify_bytes([section], 1.0)
proof = parse_certificate_json(payload)
assert NativeCascadeVerifier(library).verify(proof, [section], 1.0)
assert verify_cascade(proof, [section], 1.0)  # independent Python Fraction check
```

`NativeCascade.certify()` returns a legacy `dexted-dsp/cascade/v1` dictionary.
`.certify_bytes()` adds deterministic UTF-8 JSON with sorted keys, compact
separators and finite values, capped by caller `max_proof_bytes` (maximum
4 MiB). This project encoding does not claim RFC canonicalization. It binds
the ordered coefficient hex values, signed zeros and binary64 threshold from
the snapshot, and includes the fixed-real-LTI scope. Byte budget exhaustion
raises `ValueError`; callers must not treat an exception as acceptance.

Only PASS carries a mathematical cover certificate. A returned `unknown`,
`condition_failed` or `denominator_not_schur` report has no `cover`. Those
legacy rejection reports are not independent algebraic rejection certificates.
The native v1 producer does not use the newer Sturm/hybrid solver or support
its schema. Native proof production plus serialization, parsing and independent
consumption should all be included in any verified-pipeline timing.

## Independent native certificate consumer

`dexted_dsp/verify.hpp` supplies `verify_cascade_cover_f32/f64`, with matching
`dexted_dsp_verify_cascade_cover_f32/f64` C functions. A leaf contains a 128-bit
unsigned index split into two 64-bit words, a depth up to 128, and a reserved
field that must be zero. Covers may be unordered; the checker verifies exact
coverage of `[0,1]` without overlaps or gaps before checking leaf positivity.
The caller also supplies the expected polynomial degree. Inputs are read-only.

The checker independently imports IEEE values into rational arithmetic,
reconstructs the original-section Jury conditions and the cascade polynomial,
then performs a direct rational affine/Bernstein transformation. Its header
neither includes nor calls producer decoding, polynomial or subdivision helpers.
It shares `dexted_dsp::BigInt` arbitrary-precision arithmetic (`bigint.hpp`), so this implementation
separation is not an external mathematical audit or an independent arithmetic
trust base. `dexted_dsp/partitioned.hpp` provides the corresponding 1–64 section
producer (`dexted_dsp_partitioned_proof_f32/f64`) and independent consumer
(`dexted_dsp_verify_partitioned_cover_f32/f64`), wrapped in Python by
`NativePartitionedCascade`, `NativePartitionedVerifier`, and `NativePeakBounder`.

```python
from dexted_dsp import certify_cascade
from dexted_dsp.native import NativeCascadeVerifier

proof = certify_cascade([section])
assert NativeCascadeVerifier(library, precision='float64').verify(proof, [section])
```

The Python wrapper supports only `dexted-dsp/cascade/v1`. It checks method,
strictness, metadata, coefficient hex identity, signed zeros and the threshold
against caller inputs before invoking native arithmetic. The scope must be the
canonical fixed-real-LTI statement. A future schema is rejected. Both Python
and native portable v1 producers can feed this independent consumer.

The C verification result is 1 for valid, 0 for an invalid proof, -1 for invalid
caller input/budgets, -2 for an exception, and -3 for an arithmetic/operation
budget. The Python `.verify()` method returns true only for 1. Its default
`max_operations=2_000_000` is caller controlled, with an absolute maximum of
20,000,000. It enforces 50,000 cover leaves and the 262,144-bit rational component
limit. Conservative budget rejection may leave a mathematically valid proof
unverified. Process supervision is still required for a wall-clock/RSS boundary.

## Validation and installed consumers

`dev/tools/validation/native_precision_audit.py LIBRARY` compares both precisions with an
independently expressed SymPy rational root-count decision and scalar Fraction
reference. It reports UNKNOWN separately. This is a finite generated/analytic
corpus, not field data or an external mathematical audit. With a built library,
set `DEXTED_DSP_NATIVE_LIBRARY` when running Python unit tests to enable ABI
regressions in `dev/tests/integration/test_native_precision.py` and `dev/tests/integration/test_native_verifier.py`.
`dev/tools/validation/native_certificate_audit.py LIBRARY` rechecks generated Python proofs
with both independent consumers and tests missing intervals, duplicates,
wrong degree, threshold and scope mutations. Select `--producer native` to
exercise native export, canonical serialization, parsing and both independent
consumers. Audit output paths must be new files; existing evidence is never
overwritten. Source/binary changes during an audit abort the run.

The exported `DextedDSPConfig.cmake` is completely self-contained with zero external dependencies. Run
`python dev/tools/build/native_consumer_smoke.py --build-dir build` to install to a
temporary prefix and build/run an external standalone C++ client.
[Consumer source](../../dev/examples/native_consumer/CMakeLists.txt).

[Full API and CMake consumer instructions](API.md) ·
[Usage guide](../guides/USER_GUIDE.md)
