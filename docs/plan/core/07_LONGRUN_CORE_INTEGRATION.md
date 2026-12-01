# 07. Connect the 24 records and 76 hours of input to actual core validation

[Core specification home](README.md) · [Existing dataset definition](../04_DATASET_AND_LONGRUN.md) · [Integration matrix](contracts/longrun-matrix.json)

## 1. What the existing tools do and do not do

In `tooling/longrun.py: run_record`, `--with-dexted` can call from_sos→certify_cascade→verify_cascade at the start of a record for a fixed `REFERENCE_SOS`. The preserved 6×30-minute bootstrap did not call the core. Do not relabel it as evidence of long-run core execution.

The current runner uses a 2-section reference filter and 3 SciPy numerical lanes and aborts the entire run with RuntimeError when it encounters an expected rejection or unknown. The industrial runner needs a caller-supplied immutable filter inventory, expected-failure controls, a per-case terminal ledger, and an independent runtime adapter. Build a **new runner** under `benchmarks/industrial/` rather than invalidating existing evidence hashes.

## 2. Three axes and success criteria

A (core) verifies the exact oracle truth, producer, proof consumer, and deployment bytes for each filter. B (data) checks state, roundoff, and block continuity in the actual processor. C (operations) tests time, memory, and recovery while a worker continues processing different verification jobs. Do not set industrial-qualified=true after passing only one axis.

Do not recertify a fixed filter for every sample. Certify each unique artifact, policy, and core build, then check caller identity and proof immediately before use on each record. Processing 1,000 long inputs with the same coefficients still covers one mathematically independent filter.

## 3. Preserve all 24 existing records

| Records | Individual duration | fs/channels | Total input record-hours |
|---|---:|---|---:|
| A01–A12 | 1800 seconds | 48000 Hz/2 | 6 |
| B01–B06 | 3600 seconds | 96000 Hz/2 | 6 |
| C01–C04 | 14400 seconds | 1000 Hz/8 | 16 |
| D01–D02 | 86400 seconds | 48000 Hz/2 | 48 |
| 24 total | | | 76 |

Do not change seeds, absolute sample positions, profiles, or frame counts in the existing manifest. The master corpus is about 93.0816 GB of f32 input. Repartitioning the same waveform does not create a new long record. Do not loop a short clip. Bind fs as metadata independent of the normalized transfer function. If a physical-Hz-specific filter is needed, use a separate design fixture.

## 4. New frozen filter inventory: at least 8 valid filters

F01 unity-margin-safe, F02 2-section lowpass, F03 4-section Butterworth, F04 8-section elliptic, F05 16-section mixed EQ, F06 32-section extended chain, F07 stable high-Q safe, and F08 compensated cascade. **Generate and freeze these 8 filters; their actual coefficients are not asserted to be present in today's manifest.** Record approved coefficients, precision, gamma, expected truth, proof source, and conditioning and tail information. Generation failure or an unresolved oracle is not a reason to delete a fixture slot.

Separate controls: NC01 exact hidden-peak failure, NC02 unity equality, NC03 unstable denominator, and NC04 forced resource unknown. Store NC04's underlying mathematical truth separately from its observed UNKNOWN. The production gate must block invalid or unstable inputs. If needed, process them only in a forensic sandbox; unsafe waveform processing must not be part of the mandatory release-allowed path.

The basic qualification comprises 24 records×8 valid filters = **192 record-filter runs**, totaling **608 filter-hours** of input duration. There are 4 runtime lanes: reference f64, deployment f32, partition f32, and an independent engine. Do not report 2,432 processing-lane-hours as 76 hours of unique input or as actual wall time. A separate f64 deployment matrix for products that deploy in f64 is additional scope.

At a minimum, each of the 192 runs needs an A core receipt and B finite-state checks. If the independent engine has not been implemented, do not count 3 lanes as 4. The 8 basic synthetic filters are not substitutes for at least 3,000 real product coefficient sets and 20 real records.

## 5. Runner pipeline and data structures

