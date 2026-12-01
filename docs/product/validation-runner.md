# Reproduce the synthetic DSP validation

These runs compare exact decisions on **synthetic**, normalized float32 SOS
coefficients. They do not establish production-device behavior, prove a
general theorem, measure real-world defect prevalence, or authorize a
deployment. The SymPy oracle is an independent algorithm in this repository,
not an external mathematics review.

## Run from a clean checkout

Use Git and CPython 3.13 in a fresh environment. Install the pinned
[validation requirements](../../benchmarks/shared/requirements-validation.txt) for
the baseline; the full exact profile needs only `sympy==1.14.0`.
Choose a **new output directory outside the Git checkout** for each run:

```bash
python -m pip install -r benchmarks/shared/requirements-validation.txt
python dev/tools/validation/validate_dsp.py baseline --out /tmp/dexted-baseline
python dev/tools/validation/validate_dsp.py full --out /tmp/dexted-full
```

- **Baseline:** reproduce the frozen 64-case holdout against SymPy and the
  shipped Python producer, and run the nine predeclared
  [SciPy/python-control cases](../../benchmarks/competitive/README.md) with
  30 timing and 30 separate Python allocation repeats per case/method.
- **Full:** compare **all 1,200** frozen catalog inputs against the actual
  Python producer (not an oracle-only sweep). Independently recheck every
  generated PASS certificate and recheck the oracle against the frozen 64
  reference, included in the 1,200. The remaining 1,136 cases are not a new
  blind holdout.

Both profiles inherit the predeclared seed `20261008`, the catalog digest
`873ce092e2fe7fa7e8d16c8fd50b251f377c05c4a02ed267e6917d7599a69120`,
the original per-case strict gain thresholds, and exact producer budgets
`max_depth=32`, `max_nodes=3500`. The comparative benchmark separately
retains its original sampling workflow and producer bounds. Do not tune
thresholds, membership, or budgets against these results to make a gate pass.

## Gates and evidence

A successful profile requires every planned input exactly once and complete
agreement on strict gain and denominator stability. Missing results,
producer errors, false acceptance, false rejection, a changed frozen verdict,
an unverified PASS, and `UNKNOWN` do not pass. `UNKNOWN` is an inconclusive
resource decision, not a mathematical rejection. Both samplers are numerical
estimates; their missed or rejected cases are reported, not required to hit
a fixed count. A reproducible benchmark measures this checkout and host;
it does not overwrite archived results or imply a speed trend.

- `manifest.json`: policy, Git commit, SHA-256 input/source hashes, Python and
  installed dependencies, hardware/affinity, worker and batching parameters.
- `checkpoints/batch-*.json`: atomic shards with case IDs/digests and per-case
  outcomes/timings. Use the same command with `--resume` and the same
  `--workers` (default 4) and `--batch-size` (default 64) to reuse intact shards.
  If a killed run left `writer.lock`, confirm no run is still active before
  removing it; never edit a shard to bypass a failed integrity check.
- `report.json`: all exact decisions, certificate-verifier outcomes and proof
  hashes, oracle/producer/verifier elapsed samples, and separate wall time.
  Certificate hashes enable comparison after regeneration; certificate
  bodies are not stored. Component times are sums across parallel workers,
  not wall time. Resuming reports current invocation wall time but preserves
  original shard timings.
- `competitive.json`: baseline only; raw observations plus audit binding.
  If interrupted before this stage finishes, the stage restarts on resume.
  Allocation numbers exclude native allocations and process RSS.

Exit `0` means the profile passed, `1` denotes failed validation, and
`2` means the checked run could not complete (for example, changed source or
invalid checkpoint). SHA-256 binds bytes for reproducibility; it is not
a signature or third-party attestation. This bounded synthetic suite does not
replace runtime sandboxing for arbitrary external inputs.

## Gate before external integrations

Do not use successful VM runs to claim external replication. First obtain
an independently captured run against the same Git commit, validate the input
and output evidence on the other host, and retain any disagreements. Before
expanding accuracy claims, collect properly licensed external filter
coefficients with extraction, normalization, dtype, sample rate, and
source/version provenance. Keep design presets, measured-response-derived
designs, explicitly deployed coefficients, and synthetic cases separate.
None of these additional gates are established by the runner.
