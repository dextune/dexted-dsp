# 04. Coefficient datasets and long-duration records

[Plan home](README.md) · [Manifest](manifests/long-signals-v1.json) · [Runner](tooling/longrun.py)

## 1. Beyond short tests

Do not generalize from one hidden peak and a few filters to industrial performance. Maintain three corpora: **coefficients** for mathematical correctness, **long waveforms** for state continuity, numerics and I/O in a real processing engine, and **operational event traces** for long-term deployment-tool reliability.

They may share a run ID, but do not combine counts, time, or ground-truth denominators. Testing one coefficient set for 1,000 hours does not yield 1,000 independent coefficient sets. Repeating a one-minute file 1,440 times does not create a new 24-hour field record.

## 2. Coefficient corpus: 100,000 synthetic and 3,000 actual exports

These are acquisition and generation targets. Preserve the existing nine-case comparison, 25-case design pilot, and 1,200-case EQ catalog separately.

| Set | Target | Scope | Truth and cautions |
|---|---:|---|---|
| C-ORD | 40,000 | Butterworth, Chebyshev, elliptic, EQ, and notch; mainly 1–16 SOS | Independent exact oracle; predeclare margin bins |
| C-HQ | 20,000 | High Q, pole radius near 1, very narrow peak | No grid oracle; include near Fs/2 |
| C-BOUND | 20,000 | Near gamma, equality, ±1 ULP, endpoints and multiple roots | Exact constant/rational cases and independent peak enclosures |
| C-ADV | 10,000 | Compensated sections, pole-zero cancellation, high intermediate gain, 17–32 SOS | Separate internal stability policy from overall response |
| C-INVALID | 10,000 | NaN, Inf, complex, nonunit a0, oversized, and malformed input | Invalid-input answer key, separate from mathematical truth |
| C-REAL | ≥3,000 | Final deployed coefficients from ≥3 real product projects | Verify use and retention rights; fixed holdout ≥1,000 |

Balance f32 and f64 among the 90,000 valid synthetic cases, stratifying by SOS counts 1, 2, 4, 8, 16, and 32. Resource limits may legitimately produce UNKNOWN at 32 sections; report that set separately. Store family, design parameters, normalized coefficients, deployed hex, precision, gamma, generator version, and oracle outcome per row.

Do not choose gamma solely from Dexted's estimated peak. Derive thresholds from an independent rational or interval method, and use separate families that construct exact equality. Do not remove a case after seeing that it failed.

## 3. Synthetic long-duration corpus: 24 configured records

The [JSON manifest](manifests/long-signals-v1.json) governs length, channels, seeds, and generators. Generate from absolute sample indices without restarting phase or RNG per chunk. Do not concatenate repeated short files.

| Group | Count × duration | Sample rate / channels | Record-hours | Purpose |
|---|---|---|---:|---|
| A01–A12 | 12 × 30 min | 48 kHz / stereo | 6 | Typical audio export, state boundaries, noise, transients |
| B01–B06 | 6 × 60 min | 96 kHz / stereo | 6 | Memory and long accumulated indices at higher rates |
| C01–C04 | 4 × 4 h | 1 kHz / 8ch | 16 | Slow instrumentation, multichannel drift, clocks, state isolation |
| D01–D02 | 2 × 24 h | 48 kHz / stereo | 48 | Long virtual input and restart/recovery baseline |
| Total | 24 | Mixed | **76** | **248 channel-hours** |

Retaining all samples as raw f32 takes **23,270,400,000 scalar samples = 93,081,600,000 bytes ≈86.689 GiB**. Use `duration × fs × channels × 4` without assuming compression. Plan several hundred GB of separate storage for one input, two comparator outputs, temporaries, and evidence. Commit manifests, generators, hashes and summaries, not the waveform binaries.

A01–A06 are the runnable pilot: **6 × 30 min = 3 record-hours**, or 1,036,800,000 scalar samples at 48 kHz stereo. A07–A12 apply new seeds to the same six waveform families. They are not 12 independent field environments.

### Six implemented waveform families

| Family | Composition | Long-run checks |
|---|---|---|
| sweep | Full-duration log sweep and nonrepeating counter noise | Phase continuity, sample index, low and high bands |
| multitone | Three frequencies, per-channel phase, and noise | Sustained excitation, channel isolation, amplitude and state |
| wideband | Time-varying noise amplitude and low-frequency component | Statistical shifts, accumulated error, full coverage |
| transients | Rare impulse-like events and noise | Chunk-spanning transients and reset detection |
| silence_recovery | Alternating active and silent intervals of different lengths | Restarts, tails, small values, recovery from silence |
| drift | Long frequency drift, slow DC change, and noise | Regular and irregular spans, long-run state, trends |

The final up to 60 seconds of each record are zero-input tail and count toward total duration. That is not a settling-time guarantee for arbitrary high-Q filters. Industrial adapters must derive tail length separately using pole/interval state bounds and customer tolerances.

