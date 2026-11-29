# Changelog

## Unreleased — repeatable validation profiles (2026-11-29)

- Add [baseline and full validation profiles](../product/validation-runner.md) with pinned fixtures, resumable shards, per-case oracle/producer/verifier outcomes, and fresh comparative benchmark evidence.
- Validate the actual Python producer against all 1,200 synthetic catalog cases. This is not an independent external replication or a production coefficient corpus.

## Unreleased — CLI and public reproducibility (2026-11-29)

- Read each JSON file once so one coefficient/metadata snapshot determines an inspection. Enforce the existing 1 MiB limit during reads and reject duplicate keys and invalid section shapes explicitly.
- Accept standard six-column SciPy SOS JSON in `check`, `inspect` and `verify`, without silently normalizing coefficients or changing proof formats.
- Add an executable SOS example and round-trip checks; document the public clone and the distinction between fresh and archived benchmark results.

## Unreleased — 9.5-plan implementation

See [the source implementation changelog](HOOK_CHANGELOG.md). Historical v0.1.0 benchmarks remain frozen and do not measure this unreleased code revision.

## 0.1.0 — Dexted DSP source import

- Adopt Dexted DSP as the maintained project name at `dextune/dexted-dsp`.
- Rename the Python distribution/import, CLI, CMake package, C++ namespace and C symbols.
- Give the four-language READMEs a repository-first landing page and real project links.
- Retain measured benchmark data verbatim and archive the corresponding original source.
- Recheck all 4,096 saved fixtures after the rename; no algebraic algorithm change.
- Keep general Crouzeix extensions conditional and out of the runtime.


## 0.1.0 documentation revision 1 — 2026-10-07

- English default README plus complete Korean, Simplified Chinese and Japanese sets.
- Per-language provenance, benchmarks, usage, testing and mathematical derivations.
- Pinned OpenAI sources; explicit separation of classical runtime and conditional extensions.
- Raw-data-derived CSV, benchmark artifact audit, 12 runnable documentation checks.
- Original runtime source hashes and published timing artifacts retained unchanged.
- Rebuilt unpublished wheel/sdist README metadata; version remains 0.1.0.
- Local validation evidence kept separately in `validation/docs_refresh/`.


## 0.1.0 — 2026-10-07

Research alpha prepared for publication, not uploaded to PyPI or GitHub.

- Exact integer strict-gain decision for fixed real biquads, Python and C++20.
- Explicit binary32 coefficient conversion and SciPy SOS-layout input helper.
- Integer Bernstein cascade certificates with separately expressed rational rechecking.
- JSON CLI, fail-closed exit codes, type annotations, optional C ABI/ctypes loader.
- Elementary derivations and a separate conditional Crouzeix research note.
- Re-executed native and Python benchmarks, raw timings and source hashes.
- Unit tests, native tests, examples, packaging and CI definitions.

Not included: arbitrary graph parsing, automatic filter repair, Crouzeix runtime
certification, GPU/WASM, real-time audio processing, runtime-roundoff proof or perceptual-quality evaluation.


## Unreleased — next proof-and-integration milestone (2026-10-08)

- Exact rational cosine-domain localization for every global peak of stable fixed real biquads; tied/flat peaks and explicit non-certified Hz display.
- Version new inspection wrappers to `dexted-dsp/inspection/v2`; verify legacy inspection/v1 envelopes.
- Add CMake consumer dependency discovery, independent compile/link/run smoke, Linux/macOS/Windows native CI proposal.
- Freeze a separate 25-case designed synthetic SOS pilot with 30 trials, raw p50/p95 data and integrity audit, without overwriting the v0.1.0 historical benchmark.

See [source changelog](HOOK_CHANGELOG.md) and [unmet 9.5 gates](../product/implementation-status.md).

## Unreleased — G3 exact-oracle and W3C EQ adopter workflow (2026-10-08)

- Add original deterministic W3C-inspired, application-shaped 1,200-case binary32
  EQ catalog with predeclared SHA holdout and frozen exact 64-case oracle verdicts.
- Add SymPy exact rational polynomial real-root-count comparator; explicitly
  separate a standalone independent reference run from producer/verifier agreement.
- Add Python 3-band EQ deployment-style walkthrough, boundary tests, a standalone
  math reviewer checklist, and optional `.[audit]` dependency.
- CI generates artifacts for all 1,200 reference decisions and 64 producer
  comparisons; do not rewrite the archived v0.1.0 or 25-case timing evidence.
- All data generated from mathematical design formulas, **not actual device
  telemetry or quality/performance benchmarks**.
