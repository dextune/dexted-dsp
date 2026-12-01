# R31 activation and retained-profile inspection

Date: 2026-11-30 UTC. **R31 remains rejected.** This inspection performs no
new performance comparison and changes no frozen production or test file.
The four primary comparisons remain the performance evidence; none meets
the required repeatable 5% target median gain.

## The original workload names refer to the base matrix

The frozen [original driver](https://github.com/dextune/dexted-dsp/blob/ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599/tools/benchmark_recursive_optimization.py)
defines its cases as `(name, base_dimension, coefficient_dimension, degree)`.
`dense3`, `dense4` and `zero` have base dimensions 3, 4 and 3, but all have
coefficient dimension **2**. R31 changes the producer's coefficient-matrix
norms only for dimensions 3 and 4. These original cases therefore retain the
2x2 Gram route by design; they are not failed bulk admissions. All original
coefficient dimensions are 1 or 2. The
[supplement](https://github.com/dextune/dexted-dsp/blob/ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599/tools/benchmark_recursive_supplement.py) supplies the
actual m3/m4 target matrices.

Retained candidate profiles for `prepared/128` confirm the relevant original
dispatch: `dense3` has 384 `_norm_upper` and 384 `_integer_gram_2x2` calls;
`dense4` has 512/512; `zero` has 128/128. Both retained supplementary
`distinct-m4-d8/prepared/128` profiles have 256 `_norm_upper` and 256
`_native_norm_squares` invocations. Invocation counts alone do not record
return values, so a separate untimed diagnostic checks admission and results.

## Actual admission and successful returns

The [diagnostic source](r31-native-admission-diagnostic.py) loads the unchanged
frozen workload factories in fresh original/supplement processes, preserves
the worker's package-import order, and executes each selected `one-shot/8`
input once with the same canonical producer/independent-consumer sequence.
It uses `sys.setprofile` call/return observation and replaces no function,
constructor, numeric protocol or production binding. It has no timer,
warmup, paired trial or comparative timing loop.

Both child processes and the outer
[durable launcher](r31-native-admission-diagnostic.launcher.json) exit 0.
The exact [results](r31-native-admission-diagnostic.json) are:

| Frozen input | Norm dimensions/calls | `_native_norm_parts` attempted | Non-None accepted | Admission None | Bulk calls | Normal pair returns | Bulk None/other |
|---|---:|---:|---:|---:|---:|---:|---:|
| dense3/one-shot/8 | m2 / 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| zero/one-shot/8 | m2 / 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| dense4/one-shot/8 | m2 / 32 | 0 | 0 | 0 | 0 | 0 | 0 |
| distinct-m4-d8/one-shot/8 | m4 / 16 | 16 | 16 | 0 | 16 | 16 | 0 |

`_NORM_INITIAL_DEPENDENCIES_NATIVE` is true in both fresh processes. Every
one of the 32 produced proof hashes matches its corresponding previously
timed first-call proof hash. The source/test hashes match the frozen R31
identity before and after. This directly excludes an ordinary-runtime
admission fallthrough for the examined target input; it does not claim
universal admission for arbitrary callers or altered runtimes.

The [frozen implementation patch](r31-initial-capability-final.patch) is
identified by matrix-tail source SHA256
`0a81047cb509ceec88d1474ac4e737cfb04766114133548a828f832559090cb8`.
Source inspection agrees with the observed returns. `_native_norm_parts`
is the optional admission and may return `None`. `_norm_upper` calls the
bulk helper only after a non-None result and immediately unpacks its pair.
`_native_norm_squares` handles unequal real/imaginary denominators through
its LCM branch; it has no `None` return or later admission fallback. Its
normal result is `(squares, frobenius2)`, while mandatory arithmetic failures
propagate. The diagnostic distinguishes those successful returns from mere
function invocations.

## Why activation is not a useful end-to-end gain

The [retained-profile audit source](r31-existing-profile-audit.py) reads the
four existing reports, verifies their source maps and actual exit/log
receipts, and extracts relevant rows. Its
[launcher](r31-existing-profile-audit.launcher.json) exits 0; the
[complete extracted record](r31-existing-profile-audit.json) preserves report
hashes and raw profile lines. It executes no candidate code.

For `distinct-m4-d8/prepared/128`, both existing profiles show:

| Profile observation | Baseline | R31 candidate |
|---|---:|---:|
| Producer `_norm_upper` cumulative time, first comparison | 0.118 s | 0.115 s |
| Producer `_norm_upper` cumulative time, confirmation | 0.118 s | 0.115 s |
| Shared `Q.norm_squared` calls | 8,197 | 4,101 |
| Fraction arithmetic `forward` calls | 43,367 | 31,079 |
| Fraction `__new__` calls | 24,966 | 29,062 |
| `sqrt_upper` calls | 4,530 | 4,530 |
| `bounded` calls | 33,482 | 33,482 |
| Q `__post_init__` calls | 8,242 | 8,242 |

The exact 4,096 reduction in `Q.norm_squared` calls equals 256 matrices
times 16 cells. The arithmetic transformation is doing its intended work.
It also introduces one explicit Fraction constructor per changed cell,
while preserving all roots, bounds and reduced Q objects. Admission still
checks the numeric protocol and scans the payload once per reduced matrix,
not once per complete polynomial request. Other substantial work, including
ratio reduction and the independent consumer, remains outside this change.

These are instrumented, millisecond-rounded, overlapping cumulative times,
not extra wall-time measurements or an exact causal decomposition. The
saved profiles retain only 35 rows: `_native_norm_parts` being absent from
that list does not mean its cost or call count is zero. They cannot isolate
how much of the small net saving is consumed by the protocol scan, payload
scan, constructor choice, or other execution costs. No single mechanism is
asserted to explain the result.

The direct activation evidence gives no ordinary-runtime capability bug to
repair. The complete measured roundtrips still fail the material-gain gate.
Keep R31 rejected, perform no further identical timing, and do not relabel a
new implementation as an R31 success. A later structural representation
change would require its own source identity and qualification.
