# RP-B01: Exact SOS multiplication, paired equal-contract VM comparison

**Decision: do not switch the cascade to FLINT.** End-to-end median changes were -0.05% and +0.20%; the candidate did not reach the preregistered 5% improvement in either fresh process. With conversion and bounds included, the kernel median was slower by 60.23% and 61.62%. End-to-end p95 changes were -1.86% and -1.25%, and direct/direct null median shifts were +0.48% and +0.13%. Negative percentages mean lower elapsed time. No production change.

The previous [content-normalization checkpoint](../20261201-061819-content-normalization/README.md) did not measure time. This is the first same-contract timing for these operands, not a before/after improvement between revisions.

## Exactness controls

The archived Beocreate and WebRTC coefficient sources rebuilt the same 17 banks and three WebRTC filter chains. All 346 products matched the output-indexed direct oracle, current production scatter loop, and guarded FLINT wrapper. The wrapper performs the same nonempty, per-operand and conservative bit-budget checks and restores each result to the same padded Python list. Preflight reproduced all 20 canonical v1 report hashes from the previous archive, reverified 18 positives with the unchanged rational consumer after JSON decoding, and independently refused the two expected negative reports. The seven small controls include zero, sign, trailing zero, both empty operands separately, an oversized input, and individually allowed inputs whose combined conservative estimate is refused. Input and driver hashes are recorded before timing.

## Measured batches

| VM process | Contract | Direct A p50/p95/p99 (ms) | B p50/p95/p99 (ms) | B/A change in p50 | Median paired change |
| --- | --- | --- | --- | ---: | ---: |
| 1 | End-to-end | 820.528 / 849.587 / 869.531 | 820.092 / 833.780 / 835.771 | -0.05% | -0.17% |
| 1 | Guarded kernel | 2.242 / 2.391 / 2.620 | 3.593 / 3.836 / 4.010 | +60.23% | +61.04% |
| 1 | Direct/direct null | 818.521 / 841.616 / 841.824 | 822.485 / 868.419 / 890.641 | +0.48% | +0.29% |
| 2 | End-to-end | 825.382 / 852.940 / 858.554 | 827.012 / 842.257 / 891.220 | +0.20% | +0.21% |
| 2 | Guarded kernel | 2.231 / 2.307 / 2.469 | 3.606 / 3.757 / 3.994 | +61.62% | +62.64% |
| 2 | Direct/direct null | 826.009 / 849.965 / 859.747 | 827.093 / 837.894 / 927.280 | +0.13% | +0.19% |

Each process measures 30 paired batches per contract with reversed starting order and two warm-up pairs, using the same seeded case order. End-to-end is a batch of 20 chains: producer, canonical JSON serialization and decoding, and unchanged consumer for the positives. Guarded kernel is a batch of 346 padded Python list-to-list products, including FLINT conversions and the common budget. The direct/direct null uses the complete workflow. Isolated multiplication with preconstructed FLINT inputs took 0.258 ms and 0.266 ms p50 per batch; it excludes conversion, range guards, padding and both proof stages, so it is *not* a matched speedup. Per-process peak RSS is in the raw logs and includes both backends; it is not a per-backend memory comparison. Elapsed and process CPU nanoseconds are archived per batch; p95/p99 are descriptive nearest-rank observations, not statistical bounds.

[python-flint 0.9.0 reference](https://python-flint.readthedocs.io/en/latest/fmpz_poly.html) documents the exact integer representation and coefficient extraction. This run compares a conventional library, not the Exact DFT manuscript's algorithm. Positive control matches are on already exposed inputs and do not imply performance on larger degrees or deployment validation. Any future crossover test must preregister larger valid or reusable inputs and measure the same workflow as well as intermediate kernels.

## Reproduce and inspect

Tested public commit `29e425be9673e6a31c148894366cce55f5fe79b4` (tree `b350b38e5d52218cf405dda95da458cfab046a1d`), start `2026-12-01T07:18:20Z`; AMD EPYC 9V74, single VM logical CPU 0, CPython 3.12.14, python-flint 0.9.0 / FLINT 3.6.0. The [original driver hash](frozen.sha256) is reproducible by appending exactly one LF to the archived driver; only the empty final line was normalized for publication. The file used for timing otherwise matches byte-for-byte, and the samples were not regenerated. Read the frozen [preregistration](preregistration.md), [commands](reproduce.txt), [driver](driver.txt), [input hashes](inputs.sha256), [environment](environment.txt) and [manifest](manifest.json). From the root of the tested source checkout, use the absolute path to a copy of this evidence directory as `EVIDENCE` and a Python interpreter with the versions above:

```bash
export PYTHON=/absolute/path/to/venv/bin/python
export EVIDENCE=/absolute/path/to/evidence-directory
export PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
sha256sum -c "$EVIDENCE/inputs.sha256"
(cd "$EVIDENCE" && sha256sum -c driver.sha256)
timeout 120 taskset -c 0 "$PYTHON" "$EVIDENCE/driver.txt" freeze
# The ordered operands must match the following frozen digest.
for pass in 0 1; do
  timeout 120 taskset -c 0 "$PYTHON" "$EVIDENCE/driver.txt" "$pass" \
    1a4c61574ea1ca5c34315dc0cb0c7870f9c0721b0ac8bb984e39969aebfdb535
done
timeout 120 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests/computation -p test_dexted_dsp.py -v
```

[Preflight](freeze.jsonl) · [raw pass 1](pass-0.jsonl) · [raw pass 2](pass-1.jsonl) · [summary with CPU and paired data](summary.json) · [focused regression log](focused.log) · [repository validation](docs-check.log).

The first regression discovery was sent to the wrong directory and selected zero tests ([original log](tests.log)); it is not a passing gate. Corrected discovery ran 35 tests. The timing batches were not rerun. No native/release build, external replication, or Actions run.
