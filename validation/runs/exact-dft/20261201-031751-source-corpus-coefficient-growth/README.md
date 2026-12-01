# RP-B01: How fast coefficient magnitudes grow on source-derived filters

Scheduled checkpoint: 2026-12-01 12:15 KST. Actual start: 2026-12-01 03:17:51 UTC. Tested project revision: `8b99b0f2b3aeb4b3ccaa749113d938e81b7e5d30`. [Preregistration](preregistration.md).

| Pinned source-derived inputs | Unique chains | Exact products | Fits centered 998,244,353 | Fits generic 61-bit bound | Largest actual magnitude |
|---|---:|---:|---:|---:|---:|
| Beocreate vendor presets | 17 | 328 | 0 | 34 | 774 bits |
| WebRTC high-pass coefficients | 3 | 18 | 0 | 6 | 155 bits |

FLINT and the existing Dexted schoolbook multiply produced identical integers at all 346 stages. All 20 final gain-gap polynomials and stability decisions also agreed. Beocreate chain identities were recovered from the original packed records. WebRTC inputs retain the recorded float32 coefficients. These are published source-derived cases evaluated offline, not deployment or adoption evidence. No measured timing, proof/certificate replay or executable transform was performed in this checkpoint.

The wider prime that covers the two earlier synthetic prototype chains is insufficient even for the first multiply in each source-derived chain. This is a representability negative, not just an overly conservative bound: no exact output here fits the centered interval. A generic 61-bit modulus ceiling covers 40/346 products by both the bound and the true values, without asserting such a modulus provides the required roots. Every product multiplies by a factor of at most three coefficients, and the padded transform lengths are just 4–32. The number of coefficients is small even when the actual integers are wide.

The 774-bit result is a property of the current dyadic representation and unnormalized stage order, not a lower bound for every equivalent encoding. Next compare specialized direct multiplication and FLINT, and evaluate exact removal of common factors and whether any normalized path can preserve proof bytes and consumer semantics. Only consider multi-prime transforms after conversion/recovery costs and a fair direct comparison are preregistered. The originating exact complex-field DFT construction remains unimplemented; this run tests neither that theorem nor a performance crossover.

## Reproduce

On the designated Dot VM at the tested revision, set `PYTHON` to Python 3.12 with `python-flint==0.9.0`; invoke the linked [Bash command](reproduce.txt) from the tested checkout, using core 0. Read input scope and origin in [Beocreate](../../../beocreate_banks/README.md) and [WebRTC](../../../webrtc_highpass/README.md); the archived coefficient data is reused without duplicating third-party fixtures. Check `gzip -dc raw.jsonl.gz` for the exact output rows. [Raw rows](raw.jsonl.gz) · [Summary](summary.json) · [Host](environment.txt) · [Hashes](input-sha256.txt) · [Manifest](manifest.json). Observed command exit: 0.
