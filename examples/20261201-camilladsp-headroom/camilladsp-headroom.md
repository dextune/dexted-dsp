# CamillaDSP headroom check before applying EQ

**Tested library:** Dexted DSP `0.01` (installed Python distribution metadata: `0.1`).

Use this before applying a fixed EQ chain to check that the gain stays below a chosen headroom cap. The [fixture](preset.json) is a minimal channel-0 pipeline excerpt using a public [CamillaDSP v4.1.0 Free biquad](https://github.com/HEnquist/camilladsp/blob/v4.1.0/exampleconfigs/all_biquads.yml). It is not a complete playable CamillaDSP configuration. The converter accepts only JSON excerpts with explicit Free coefficients, not YAML parsing, parametric filters, mixers or an arbitrary routing graph. Select the sample rate and the engine's represented coefficient precision explicitly.

From the repository root with the [Python package installed](../../README.md#quick-start):

```bash
EX=examples/20261201-camilladsp-headroom
OUT="$(mktemp -d)"
python "$EX/export_request.py" "$EX/preset.json" --sample-rate 44100 --precision float64 --cap 1.125 > "$OUT/pass.json"
dexted-dsp check "$OUT/pass.json" --output "$OUT/proof.json"
dexted-dsp verify "$OUT/pass.json" "$OUT/proof.json"
python "$EX/export_request.py" "$EX/preset.json" --sample-rate 44100 --precision float64 --cap 1.0 > "$OUT/fail.json"
dexted-dsp check "$OUT/fail.json"   # Expected exit 1: condition_failed
```

Observed: the strict 1.125 cap certifies and independently rechecks. The same filter fails a strict 1.0 cap; reusing the 1.125 proof for 1.0 also fails. The cap is an example policy, not an upstream limit. This checks the modeled fixed coefficients, not a running DSP engine or actual clipping with audio input. The [earlier coefficient replay](../../validation/runs/performance/20261201-110550-published-filter-comparison/README.md#decision-checks) documents the exact expected peak and source.