## 4. Next extensions

Actual product qualification needs stronger stimuli than the six-family bootstrap. Implement these as separate work packages.

**Resonance dwell:** excite at a representative frequency from the independently isolated peak region and at offsets on both sides for long enough to compensate for a short sweep's limited dwell at a high-Q peak. Hz derived approximately from the exact peak region gives an approximate stimulus, not a proof of the full-band bound.

**Extreme behavior:** add impulse polarity, DC steps, near-Nyquist stimuli, tiny and subnormal values, stepped gain, high crest factor, and channel phase/correlation differences. Separate saturation and nonlinear limiters from the LTI model.

**I/O and state events:** trace gaps, duplicates, reordering, block lengths 127, 128, 129, 255, 256, 257, and 4093 frames, single-sample boundaries, save/restore, cancellation, device swaps, and coefficient changes. Certified endpoints do not certify the time-varying transition.

## 5. Field-duration target: at least 20 records of at least 30 minutes

The [external-source register](manifests/external-sources-v1.json) still marks acquisition PENDING. Do not insert invented paths or hashes.

| Class | Target | Rights and metadata | Meaning |
|---|---|---|---|
| Partner audio exports or use sessions | ≥8 × ≥30 min | Real record/playback pipeline, permission and privacy review | Verify actual product behavior |
| Partner continuous sensing and instrumentation | ≥6 × ≥4 h | Device, calibration, timestamps, units and gaps | Compare synthetic and field drift |
| Long sessions derived from public audio | ≥6 × ≥60 min | Original sources, license, edit order and offsets | Diverse real sounds, not continuous field captures |

MUSAN and LibriSpeech are potential music/speech/noise or speech sources ([S05](11_SOURCES_AND_BASELINE.md#s05), [S06](11_SOURCES_AND_BASELINE.md#s06)). Downloading them does not acquire real product coefficients. For a spliced composite, record `source_kind=derived_real_composite`, `continuous_capture=false`, and all splice details. Resampling or upmixing is not a new field measurement.

Customer data is private by default. The library's MIT license does not establish data rights. Confirm download, modification, redistribution and commercial-use terms, attribution, regional and privacy constraints, and retention dates. Do not include data in a repository or ZIP until those rights are established.

## 6. Required manifest fields

For field data: dataset_id, record_id, source_kind, original_source_uri, acquisition_status, rights_owner, permission_reference, license, attribution, continuous_capture, duration_seconds, sample_rate_hz, channels, dtype, unit, timezone/timebase, dropped_frames, original_sha256, transformed_sha256, transformation_recipe, parent_session_id, split_group, and consent/privacy_state.

For coefficients, also record product/design lineage, exported_coefficients_hex, a0 normalization recipe, precision, section order, sample rate, policy gamma, source commit, and transformation history. Keep computational inputs from display metadata. Retain both original and decoded wave hashes where available to track transcoding.

## 7. Grouped splits and leakage prevention

Do not scatter variants from similar product designs across development and holdout. Assign entire product, design-template, seed-lineage, and recording-session groups to a 60/20/20 development/validation/holdout split. The minimum 1,000 actual coefficients in holdout overrides percentages; report any shortage.

Crops, gain changes, duplicate channels, and resampled forms of one recording share a parent group. Combine content hashes with feature-based similarity checks because IDs can differ for the same waveform. New seeds in one synthetic family do not represent independent field environments.

Once holdout results guide an algorithm change, the original set is no longer fully blind. Record the change and obtain a new holdout for external evaluation without erasing the old results.

## 8. Length, uniqueness, and integrity gates

Count decoded frames rather than trusting headers. If read and expected sample counts differ, fail as TRUNCATED. Inspecting ten seconds is not a full run. Hash each stream end-to-end with SHA-256 and record actual processed frames.

Process chunks instead of loading the whole record into RAM; carry filter state across chunks. A distinct adapter handles large WAV constraints and container semantics. The bootstrap emits endian-specified raw `.f32le`; raw output has no header and must stay with its manifest.

Distinguish creating retained files from processing their samples. `waveform_retained=false` means every sample was generated and checked but the raw waveform was not saved. Reproduce from the same manifest, generator, and environment; different libm implementations are not assumed bit-identical. Share the exact retained raw artifact if identical external inputs matter.

## 9. If acquisition falls short

Continue synthetic evaluation when customer rights are unavailable, but leave the G3/G6 field-data and external-adoption requirements BLOCKED. Renaming a synthetic corpus industrial does not fulfill a field gate. Public data can evaluate methods without establishing representativeness for a particular product.

## 10. Recorded status

The manifest and generator configure 24 records. [Evidence](evidence/README.md) documents full streaming of the six-record pilot. All 24 records, 20 field records, 3,000 product coefficient sets, and 24/72-hour wall-clock soak are not completed results. This bootstrap is not an industrial PASS.
