# Command-line interface

Run these examples from the repository root with the [0.7.0 checkout installed](../guides/USER_GUIDE.md#2-installation-choices). The CLI reads Dexted JSON, SciPy SOS JSON and AutoEq or Room EQ Wizard text files. Install `.[camilladsp]` for CamillaDSP YAML. All commands below run offline.

## Check and replay a filter

```bash
set -eu
work=$(mktemp -d)
safe=dev/examples/safe.json
dexted-dsp check "$safe" --output "$work/certificate.json"
dexted-dsp verify "$safe" "$work/certificate.json"
dexted-dsp check-rational-sos "$safe" --output "$work/rational.json"
dexted-dsp verify "$safe" "$work/rational.json"
dexted-dsp check-wcpg "$safe" --fmt q31 --topology df1 --output "$work/wcpg.json"
dexted-dsp verify "$safe" "$work/wcpg.json" --fmt q31 --topology df1
```

## Inspect an EQ and export a floating-point header

```bash
set -eu
work=$(mktemp -d)
eq=examples/dsp-quantization-failures
mask=examples/filter-mask-verification
sos="$mask/elliptic8_48k_sos.json"
dexted-dsp check-mask "$sos" --sample-rate 48000 --mask "$mask/mask_spec.json"
dexted-dsp check-phase-delay "$sos" --sample-rate 48000 --minimum-phase weak \
  --delay-band 0:3000:0:25:18:passband --output "$work/phase.json"
dexted-dsp headroom "$eq/subbass_96k_rew.txt" --sample-rate 96000 --check-stages --bibo-l1
dexted-dsp optimize-stages "$eq/interstage_clip_sos.json" --pair-poles-zeros --scale-gains
dexted-dsp fixed-point-audit "$sos" --fmt q31 --quantization truncate
dexted-dsp export-cmsis "$eq/subbass_96k_rew.txt" --sample-rate 96000 --fmt df2t_f32 --output "$work/eq.h"
```

Use `--quantization truncate` to model arithmetic right shifts in the fixed-point audit. Use `--quantization round` for a nearest-rounding model. The floating-point export verifies the represented transfer function.

## Deploy scalar Q31 and check quality

The one-stage [firmware workflow](../../examples/cmsis-scalar-release/cmsis-scalar-release.md) supplies a separately reviewed digest. Keep the policy and digest in the downstream build configuration. Change either only after review.

```bash
set -eu
work=$(mktemp -d)
example=examples/cmsis-scalar-release
digest=$(cat "$example/expected-coefficients.sha256")
dexted-dsp export-cmsis "$example/preset.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$digest" --manifest "$work/release.json"
dexted-dsp verify-deployment "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$digest" --output "$work/release.h"
dexted-dsp verify-deployment "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$digest" --header "$work/release.h"
dexted-dsp measure-quality "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$digest" --reference "$example/preset.json" \
  --max-response-error-db 0.1 > "$work/quality.json"
```

The consumer extracts the verified header with `--output` and compares existing header bytes with `--header`. Stop on any nonzero exit, even when a previous header remains on disk. `--diagnostics` adds descriptive scans during export. A pinned coefficient digest preserves the supplied stage order. See [stage selection and input limits](cmsis-deployment.md#policy-export-and-replay).

Quality limits are independent of the scalar deployment proof. Without thresholds, `measure-quality` reports `quality_passed: null`. The example sets a response limit of 0.1 dB. Set `--min-snr-db` and `--max-silence-dbfs` according to the application. See the [10- and 48-stage examples](../../examples/cmsis-realtime/cmsis-realtime.md).

## Feedback networks and time-varying filters

```bash
set -eu
work=$(mktemp -d)
cat > "$work/fdn.json" <<'JSON'
{
  "type": "fdn", "precision": "float64",
  "mixing_matrix": [[0.5, 0.5], [0.5, -0.5]],
  "absorption_channels": [[[0.25, 0, 0, -0.5, 0]], [[0.25, 0, 0, -0.5, 0]]]
}
JSON
cat > "$work/svf.json" <<'JSON'
{
  "type": "tv_svf", "mode": "parameter_box",
  "g_min": 0.1, "g_max": 0.4, "k_min": 0.5, "k_max": 1.5, "contraction": 0.99
}
JSON
dexted-dsp check-fdn "$work/fdn.json" --output "$work/fdn-proof.json"
dexted-dsp verify "$work/fdn.json" "$work/fdn-proof.json"
dexted-dsp check-tv-svf "$work/svf.json" --output "$work/svf-proof.json"
dexted-dsp verify "$work/svf.json" "$work/svf-proof.json"
```

## Exit codes

To see a deliberate strict-gain rejection, run `dexted-dsp check dev/examples/hidden_peak.json --sample-rate 48000`. Expect exit 1 and a diagnostic witness.

| Exit | Interpretation |
| --- | --- |
| `0` | The requested operation succeeded. Check which policy and optional quality limits were applied. |
| `1` | A mathematical check, proof replay or requested quality limit failed. |
| `2` | Invalid input, a policy or artifact mismatch, or an execution error. |
| `3` | The checker could not decide within its resource budget. |

Accept only exit 0 in a build. A mathematical failure alone does not establish physical device instability.

[Full CLI contract](API.md) · [Test guide](../guides/TESTING.md)

## Inspection and peak intervals

Run `dexted-dsp demo hidden-peak` to see how a sampled grid can miss a gain violation. For a stable biquad, `--region-bits 32` requests exact cosine-domain intervals containing its peak. If the input includes `sample_rate_hz`, the proof binds that value and the verifier checks it.

```bash
set -eu
work=$(mktemp -d)
dexted-dsp inspect dev/examples/safe.json --region-bits 32 --output "$work/proof.json" --report "$work/report.md"
dexted-dsp verify dev/examples/safe.json "$work/proof.json"
```

See the [inspection proof contract](../product/inspection.md) for the report fields and supported schemas.

## File limits

| File | Maximum size |
| --- | ---: |
| Filter request | 128 KiB |
| Proof or CMSIS deployment bundle | 4 MiB |
| Header supplied to `verify-deployment --header` | 64 KiB |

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
