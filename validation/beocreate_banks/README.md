# Beocreate v11 speaker banks: exploratory offline coefficient audit

This pilot replays, without hardware I/O, the coefficients that pinned
HiFiBerry software would pack for **ten vendor-shipped Bang & Olufsen speaker
presets**. It is an independent input source for Dexted, not an independent
execution or a device deployment. All presets here target the Beocreate
Universal v11 layout at 48 kHz.

| Input and result | Count |
|---|---:|
| Channel banks, including flat banks | 40 |
| Nonidentity channel banks | 36 |
| Unique ordered nonidentity SOS chains (6–15 sections) | 17 |
| Dexted positive certificates rechecked by its verifier | 16 |
| Exact rejection at the exploratory cap | 1 |
| Unknown / SymPy verdict mismatches | 0 |

The exploratory policy is **strict peak gain below 2.0×** over the full
Nyquist band. It is **not a manufacturer specification**. Every denominator
passes integer stability checks. The sole rejection, Beovox S80 channel A,
also failed the separate exact rational SymPy root count. Its 65,537-point
inclusive SciPy grid estimates **3.194259× near 34.790 Hz**; the grid itself
is neither an exact peak bound nor a proof. This is not a diagnosis of a
vendor defect: a higher gain can be intentional equalization.

## Pinned sources and licenses

- [HiFiBerry dspprofiles speaker presets](https://github.com/hifiberry/dspprofiles/tree/5d8945541d328fe03f05d9e543363c3964cb829a/speaker-presets),
  [v11 profile map](https://github.com/hifiberry/dspprofiles/blob/5d8945541d328fe03f05d9e543363c3964cb829a/beocreate/beocreate-universal-11.xml) and
  [package install rules](https://github.com/hifiberry/dspprofiles/blob/5d8945541d328fe03f05d9e543363c3964cb829a/debian/rules),
  revision `5d8945541d328fe03f05d9e543363c3964cb829a`. The preset data
  originate from Beocreate 2 and are identified as MIT, Copyright 2017
  Bang & Olufsen, in the vendor's [verbatim notice](dspprofiles-NOTICE.txt).
- [HiFiBerry DSP device packing code](https://github.com/hifiberry/hifiberry-dsp/blob/257412d1aa005d6697a5acfd6f67ae393f250e9c/src/hifiberrydsp/hardware/adau145x.py),
  revision `257412d1aa005d6697a5acfd6f67ae393f250e9c`. The
  [verbatim MIT license](hifiberry-dsp-LICENSE.txt) credits Modul 9/HiFiBerry.
  This repository does not vendor or run the full toolkit.

The reproducer reads the pinned Git blobs, verifies the writer's SHA-256,
and invokes only the pinned `decimal_repr` and `write_biquad` definitions
with a successful mock write sink. It uses the profile's four 16-slot banks,
records their complete packed words in `b2,b1,b0,-a2,-a1` order, and
decodes signed integers divided by `2^24` as exact dyadic values represented
in binary64. Identity rows remain in the source records but are stripped
for ordered-chain deduplication. The [raw report](results-20261129.json)
keeps all 40 records, their preset blob IDs and channel metadata, the
17 verdicts, and version and source fingerprints.

## Reproduce

From the root of this Dexted DSP Git checkout, using Python 3.13:

```sh
git clone https://github.com/hifiberry/dspprofiles.git /tmp/beocreate-dspprofiles
git clone https://github.com/hifiberry/hifiberry-dsp.git /tmp/beocreate-hifiberry-dsp
python3.13 -m venv /tmp/dexted-beocreate-env
. /tmp/dexted-beocreate-env/bin/activate
python -m pip install --only-binary=:all: \
  numpy==2.3.5 scipy==1.17.0 sympy==1.14.0 python-flint==0.9.0
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python validation/beocreate_banks/reproduce.py \
  --profiles /tmp/beocreate-dspprofiles --toolkit /tmp/beocreate-hifiberry-dsp \
  --output /tmp/dexted-beocreate-new.json
```

Any local copies containing the pinned commits also work. The benchmark
script itself does not fetch anything, does not open a hardware device and
refuses to overwrite a result. The default engine limits are depth 48 and
20,000 nodes. The separate exact audit uses SymPy with the FLINT rational
ground type. Compared verdicts and the S80 observation are checked before
the report is produced.

## Evidence boundary

This verifies only the packed coefficient model of the bank. The pilot
does not check a complete applied channel graph, including enable,
inversion, gain blocks or delays, nor intermediate sample arithmetic,
headroom, or the acoustic response. No bank was read from or written to a
physical device. The 17 chains come from one manufacturer source; they
are not 17 independent deployments, production-corpus entries, or
evidence of passing a hardware/integration qualification gate.
