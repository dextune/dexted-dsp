# miniDSP coefficient precision audit

**Tested library:** Dexted DSP `0.01` (installed Python distribution metadata: `0.1`).

Use this as a regression check when an EQ tool changes its coefficient export precision. The script reads the published FL12-derived coefficients (archived path `../../validation/minidsp_fl12/case.json`), emits a strict 1.10× gain request per export and independently rechecks each positive proof. The source case is a 96 kHz miniDSP EQ filter, not three devices.

From the repository root with the [Python package installed](../../README.md#quick-start):

```bash
python examples/20261201-minidsp-precision-audit/audit.py validation/minidsp_fl12/case.json
```

| Export | Observed result |
| :-- | :-- |
| Binary64 reference | PASS, proof rechecked |
| Ordinary rounding to binary32 | REJECT, CLI exit 1 |
| Published optimized binary32 | PASS, proof rechecked |

The script exits 0 only if it reproduces all three expected decisions, including the intentional rejection. A production gate should instead block the rejected export; Dexted does not repair it. See the source, caveats and response plot (archived path `../../validation/minidsp_fl12/README.md`). The strict cap is a chosen test policy; no playback device is tested.
