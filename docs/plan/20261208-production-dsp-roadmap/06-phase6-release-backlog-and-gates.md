# 06 — Phase 6: Release Engineering, Execution Backlog, Evidence Contract, and Qualification Gates (`1.0.0`)

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Previous:** [05-phase5-validation-and-targets.md](05-phase5-validation-and-targets.md)
- **Closes:** `PROD-01` and final `1.0.0` qualification (`G0`–`G6`)

---

## 1. Release Engineering, Packaging, ABI, and Truth-in-Advertising (`PROD-01`)

### 1.1 Repository Hygiene & Version Alignment

Enforce [AGENTS.md](../../../AGENTS.md) continuously:
- Keep the repository root strictly limited to role directories (`docs/`, `src/`, `dev/`, `benchmarks/`, `validation/`, `examples/`) plus standard metadata (`README.md`, `AGENTS.md`, `LICENSE`, `pyproject.toml`, `.gitignore`, `.gitattributes`, `action.yml`, `.github/`).
- Keep all planning documents inside `docs/plan/YYYYMMDD-<title>/` subdirectories indexed from [docs/plan/README.md](../README.md).
- Keep `README.md` concise (`<= 16 KB`, enforced by `check_repository_layout.py`), routing detailed specifications and reports through [docs/README.md](../../README.md).
- When cutting any release (`0.5.0`, `0.6.0`, `0.9.0`, `1.0.0`), synchronize version identifiers across all seven locations so `dexted_dsp.__version__ == importlib.metadata.version("dexted-dsp")` always holds:
  1. `pyproject.toml`
  2. `src/python/pyproject.toml`
  3. `src/python/dexted_dsp/__init__.py`
  4. `src/cpp/CMakeLists.txt`
  5. `docs/project/CITATION.cff`
  6. `docs/project/RELEASING.md`
  7. `README.md` (version badge & examples)

### 1.2 Distribution, Reproducibility, and Authorization

Every release candidate must verify:
- Clean `python -m build --outdir dist .` (wheel + sdist) and `python -m twine check --strict dist/*` on Linux, macOS, and Windows.
- Clean isolated virtual-environment wheel & sdist installation (no `PYTHONPATH`) passing full `unittest`, `documentation_smoke.py`, and detached `verify-deployment` proof replay.
- Standalone installed CMake consumer (`find_package(DextedDSP)`) build & `ctest` across Linux, macOS, and Windows with additive C ABI symbol/version verification (preserving existing `c_api.h` v1 symbols).
- Pinned build inputs, `MANIFEST.sha256` checksums, bundled `LICENSE` and `NOTICE` verification, SBOM / build provenance metadata, and cross-environment reproducibility check (documenting any nondeterminism honestly rather than claiming unverified bit-for-bit reproducibility).
- Versioned migration guides in `docs/project/CHANGELOG.md` and `docs/guides/` covering `0.4.x -> 0.5.0` (strict fixed-point defaults, `VerificationLevel`, `dexted-dsp/deployment/v1`) and `0.5.x -> 1.0.0` (frozen schemas & C ABI).
- **Explicit authorization gate:** Never tag a public release, push to PyPI via OIDC (`publish.yml`), or create GitHub Releases without explicit maintainer authorization per [RELEASING.md](../../project/RELEASING.md).

### 1.3 Public Claim & Headline Discipline

- No headline may claim `"zero silent clipping"` or `"zero Q15 blowups"` without stating the exact deployment profile, bounded-input and zero-state assumptions, and required proof gate.
- Never advertise `pip install dexted-dsp` from PyPI until the published package actually exists on PyPI under maintainer control.
- Always distinguish: (a) fail-closed transfer-function proof, (b) profile-exact finite-word model proof, (c) host scalar C replay, and (d) physical target board replay. Publish competitor losses, unsupported formats, `UNKNOWN` behavior, and limits alongside every benchmark figure.

---

## 2. Dependency-Ordered Execution Backlog (`Order 00` – `Order 12`)

Items `00`–`05` form the immediate critical path. Lean Tier 2A (`06`) can proceed in parallel once Day-0 (`00`) merges; WCPG optimization (`07`) and C++20 porting (`08`) proceed once the `wcpg/v2` / accumulator contract (`04`) freezes; research (`09`) must benchmark against the accelerated `07`/`08` baseline.

