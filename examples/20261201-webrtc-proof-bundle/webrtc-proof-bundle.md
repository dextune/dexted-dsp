# Hand off a proof-bound WebRTC filter artifact

**Tested library:** Dexted DSP `0.01` (installed Python distribution metadata: `0.1`).

A release reviewer needs more than a passing check: they need to know the filter bytes they received are the checked bytes. This example builds a binary32 bundle from the pinned 48 kHz WebRTC high-pass coefficients (archived path `../../validation/webrtc_highpass/case.json`), then hands the bytes, proof and policy across two CLI calls. Use a trusted release manifest for the expected digest in production; the builder supplies it locally only to make this demo self-contained.

On Linux, from the repository root with the [Python package installed](../../README.md#quick-start):

```bash
EX=examples/20261201-webrtc-proof-bundle
OUT="$(mktemp -d)"
PIN="$(python "$EX/build_inputs.py" validation/webrtc_highpass/case.json "$OUT/input")"
dexted-dsp artifact-check "$OUT/input/coefficients.bin" --proof "$OUT/input/proof.json" \
  --policy "$OUT/input/policy.json" --expected-sha256 "$PIN" --output "$OUT/release.bundle"
dexted-dsp artifact-verify "$OUT/release.bundle" --policy "$OUT/input/policy.json" --expected-sha256 "$PIN"
```

Observed: the bundle is created locally; a separate verification process accepts it. Replacing the expected digest with 64 zeros makes verification fail. An accepted artifact reports `artifact_release_allowed: true` but `deployment_allowed: false`. This is integrity and mathematical verification, not signing, uploading or permission to deploy. The test cap is not a WebRTC requirement and this example does not launch WebRTC. See coefficient provenance (archived path `../../validation/webrtc_highpass/README.md`).
