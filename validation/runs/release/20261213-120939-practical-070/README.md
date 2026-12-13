# Dexted DSP 0.7.0 host qualification

This checkpoint covers Linux x86-64, Python 3.12.16 and the scalar CMSIS-DSP
v1.16.2 source at `d5717e454fec0337bef114a21f1d2d01d74f2701`. The
[manifest](manifest.json) identifies the source snapshot and artifact hashes.
No physical board or emulator was available for this run. Prior QEMU results
belong to the [0.5.1 checkpoint](../20261208-085404-cmsis-scalar-051/README.md).

## Deployment outcomes

The [frozen 87 cases](qualification.json) produced 64 approvals, 12 blocked
deployments and 11 undecided results. [Matched changes](changes.json) from
0.5.1 show 11 additional approvals and zero lost approvals. No reference-unsafe
case was approved. The separate reference remained unresolved for every Q31
application preset in the following table. An approval required the actual
transfer and hardware proof consumers to accept the serialized bundle.

| Fixed input order, 11 holdout applications | Approved | Blocked | Undecided |
| --- | ---: | ---: | ---: |
| 0.5.1 Q31 | 3 | 0 | 8 |
| 0.7.0 Q31 | 11 | 0 | 0 |
| 0.7.0 Q15 | 0 | 4 | 7 |

The [synthetic 1,000-case corpus](synthetic.json) passed all eight cohorts.
The [upstream kernel audit](official.json) also passed for five export formats.

## Preset latency

We timed Q31 export including its internal checks and one detached replay on
success. The input was parsed before timing, with 48 kHz, 0.25 FS and gain
cap 2.5. Each version used its default stage selection with diagnostics off.
The new version preserved the input order and approved all eight. Earlier
approved selections can have different digests. Keep any production digest
pinned until the new tap image has been reviewed.

| 10-stage preset | 0.5.1 result | Old p50 s | New p50 s | New p95 s |
| --- | --- | ---: | ---: | ---: |
| Apple AirPods Max | bound inconclusive | 8.608 | 0.073 | 0.106 |
| Audeze MM-100 | bound inconclusive | 25.106 | 0.060 | 0.071 |
| Bose QuietComfort 45 | deployment approved | 15.051 | 0.116 | 0.218 |
| HIFIMAN Arya Organic | bound inconclusive | 11.894 | 0.120 | 0.230 |
| Truthear Hexa | deployment approved | 17.010 | 0.107 | 0.266 |
| Sony IER-M7 | deployment approved | 22.504 | 0.120 | 0.192 |
| Simgot Audio EW100P | deployment approved | 9.796 | 0.116 | 0.369 |
| Bose QuietComfort 20 | bound inconclusive | 45.464 | 0.119 | 0.297 |

[Baseline](baseline.json) uses five complete rounds per preset, in catalog order.
[Candidate](latency.json) uses 30 consecutive trials per preset, with nearest-rank
p95. Median of the eight p50 values was 16.031 s on the baseline and 0.116 s
on the candidate. The runs shared a virtual host with variable load and used
different schedules. The magnitude of this reduction is machine-dependent.
A rejected export omits the detached replay. CPU and wall samples are included.
The earlier eight cases helped select the order heuristic.

The actual 48-stage REW preset used 0.5 FS and gain cap 1.0. Over 30 Q31
trials it passed at p50 2.484 s, p95 3.181 s and maximum 3.358 s.
Its register peak upper bound was 0.968780 FS. The 87-case report also contains
single-run application timings and a separate mild repeated synthetic cascade.

## Signal quality and ordering

[Quality records](quality.json) cover the eight earlier AutoEq fixtures and
[ten additional devices](../../../oracle/cmsis_practical_070.json) from the same
upstream snapshot. In original order 18/18 passed deployment, versus 17/18
by ascending radius. Meze 99 Classics was inconclusive after reordering.
This supports trying the input order first. The response metric is evaluated
on 8,192 log-spaced frequencies from 20 Hz to 20 kHz. The worst input-order
difference was approximately 0.000120 dB. This does not measure time-domain
quantization error.

The four tones each use 0.06 FS for 48,000 samples, followed by 48,000 zeros.
Sony IER-M7 in input order measured 61.91 dB SNR, 81.24 dB AC SNR and
−83.35 dBFS RMS in the last 12,000 zero-input samples. It reached a nonzero
constant state. The [installed-wheel example](example-quality.json) applies
a 0.1 dB response limit. Application owners should select their own limits.

## Stereo host execution

The [three host runs](stereo.json) use the same reviewed Q31 tap image and
kernel. Each run checks 131,072 samples and 2,048 complete channel states.
Timing includes input validation and processing for two channels of ten
sections over 64 frames. The 48 kHz deadline is 1,333.333 microseconds.

| Run | p50 µs | p95 µs | Maximum µs | Deadline misses / 1,024 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2.9035 | 3.503 | 11481.681 | 2 |
| 2 | 3.0520 | 4.305 | 27.710 | 0 |
| 3 | 2.3820 | 2.414 | 22.033 | 0 |

The last host harness additionally exercises the board runner with an injected
counter before the timed run. The two misses in run 1 remain recorded.
The host audio buffers and filter instances use 1,408 bytes, the meter uses
4,120 bytes and the read-only coefficients occupy 200 bytes. These sizes
exclude stack, drivers and other test code. Board cycles, physical memory use
and hardware deadline compliance remain unmeasured.

## Reproduction

Run from an installed checkout. Supply a clean pinned CMSIS-DSP checkout and
a directory for AutoEq fixtures. Omit `--fetch` for a prepopulated offline cache.
Use the [stereo guide](../../../../examples/cmsis-realtime/cmsis-realtime.md)
for header extraction, measurement and the physical board port.

```bash
mkdir -p build
python dev/tools/validation/qualify_cmsis_scalar.py --output build/synthetic.json
python dev/tools/validation/qualify_cmsis_release.py --autoeq-dir "$AUTOEQ" --fetch --trials 30 --output build/qualification.json
python dev/tools/validation/qualify_cmsis_practical.py --autoeq-dir "$AUTOEQ" --fetch --trials 30 --output build/latency.json
python dev/tools/validation/qualify_cmsis_practical.py --autoeq-dir "$AUTOEQ" --fetch --mode quality --output build/quality.json
python dev/tools/validation/verify_official_cmsis_dsp.py --cmsis-dir "$CMSIS_DSP"
python dev/tools/validation/measure_cmsis_realtime.py --cmsis-dir "$CMSIS_DSP" --output build/stereo-run.json
```

To reproduce the historical comparison, import the 0.5.1 package from
`f3effe7` and pass the same eight decoded inputs to the timing routine in
`qualify_cmsis_practical.py`, one trial per preset in each of five rounds.