| Order / IDs | Milestone | Primary Code / Doc Targets | Concrete Deliverable & Stop Condition |
| --- | --- | --- | --- |
| `00` / `D0-01`..`D0-04` | `0.4.x` (Day-0) | `certification/wcpg.py`, `lean4_verifier/DextedVerifier.lean`, `export_lean_vectors.py`, `README.md` | Fix `INT_MIN` feedback sign asymmetry + regression test; prove `biquadDenEval_eq_sosForm` + `schurStable_den_pos`; replace `[Q.one]` cascade stub; align `README.md` with unpublished PyPI & accurate scope. |
| `01` / `HW-02`, `HW-07` | `0.5.0` | `io/cmsis_profiles.py`, `io/cmsis.py` | Immutable `HardwareProfile` registry (`cmsis-v1.16.2-df1-q15-scalar` with 32-bit pre-`__SSAT` check, `cmsis-v1.16.2-df1-q31-scalar`), rejecting disallowed guard bits, rounding overrides, booleans, and `postShift=31` on Q31. |
| `02` / `HW-01`, `HW-06` | `0.5.0` | `io/cmsis.py`, `io/cli.py`, `action.yml` | `VerificationLevel`, `DeploymentResult`, strict fixed-point default with explicit `TRANSFER_ONLY` opt-in & migration notes, automatic Q31 `postShift` escalation, hardened CLI/Action options and exit codes. |
| `03` / `HW-03`, `HW-07` | `0.5.0` | `io/artifact.py`, `io/cmsis_manifest.py`, `certification/verify_cmsis.py`, `docs/reference/` | Unified `dexted-dsp/deployment/v1` manifest built on `io/artifact.py`, retained `transfer/wcpg/accumulator` proofs, 6-step independent verifier, safe staged publication, header macro binding, allocation-free C wrapper, tamper matrix. |
| `04` / `HW-04`, `HW-05` | `0.5.0` | `runtime/fixed_point.py`, `certification/wcpg.py`, `certification/verify_wcpg.py`, `examples/performance-showcase/common.py` | Profile-exact finite-word integer simulator & witness replay (including Q15 32-bit pre-`__SSAT` & Q31 64-bit partial-MAC wrap), versioned `wcpg/v2` / accumulator certificate with exact per-partial-MAC bounds, strict grid alignment. |
| `05` / `BEN-01` | `0.5.0` | `dev/tests/integration/`, `dev/tools/validation/verify_official_cmsis_dsp.py` | Full P0 adversarial regression suite (9 families), per-stage peak/wrap instrumentation, official Arm `v1.16.2` bit- and state-exact differential parity across block splits. |
| `06` / `FM-01`, `FM-02` | `0.5.x` | `dev/tools/validation/lean4_verifier/Dexted/`, `.github/workflows/ci.yml` | **Tier 2A Lean Core:** modular `Dexted/` files, real-domain positivity (`ℝ` / ordered-field margin `ε > 0`), full Bernstein reconstruction, live vector check, mandatory Lean 4 CI job + programmatic `#print axioms` gate. |
| `07` / `PERF-01` | `0.6.0` | `certification/wcpg.py`, `certification/verify_wcpg.py` | Single-sweep per-source impulse propagation, gcd-free fixed-scale integer prefix recurrence, optional one-sided truncation tightening; >= 10x WCPG speedup on multi-stage cascades with zero accuracy loss. |
| `08` / `PERF-01`, `BEN-02` | `0.6.x` | `src/cpp/include/dexted_dsp/wcpg.hpp`, `fixed_point.hpp`, `bigint.hpp`, `c_api.h`, `partitioned.hpp` | Native C++20 WCPG producer/consumer + fixed-point oracle, cross-language proof interchange, profiled factored-SOS/BigInt optimizations, additive C ABI preservation. |
| `09` / `RES-01A`, `BEN-02` | `0.6.x` | `certification/state_space.py`, `wcpg_block.py`, `verify_wcpg_block.py`, `benchmarks/competitive/` | Evaluate outward-rounded dyadic/ball Adaptive Block WCPG against the accelerated `07`/`08` baseline; run equal-contract benchmarks vs DSP peers (`WCPG` C lib, Slycot, Gappa/FPTaylor) + FLINT factored-SOS lanes; retain Crouzeix archived. |
| `10` / `FM-01` (Tier 2B) | `0.7.x`–`0.9.0` | `lean4_verifier/Dexted/BIBO.lean`, `FixedPoint.lean`, `WCPG.lean`, `Deployment.lean` | **Tier 2B Lean Scalar Deployment:** machine-checked scalar DF1 finite-word induction theorem linked in CI + explicit TCB boundary audit. |
| `11` / `BEN-01`, `PROD-01` | `0.9.0` | `validation/`, `examples/`, `dev/tools/validation/` | Locked `1,000` -> `10,000`-case multi-oracle corpus, Tier-1 multi-OS + sanitizer matrix, 8 isolated-wheel domain workflows, optional Tier-2 physical Cortex-M board trace receipts. |
| `12` / `PROD-01` | `1.0.0` | Packaging, CMake, `docs/`, `CHANGELOG.md`, `publish.yml` | Frozen `1.0.0` schemas/ABI, reproducible wheel/sdist & CMake consumer receipts, SBOM/provenance, independent review packet, final binary gate verification (`G0`–`G6`), maintainer-authorized release. |

