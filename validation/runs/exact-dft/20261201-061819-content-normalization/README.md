# RP-B01: Exact content extraction does not improve prime coverage

Scheduled 2026-12-01 15:15 KST. Actual start 2026-12-01 06:18:19 UTC.
Tested `65315a98e8c9dc26cd459f2d8ed2f35dddb5e775`, Dot VM CPU 0.
No source or production changes. These are the same source-derived
17 Beocreate and three WebRTC SOS chains profiled earlier.

| Product inputs | Largest exact output | Safely fits 998244353 | Fits illustrative 61-bit ceiling |
|---|---:|---:|---:|
| Original integer arrays | 774 bits | 0/346 | 40/346 |
| Remove each input's common power of two | 763 bits | 0/346 | 40/346 |
| Remove each input's full positive integer content | 763 bits | 0/346 | 40/346 |

Safe admission uses a conservative magnitude bound rather than counting
only actual output magnitudes; both methods give the same counts here.
Common powers of two reduce exact output bit length in 297 products;
full content reduces it in 298. Neither admits even one additional
product at either ceiling. The 61-bit number is a capacity illustration,
not a selection or verification of a transform modulus or root.

## Exactness and proof replay

The output-indexed direct three-term convolution, FLINT, and unchanged
Dexted multiplication agreed on every original array coefficient. For
nonzero integer content `g_a, g_b > 0`, bilinearity gives the original
product as `g_a g_b ((a/g_a)*(b/g_b))`. Both extraction lanes agree with
FLINT on the smaller products and then restore the original integer
arrays including padded zeros. Three additional synthetic zero/sign
controls pass. For every chain the restored integer gap and stability
match the engine, and every gap digest matches the prior pinned run.

The isolated harness substitutes only the restored gap before the
unchanged v1 proof producer. Both lanes reproduce byte-identical
canonical v1 reports for all 20 chains (18 certified, two rejected).
All 18 positive proofs per lane verify through the unchanged consumer.
This does not show that a modified implementation preserves admission
or resource-exhaustion semantics on arbitrary inputs, and is not a
witness-format change. The 35 focused regression tests pass.

## Decision and reproduction

Do not prioritize content extraction as a route to a single-prime
transform on this corpus. The next fair comparison is the direct
three-term kernel versus FLINT at the same contract, measuring input
conversion, reconstruction and then end-to-end proof generation and
verification separately, with the recorded VM profile and a frozen
timing protocol. The Exact DFT manuscript algorithm was not implemented
or tested; zero timing trials ran here. Keep both research axes.

At the tested revision, take the frozen command from the evidence
commit. Set `PYTHON` to Python 3.12 with `python-flint==0.9.0`. Run
[the frozen command](reproduce.txt) from the checkout root, on a host
with CPU 0 allowed. Then run:

```sh
PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  timeout 150 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -p 'test_dexted_dsp.py'
```

[Preregistration](preregistration.md) · [Lossless product records](controls.jsonl.gz)
· [Summary and record field order](summary.json) · [Manifest](manifest.json)
· [Regression log](tests.log).
