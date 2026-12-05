# Piecewise passband and stopband mask verification

**Tested library:** Dexted DSP `0.3.0`

Standard DSP filter specifications define **piecewise frequency masks**: a passband floor and ripple ceiling over `[0, f_pass]` alongside stopband attenuation limits over `[f_stop, f_s / 2]`. Finite FFT grids can miss narrow passband notches, Cauer/elliptic equiripple lobes, or transition-edge stopband leaks.

This workflow certifies an 8th-order elliptic low-pass filter (`f_s = 48 kHz`) against a strict two-band specification (`dexted-dsp/mask/v1`) and catches a 6th-order candidate whose transition edge leaks by `0.27 dB` at `5200 Hz`.

## Files in this folder

- [elliptic8_48k_sos.json](elliptic8_48k_sos.json) — 8th-order elliptic low-pass SOS (`float64`, `48 kHz`) that satisfies the mask
- [elliptic6_48k_sos.json](elliptic6_48k_sos.json) — 6th-order candidate that violates the `-52.0 dB` stopband ceiling at `5200.00 Hz` (`-51.73 dB`)
- [mask_spec.json](mask_spec.json) — Passband `[0..4000 Hz, -0.50..+0.05 dB]` + stopband `[5200..24000 Hz, < -52.0 dB]`

## CLI workflow

```bash
# 1. Reject the 6th-order candidate with an exact Hz/dB witness (exits 1)
dexted-dsp check-mask examples/filter-mask-verification/elliptic6_48k_sos.json \
  --sample-rate 48000 \
  --mask examples/filter-mask-verification/mask_spec.json

# 2. Certify the 8th-order filter and emit a portable mask/v1 proof (exits 0)
dexted-dsp check-mask examples/filter-mask-verification/elliptic8_48k_sos.json \
  --sample-rate 48000 \
  --mask examples/filter-mask-verification/mask_spec.json \
  --output mask_proof.json

# 3. Independently re-verify the serialized mask proof (exits 0)
dexted-dsp verify examples/filter-mask-verification/elliptic8_48k_sos.json mask_proof.json \
  --sample-rate 48000 \
  --mask examples/filter-mask-verification/mask_spec.json
```

Inline `--band low_hz:high_hz:[min_db]:[max_db][:label]` flags work without a JSON mask file:

```bash
dexted-dsp check-mask examples/filter-mask-verification/elliptic8_48k_sos.json \
  --sample-rate 48000 \
  --band 0:4000:-0.5:0.05:passband \
  --band 5200:24000::-52:stopband
```

## Python API

```python
from dexted_dsp import BandSpec, check_mask

bands = [
    BandSpec.from_db(0.0, 4000.0, min_db=-0.5, max_db=0.05, label="passband"),
    BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label="stopband"),
]

failed = check_mask("examples/filter-mask-verification/elliptic6_48k_sos.json", bands, sample_rate_hz=48000.0)
print(failed.summary())
# CheckResult[BLOCKED (condition_failed/completed) at 5200.00 Hz: gain 0.00259108 (-51.73 dB) >= ceiling 0.00251189 (-52.00 dB), schema=dexted-dsp/mask/v1]

passed = check_mask("examples/filter-mask-verification/elliptic8_48k_sos.json", bands, sample_rate_hz=48000.0)
assert passed.verified
```