---

## 3. Repeated Engineering Cycle & `validation/runs/` Evidence Contract

Every backlog item follows a strict scientific loop:
1. Record prospective specification, schema changes, and acceptance matrix before editing code.
2. Capture baseline measurements and test exits on the pinned baseline commit.
3. Derive mathematical obligations and exact bit-level contracts.
4. Implement a small, reviewable, modular change with zero duplicated logic.
5. Run independent consumer verification, adversarial regressions, and paired benchmarks.
6. Inspect regressions and oracle disagreements; accept only if all gates pass, otherwise revert and preserve negative results. Never tune against a held-out corpus after inspecting it.

Store executed qualification evidence under the existing immutable convention `validation/runs/<suite>/YYYYMMDD-HHMMSS-<title>/` (UTC start timestamp, lowercase kebab-case slug, validated by [check_repository_layout.py](../../../dev/tools/documentation/check_repository_layout.py)):

```text
README.md              # purpose, baseline commit, protocol, verdict, limits, reproduction
manifest.json          # commit, tool/compiler versions, CPU/target, source/fixture/artifact SHA-256s
benchmark.json         # all raw untrimmed trials, outcomes, RSS/CPU/proof-byte counters, units
regression.json        # test/oracle matrix, TP/TN/FP/FN, unknowns, skips, unresolved items
artifacts/             # concise proof bundles or content-addressed immutable references
```

Do not dump routine local test logs into `validation/runs/`, do not overwrite historical evidence runs, and do not commit build outputs (`build/`, `dist/`, `.venv/`, `.wheel-test/`). Every manifest must explicitly record `completed`, `failed`, `interrupted`, or `incomplete` — never relabeling an incomplete run as passing.

---

## 4. Baseline & Release Verification Commands

Run all applicable checks from the repository root (`AGENTS.md`). New profile, manifest, Lean CI, sanitizer, and isolated-wheel checks will be appended as their respective backlog items land.

```bash
# 1. Python installation, unit/proof/runtime/integration tests, and SymPy oracles
python -m pip install -e ".[camilladsp,audit]"
python -m unittest discover -s dev/tests -v
python dev/tools/documentation/documentation_smoke.py
python dev/tools/validation/sympy_oracle_audit.py --count 64 --split holdout --check-reference validation/oracle/reference_holdout_64.json
python dev/tools/validation/multidomain_sympy_audit.py

# 2. Official Arm CMSIS-DSP v1.16.2 C-kernel replay
python dev/tools/validation/verify_official_cmsis_dsp.py --cmsis-dir /tmp/cmsis-dsp-v1.16.2

# 3. Lean 4 consumer vectors & machine-check (on Lean-enabled host / mandatory CI job in Phase 2A)
python dev/tools/validation/lean4_verifier/export_lean_vectors.py --check
(cd dev/tools/validation/lean4_verifier && lake build && lake exe dexted_verifier)

# 4. Zero-dependency C++20 build, CTest, and installed CMake consumer
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure

# 5. Repository layout, canonical English docs, local links, and whitespace
python dev/tools/documentation/check_repository_layout.py
python dev/tools/documentation/check_documentation.py
python dev/tools/documentation/check_links.py
git diff --check

# 6. Clean wheel/sdist verification (required before any release)
python -m build --outdir dist .
python -m twine check --strict dist/*.whl dist/*.tar.gz
```

