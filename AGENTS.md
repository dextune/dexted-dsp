# Dexted DSP repository instructions

Use this file as the primary contributor and maintainer reference for Dexted DSP. Keep maintained documentation, templates, benchmark reports, commit messages, and code comments in English; human conversation with maintainers may use the recipient's language.

## Repository layout

| Path | Responsibility |
| --- | --- |
| `README.md`, `AGENTS.md`, `pyproject.toml` | Concise public entry point, contributor guidelines, and root Python 3.10+ packaging metadata (`pip install .`). |
| `src/python/` | Zero-dependency Python 3.10+ package (`dexted_dsp`), CLI (`dexted-dsp`), and standalone sdist packaging metadata. |
| `src/cpp/` | Zero-dependency standard C++20 library, C ABI (`c_api.h`), CMake package config, and `ctest` suite. |
| `examples/` | Topic-named runnable workflows (`examples/<slug>/<slug>.md`) indexed in [examples/README.md](examples/README.md). |
| `docs/` | Canonical English documentation: user/integration/testing guides, API reference, release workflow, and mathematical derivations. |
| `dev/` | Unit/proof/runtime/integration tests (`dev/tests/`) and maintainer build/validation/documentation tools (`dev/tools/`). |
| `benchmarks/`, `validation/` | Reproducible benchmark harnesses, exact SymPy holdout oracle (`validation/oracle/`), and historical validation archives. |

Keep the repository root limited to the role directories above plus `README.md`, `AGENTS.md`, `LICENSE`, `pyproject.toml`, `.gitattributes`, `.gitignore`, and GitHub integration files (`action.yml`, `.github/`). Do not commit build artifacts (`build/`, `dist/`, `.venv/`, `.wheel-test/`, `_build/`) or dump routine test logs into `validation/runs/`.

## Versioning and releases

- Follow standard **Semantic Versioning (`MAJOR.MINOR.PATCH`)** — for example `0.2.0`, `0.2.1`, `0.3.0`, `1.0.0`.
- Bump the version **when preparing a release**, not on every internal commit. Keep `pyproject.toml`, `src/python/pyproject.toml`, `src/python/dexted_dsp/__init__.py`, `src/cpp/CMakeLists.txt`, `docs/project/CITATION.cff`, `docs/project/RELEASING.md`, and `README.md` aligned so `dexted_dsp.__version__ == importlib.metadata.version("dexted-dsp")` always holds.
- Record user-visible changes under the target release heading in [docs/project/CHANGELOG.md](docs/project/CHANGELOG.md). Publishing to PyPI or GitHub Releases requires explicit maintainer authorization.

## Mathematical and engineering invariants

1. **Exact represented-coefficient semantics:** Certify the exact IEEE-754 (`float32` / `float64`) or quantized fixed-point (`Q15` / `Q31`) coefficients that will actually be deployed. Never perform silent coefficient rounding inside core `Biquad` or verifier primitives.
2. **Fail-closed decisions:** Preserve strict Jury/Schur denominator stability on every section (even under pole-zero cancellation) and strict whole-band inequality (`< max_gain`, never `<=`). Resource or degree exhaustion must return `unknown` (CLI exit `3`, native `-3`) and must never approve deployment.
3. **Producer/verifier separation:** Every positive approval returned by `check_filter`, `check_sos`, `check_partitioned_sos`, `check_hybrid_sos`, or `export_cmsis_c_header` must pass an independently implemented serialized-proof verifier before reporting `verified = True` (CLI exit `0`).
4. **Honest scope:** Distinguish exact transfer-function and zero-state BIBO $\ell_1$ bounds from hardware rounding, accumulator overflow, saturation, and limit cycles on physical DSP targets. Keep conditional research notes (such as unverified Crouzeix constant-2 conjectures) out of the production runtime.

## Required checks before merging

Run all applicable checks locally and ensure `.github/workflows/ci.yml` stays green across Linux, macOS, and Windows:

```bash
# 1. Python unit, proof, runtime, and oracle tests
python -m pip install -e ".[camilladsp,audit]"
python -m unittest discover -s dev/tests -v
python dev/tools/documentation/documentation_smoke.py
python dev/tools/validation/sympy_oracle_audit.py --count 64 --split holdout --check-reference validation/oracle/reference_holdout_64.json

# 2. Zero-dependency C++20 native build and CTest
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure

# 3. Repository layout, documentation snippets, local links, and whitespace
python dev/tools/documentation/check_repository_layout.py
python dev/tools/documentation/check_documentation.py
python dev/tools/documentation/check_links.py
git diff --check
```

When packaging or public entrypoints change, also build a wheel (`python -m pip wheel --no-deps --wheel-dir dist .`) and run `documentation_smoke.py` inside a clean virtual environment without `PYTHONPATH`.