```text
freeze plan: record IDs + filter IDs + engine IDs + mutation IDs
for each unique filter:
    exact oracle -> typed ground truth (or unresolved)
    call actual Dexted -> serialize proof -> independent consumer
    record package path, source/wheel hash, coefficient bytes, gamma
for each scheduled record-filter:
    deployment gate checks receipt+actual payload+policy
    if blocked: persist terminal result and expected-control outcome
    else: process exact frame range with persistent independent channel state
    append checksummed JSONL; finalize summary only when all slots terminal
```

The new `CoreAdapter.prepare` records the actual installed package's `__file__`, distribution version, and wheel or source digest to detect calls to test stubs. Use instrumentation counters to check whether the `certify` and `verify` paths actually ran. The boolean `with_dexted=true` alone is not evidence of a core call. Do not share helpers between the shadow production adapter and the correctness oracle.

Required `case-result` fields: record, filter and engine IDs; planned and actual frames; input_sha256; deployment_coeff_sha256; core version, path and hash; producer math and execution statuses; consumer status; oracle truth; gate outcome; terminal reason; output, state and checkpoint hashes; state, energy and window metrics; and measured wall duration. Retain the last frame and partial digest before an error without confusing that digest with the final full digest.

## 6. Streaming, state, and precision tests

Use fixed chunk sizes 127/128/255/256/1024/4096/65536 and seeded-random sizes 1..8192. Freeze the policy for zero-length chunks and the final partial chunk. Channel state must be an independent `[section,delay,channel]` array matching the current input shape. On resume, check coefficients, policy, engine build, frame index, and state bytes.

For the same engine and arithmetic order, require bit equality across block partitions. Across engines or different FMA operation orders, compare against predefined per-filter tolerances instead. Do not call an ordinary float64 result exact truth. Implement the independent runtime as a Python reference recurrence or an adapter for a different codebase. Two lanes invoking the same reference engine are not independent engines.

Bind f32-vs-f64 tolerances to filter ID, input bounds, state and conditioning, and the operation model. The existing `3e-6` regression ceiling applies only to the reference filter, not to high-Q or 32-section filters in general. If there is no tolerance, record NOT_EVALUATED. Require zero NaN/Inf occurrences, zero frame loss, zero channel leakage, and zero stale resume events in all supported lanes.

## 7. Peak dwell, settling, and tail

76 hours of input alone do not ensure adequate excitation of a narrow peak. In addition to the full fixed manifest, generate sine dwell, multiple tones, and an impulse tail around the exact cosine-domain peak candidate. A single-mode `r^n` is only a hint; it does not capture transients from repeated poles or nonnormal state dynamics. Set the tail allowance using conservative C and r in `||A^n||≤C r^n` and input and state bounds, or leave it unresolved.

Excitation based on a display-only Hz approximation is an empirical test, not Hz certification. Do not trim an important long decay to improve reported timing. Separate observed finite output energy from a tail bound. Cover nonzero initial state in a separate regression lane. An H∞ bound is not a safety guarantee for every sample peak.

## 8. Failure injection and operational endurance

Required mutations: a one-block state reset, shared channel state, one missing or duplicate frame, chunk phase or RNG restart, a coefficient bit flip, stale proof, a relaxed threshold, a producer stub returning true, verifier bypass, a leftover success file after timeout, full disk, and mid-record kill followed by a resume mismatch. If an injection has no impact on measured values, strengthen the test workload to demonstrate detector sensitivity. Do not count the undetected injection as a pass.

Three 24-hour soaks and one 72-hour soak are separate **wall-clock** operational tests. Keep a mixed queue of safe, fail, unknown, and invalid verification jobs flowing. Measure request latency, RSS trends, worker recycling, backlog, and cancellation. Processing a fixed 76-record-hour corpus in 100 seconds does not meet these requirements.

## 9. Completion criteria

Require a terminal ledger for every scheduled slot, evidence of actual core calls, source and input hashes, negative-control detection results, independent runtime coverage, full-frame verification of all 192 runs, and accounting for 608 filter-hours. Keep qualification=false after any partial smoke run. Real filters and records, external review, and wall-clock soak remain separate gates. A synthetic long-run pass must not approve them.
