# Portable proof from a SciPy SOS array

**Tested library:** Dexted DSP `0.04`.

Use this workflow after designing a cascade and choosing the final precision and strict gain ceiling. The [fixture](sos.json) contains two original illustrative second-order sections at 48 kHz. It is normalized to a0=1. For an exported row with a different a0, preparation divides all coefficients by a0 and then applies the chosen representation. Confirm that this matches the normalization used for deployment.

## Prepare, check, and verify

Start from the repository root with the installed package.

```bash
python -m pip install ./src/python
dexted-dsp prepare examples/20261203-portable-sos-proof/sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output request.json
dexted-dsp check request.json --output proof.json
dexted-dsp verify request.json proof.json
```

The last result is `{"verified": true}` with exit 0. Share the canonical request and proof with the reviewer. In an automated release use consecutive success conditions and retain the known-good deployment output until both checks pass. The expected threshold comes from the caller's policy. For byte-level deployment binding, see the [artifact workflow](../../docs/guides/USER_GUIDE.md).

To confirm rejection, repeat preparation with `--max-gain 0.1 --output rejected-request.json` and check that request. It exits 1. Also try `dexted-dsp verify request.json proof.json --max-gain 0.9`; it exits 1 because the proof and caller policy differ. Run `dexted-dsp check dev/examples/budget_limited.json --max-depth 0` to see exit 3. A JSON report on a nonzero exit is diagnostic data.

You can also verify the source directly by supplying the same representation and gain options:

```bash
dexted-dsp check examples/20261203-portable-sos-proof/sos.json --precision float32 --sample-rate 48000 --max-gain 1.0 --output proof.json
dexted-dsp verify examples/20261203-portable-sos-proof/sos.json proof.json --precision float32 --sample-rate 48000 --max-gain 1.0
```

For CamillaDSP configurations with distinct channel paths, set the same `--channel` on both commands. A canonical request retains the selected coefficients and the processing sample rate. Whole-band proofs bind the coefficients and gain policy. Optional rate metadata records how to interpret the model, and device configuration remains a separate check.

[CamillaDSP correction and CMSIS-DSP export replay](../20261203-proof-gated-eq-rollout/proof-gated-eq-rollout.md)
