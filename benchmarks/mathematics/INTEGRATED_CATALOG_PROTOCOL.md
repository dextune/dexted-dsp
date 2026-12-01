# Integrated exact catalog audit — protocol v1

This protocol is recorded before the full integrated run. It extends the frozen
1,200-case synthetic EQ catalog from oracle-only coverage to actual proof producer
and consumer coverage. It does not replace or rewrite historical evidence.

## Claim and range

For every selected case, compare the strict fixed-LTI mathematical verdict with
the existing independent SymPy rational-polynomial oracle. Generate the actual
certificate, serialize to JSON, parse with the bounded parser and independently
verify it against the original represented coefficients and binary64 threshold.
Both native proof precisions additionally pass the Python Fraction consumer.

- Catalog: SHA-256 `873ce092e2fe7fa7e8d16c8fd50b251f377c05c4a02ed267e6917d7599a69120`.
- Generation: count 1,200, seed 20261008. Selection: all, count 1,200, seed 20261008.
- Four predeclared design families, original development/holdout membership, 1-2 SOS.
- All coefficients are already binary32. The f64 ABI deliberately certifies those
  same represented values; the separate native precision audit covers f64 extremes.
- Methods: legacy Python, hybrid Python f32/f64, native proof f32/f64.
- Legacy/native budgets: depth 32, nodes 3,500. Hybrid: depth 12, nodes 255,
  100,000 Sturm steps and 262,144 integer bits. Consumer defaults are retained.

## Failure and retention rules

A false acceptance, false rejection, unverified claimed PASS, unexpected accepted
UNKNOWN, missing hybrid rejection proof or method exception fails the audit.
UNKNOWN is retained in method-specific counts and never treated as PASS. An
unresolved oracle is retained and fails this experiment; it is not discarded.
Each case retains producer status, consumer result, proof byte count and digest.
The output uses exclusive creation and may be gzip compressed without timestamps.

This is a finite correctness experiment. Total runtime is diagnostic, not a
same-contract latency measurement. Counts are unique catalog cases and method
executions, not external products or independent observations. No randomness is
changed in response to results. The historical holdout was already exposed in
earlier runs, so this is regression coverage, not a newly blinded holdout.

## Reproduction

Build the native library from the recorded clean source revision, then run:

```bash
PYTHONPATH=src python dev/tools/integrated_catalog_audit.py \
  --count 1200 --split all --seed 20261008 \
  --native-library /absolute/path/to/libdexted_dsp.so \
  --output /new/path/integrated-catalog.json.gz
```

Record source SHA, source-file and library digests, clean-tree state, exact command,
host and software versions. The development smoke may use four balanced cases and
a distinct output path. A changed source must receive a new evidence path.
