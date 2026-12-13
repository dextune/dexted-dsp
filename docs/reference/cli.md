# Command-line interface

The CLI processes Dexted JSON, raw SciPy SOS JSON, AutoEq / Room EQ Wizard `.txt`, and CamillaDSP `.yml`/`.yaml` filter files offline without executing untrusted code or playing audio.

```bash
dexted-dsp check dev/examples/safe.json --output certificate.json
dexted-dsp verify dev/examples/safe.json certificate.json
dexted-dsp check-mask examples/filter-mask-verification/elliptic8_48k_sos.json --sample-rate 48000 --mask examples/filter-mask-verification/mask_spec.json
dexted-dsp check-phase-delay examples/filter-mask-verification/elliptic8_48k_sos.json --sample-rate 48000 --minimum-phase weak --delay-band 0:3000:0:25:18:passband --output phase_proof.json
dexted-dsp check-wcpg examples/filter-mask-verification/elliptic8_48k_sos.json --fmt q31 --topology df1 --output wcpg_proof.json
dexted-dsp check-rational-sos dev/examples/safe.json --output rsos_proof.json
dexted-dsp check-fdn fdn_spec.json --output fdn_proof.json
dexted-dsp check-tv-svf svf_box.json --output svf_proof.json
dexted-dsp headroom examples/dsp-quantization-failures/subbass_96k_rew.txt --sample-rate 96000 --check-stages --bibo-l1
dexted-dsp optimize-stages examples/dsp-quantization-failures/bad_stage_order_sos.json --pair-poles-zeros --scale-gains
dexted-dsp fixed-point-audit examples/filter-mask-verification/elliptic8_48k_sos.json --fmt q31
dexted-dsp export-cmsis examples/dsp-quantization-failures/subbass_96k_rew.txt --sample-rate 96000 --fmt df2t_f32 --output eq.h
# The following example deliberately fails the strict-gain condition (reporting Hz/dB witness):
dexted-dsp check dev/examples/hidden_peak.json --sample-rate 48000
```

| Exit code | Meaning |
|---|---|
| `0` | Certified, or certificate verified |
| `1` | Condition failed / certificate invalid |
| `2` | Invalid input or execution error |
| `3` | Unknown due to proof resource limits |

For automated deployment gates, accept **only zero**. A failed sufficient-condition certificate does not prove that every surrounding device or application is unstable.

[Full CLI contract](API.md) · [Test guide](../guides/TESTING.md)

## New commands

`dexted-dsp demo hidden-peak` demonstrates an exact global peak missed by a sampled grid. `dexted-dsp inspect dev/examples/safe.json --output proof.json --report report.md` produces bound/reason/proof envelope. Existing `verify` rechecks both v1 core and new inspection proofs. `unknown` exits 3. [Developer contract](../product/inspection.md).


## Inspection/v2 options

`dexted-dsp inspect input.json --region-bits 32 --output proof.json` includes exact cosine-domain peak intervals for one stable biquad. Input JSON may contain `sample_rate_hz: 48000`; this metadata is bound into the proof and validated by `verify`. Existing v1 proof commands remain supported. [Proof contract](../product/inspection.md).

## Bounded file boundary

Filter files are limited to **128 KiB**, and certificate files to **4 MiB**.
The CLI opens a regular file once and reads at most the configured cap plus one
byte. Duplicate object keys, nonfinite or oversized numeric tokens, excessive
nesting, unknown filter fields and trailing data are rejected before arithmetic.
The filter snapshot owns its ordered coefficients, declared precision, threshold
and optional sample rate. Inspection and verification use that same snapshot
throughout the request, even if the input path is subsequently changed.

Output paths that already alias the input through a symbolic or hard link are
rejected. This is file-input protection, not an atomic device deployment gate;
another process can still change paths after they have been checked.

## Supervised verification

`dexted-dsp check input.json --isolated --timeout 5 --output proof.json` includes
proof generation and independent verification in one disposable worker.
The deadline covers the whole child request. Linux address-space enforcement
defaults to 256 MiB; this is not a hard RSS quota. See the
[worker contract](worker.md) for supported platforms, explicit wall-only mode,
failure states, and the remaining industrial resource gates.

Use `measure-quality` with a trusted policy, a reference filter and a verified manifest to measure a deployed scalar cascade. See the [complete stereo workflow](../../examples/cmsis-realtime/cmsis-realtime.md). Use `fixed-point-audit --quantization truncate` for arithmetic shifts or `--quantization round` for a nearest-rounding model.

For Q15/Q31 firmware use [scalar deployment](cmsis-deployment.md) and `verify-deployment` with trusted policy and a separately reviewed `--expected-coefficients-sha256`. `export-cmsis --diagnostics` includes descriptive peak and per-stage headroom scans.
