# WebRTC APM high-pass: source-derived offline check

This fixture represents **one upstream three-biquad high-pass family at three
sample rates**. Its coefficients are the fixed binary32 values instantiated
by [WebRTC's high-pass class at the pinned source revision][source], with an
explicit `a0=1` added to each row. The [pinned cascade implementation][cascade]
subtracts the two stored feedback terms; SOS denominator signs do not change.

The strict whole-band condition `max |H| < 1.0` (0 dB) is a **Dexted
exploratory test condition**, not an upstream WebRTC requirement. The
[original design change][change] describes a 90 Hz cutoff, 0.5 dB passband
ripple and 80 dB stopband attenuation. This checks the ideal fixed-coefficient
transfer function, not a compiled WebRTC build or browser audio path. It does
not show a WebRTC defect, an audible effect, a clipping issue, Dexted adoption,
or an independently verified production deployment.

## Reproduce

From the Dexted repository root, use a Python environment with NumPy 2.3.5,
SciPy 1.17.0 and SymPy 1.14.0. The compact [fixture](case.json) stores exact
binary32 bit patterns in hex, independent of decimal formatting.

```bash
python -m pip install numpy==2.3.5 scipy==1.17.0 sympy==1.14.0
PYTHONPATH=src python tools/reproduce_webrtc_highpass.py
```

To verify extraction as well, download the bytes of the pinned source and
supply its local path:

```bash
curl -fsSL 'https://webrtc.googlesource.com/src.git/+/abec0c51cc761fba91e27ccd6294ccd65fbab84e/modules/audio_processing/high_pass_filter.cc?format=TEXT' \
  | base64 -d > /tmp/webrtc-high-pass.cc
PYTHONPATH=src python tools/reproduce_webrtc_highpass.py --source /tmp/webrtc-high-pass.cc
```

The source check compares both Git blob SHA-1 and raw SHA-256, extracts the
nine rows, and checks exact nearest-binary32 rounding of every decimal literal.
No WebRTC source file is bundled. The upstream feedback implementation was
inspected at blob `53c9d155062b8a1eb4d8c21f556548b3784496cf` but was not built.

## Observed result

Local run on Dexted base `9ccbdd329312cf45ad1f4bc9b69b363893e7caff`.
The [full record](results-20261129.json) records original bytes verification
and the tool versions.

| Sample rate | Exact SymPy oracle and Dexted | 1,024-point grid | 65,537-point grid |
| --- | --- | ---: | ---: |
| 16 kHz | Pass, inspection independently reverified | 0.9999838928 | 0.9999878427 |
| 32 kHz | Reject strict unity | 0.9999487008 | 1.0000311162 |
| 48 kHz | Pass, inspection independently reverified | 0.9999028945 | 0.9999540056 |

Both SciPy grids include DC and Nyquist. Only the finer grid detects the
crossing at 32 kHz. The independent rational witness evaluates the squared
ideal gain at `cos(omega) = 9997115/10000000` and proves it is **greater
than one**, with estimated linear gain 1.0000313301 near 122.34 Hz. This
is one witness, not a claim about the exact global maximum. The accepting
16 and 48 kHz inspection proofs were checked against the original
coefficients, sample rate, float32 precision and test threshold.

## Attribution

The coefficient data is extracted from `high_pass_filter.cc`.
Copyright (c) 2012 The WebRTC project authors. All Rights Reserved.
The upstream [BSD-style license](LICENSE.webrtc.md) and
[additional patent grant](PATENTS.webrtc.md) accompany this data.
No upstream affiliation or endorsement is implied.

[source]: https://webrtc.googlesource.com/src.git/+/abec0c51cc761fba91e27ccd6294ccd65fbab84e/modules/audio_processing/high_pass_filter.cc
[cascade]: https://webrtc.googlesource.com/src.git/+/abec0c51cc761fba91e27ccd6294ccd65fbab84e/modules/audio_processing/utility/cascaded_biquad_filter.cc
[change]: https://webrtc.googlesource.com/src.git/+/a806731feaeed38dff0ef738f70efb8a9441aa38