Record exact exit codes and tested commit SHAs in checkpoint receipts. If a required tool, board, or runner is unavailable, explicitly mark that gate `BLOCKED`.

---

## 5. Normative Binary Release Gates (`G0`–`G6`)

`1.0.0` release qualification is determined strictly by **binary pass/fail gates**, not a subjective numerical average. A hard failure in any mandatory Tier-1 gate blocks release unconditionally.

| Gate | Tier | Minimum Required Evidence | Hard Failure Condition |
| --- | --- | --- | --- |
| **G0 — Safety & Contracts** | Tier 1 (Mandatory) | `D0-01`..`D0-04` and `HW-01`..`HW-07` closed; immutable scalar profiles enforced across API/CLI/Action; canonical `deployment/v1` verifier built on shared wire and envelope checks; Q31 `postShift` escalation & exact partial-MAC/pre-narrowing checks; zero `TRANSFER_ONLY` hardware approvals. | Any false deployment approval, unbound input/state/profile policy, unsafe override, or `INT_MIN`/narrowing bug. |
| **G1 — Formal Verification** | Tier 1 (Mandatory) | Lean 4 Tier 2A (real-domain positivity + Bernstein reconstruction) and Tier 2B (scalar DF1 WCPG & finite-word induction) built and verified in mandatory CI; programmatic `#print axioms` allowlist clean; explicit TCB boundary documented. | Missing theorem misrepresented as complete, `sorryAx`/unapproved axiom, dummy vector stub, or missing Lean CI job. |
| **G2 — Corpus Accuracy** | Tier 1 (Mandatory) | Locked Stage-B (`10,000`-case) stratified multi-oracle corpus with `0` observed false approvals on all resolved references; all false rejections, `UNKNOWN`, and `oracle_unresolved` counts published with exact denominators; declare a minimum decision rate and maximum unknown rate for every cohort before opening the holdout. | Hidden/dropped fixtures, unresolved oracle disagreement ignored, synthetic data disguised as real presets, or any correctness regression. |
| **G3 — Performance & Benchmarks** | Tier 1 (Mandatory) | `PERF-01` >= 10x same-contract WCPG speedup + C++20 native parity; equal-contract benchmarks against real DSP peers (`WCPG` C lib, Slycot, Gappa/FPTaylor) + FLINT factored-SOS lanes with 30 untrimmed trials, p50/p95/p99, RSS, proof bytes, and all losses published. | Selective timing, relaxed semantics, unverified superiority headline, or uninvestigated > 5% protected-lane regression. |
| **G4 — Target Evidence** | Tier 1 (Host) / Tier 2 (Boards) | **Tier 1:** Multi-OS host scalar CMSIS-DSP `v1.16.2` bit- and state-exact parity + Dexted C++20 sanitizers + required M4/M7/M55 scalar QEMU functional regression (labeled emulated). **Tier 2 (per-board additive):** Physical Cortex-M4/M7/M55 execution traces with immutable board/compiler/firmware hashes. | Host or emulated replay marketed as physical silicon certification, or advertised board lacking physical trace receipt. |
| **G5 — Research Integrity** | Tier 1 (Policy) | Crouzeix `z^L` retired from production claims; Adaptive Block WCPG promoted **only** if independently verified and proven superior on locked holdouts against the accelerated `PERF-01` baseline; negative experiments preserved honestly. | Unproved research candidate promoted into production path, or novelty claimed from classical inequalities. |
| **G6 — Release & Packaging** | Tier 1 (Mandatory) / Tier 2 (External) | **Tier 1:** Clean multi-OS wheel/sdist & installed CMake consumer receipts, SBOM/provenance, versioned migration guides, accurate `README.md`, explicit maintainer authorization before PyPI/GitHub release. **Tier 2:** Independent third-party review & reproduction receipts recorded with consent. | False PyPI availability claim, unauthorized publication, broken isolated wheel/CMake install, or self-review presented as external audit. |

**1.0.0 executed qualification:** `pending`. The 0.5.0 scalar checkpoint is recorded separately. Update the status ledger in [README.md](README.md#4-execution-status-ledger) with dated checkpoint receipts, tested commit SHAs, raw evidence paths, and pass/fail gate verdicts after each phase completes.
