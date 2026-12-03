# Repository layout and documentation migration

The root [repository instructions](../../AGENTS.md) are the current contract. Use the [documentation hub](../README.md) for topic-based navigation and the [validation index](../../validation/README.md) for chronological results. Published links at old commits still resolve from those commits; prefer the current canonical paths below for new links.

| Previous English path | Canonical path |
| --- | --- |
| `docs/en/README.md` | [Project overview](OVERVIEW.md) |
| `docs/en/getting-started/USER_GUIDE.md` | [Install and use](../guides/USER_GUIDE.md) |
| `docs/en/guides/TESTING.md` | [Testing](../guides/TESTING.md) |
| `docs/en/benchmarks/BENCHMARKS.md` | [Benchmark interpretation](../benchmarks/BENCHMARKS.md) |
| `docs/en/mathematics/MATHEMATICS.md` | [Mathematics](../research/MATHEMATICS.md) |
| `docs/en/development/PROVENANCE.md` | [Research provenance](../research/PROVENANCE.md) |
| `docs/en/development/RELEASING.md` | [Publication guide](RELEASING.md) |

Corresponding Korean, Chinese and Japanese copies were retired from the maintained tree. Before retiring them, their numeric tokens, external references and executable snippets were compared against the English versions; formatting-only differences are not distinct evidence. The [pre-migration tree](https://github.com/dextune/dexted-dsp/tree/ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599/docs) preserves their exact text for provenance. The historical multilingual release note and frozen documentation-validation logs describe the configuration at the time they were produced.

No historic benchmark run, measured figure, source hash, raw observation or proof certificate was moved or rewritten in this migration. New results use the UTC run contract; previous paths and their manifests stay valid.

## Root categories

| Category | Purpose |
| --- | --- |
| `src/` | `python/` owns its distribution metadata, backend and runtime; `cpp/` owns the native CMake project, headers, implementation and tests. |
| `docs/` | Canonical English documentation. GitHub discovers `CONTRIBUTING.md` and `SECURITY.md` here. `ISSUE_TEMPLATE/` supports the direct prefilled issue link in the contributing guide. |
| `dev/` | `tests/` groups computation, proof, runtime and integration tests; `tools/` groups build, validation, documentation and benchmark utilities. Integrations and inactive GitHub references remain in `examples/` and `github/`. |
| `benchmarks/` | Benchmark protocols, drivers, fixtures, measured reference data and narrowly scoped frozen source snapshots. |
| `validation/` | Validation manifests, proof artifacts and immutable measurements. |

The old root `tests/`, `examples/` and `tools/` are now grouped under `dev/`. The former `.github/` directory is not required for the current local-only testing workflow: its YAML is preserved as inactive reference under `dev/github/workflows/`, and it will no longer auto-run. The bug report opens from the direct link; automatic issue-template chooser discovery is not assumed. No repository setting was changed.

## Migration status

The multilingual duplicate guides were retired, and the unique maintained planning chapters and work-package descriptions were translated into English. Requirements, gate IDs, technical constants, examples and source links remain traceable. Engineering plans still distinguish desired future gates from observed results.

The benchmark audit tools can check the exact pre-layout source pins (archived path `../../benchmarks/archive/layout-20261201/README.md`) by recorded hash. These are frozen references, not current tools. Historical raw data, measurement and proof manifests, and benchmark result files were not rewritten. A few archived report navigation links now point to the original source at a Git revision, verified against the historical manifest hashes where recorded.

## Component builds and compatibility

- From the repository root, install Python using `python -m pip install ./src/python` or build the standalone Python distribution with `python -m build --outdir dist src/python`. For the repository test suite without installing, use `PYTHONPATH=src/python python -m unittest discover -s dev/tests`.
- Configure the native component with `cmake -S src/cpp -B build`. The install still exports `DextedDSP::dexted_dsp` through `find_package(DextedDSP CONFIG)`; the C ABI is unchanged.
- Python implementations live in `filters/`, `certification/`, `io/`, `runtime/` and `experimental/matrix/`. Public package imports, established submodule imports, and the CLI are retained. Compatibility exposes the same underlying modules, not duplicate algorithms. Documented legacy public modules also provide static re-export stubs. Use canonical locations for new internal code.
- [Citation metadata](CITATION.cff) moved to project documentation. [GitHub's citation sidebar](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files) discovers root-level citation files; it is not expected to appear for the nested file. The README links the same citation directly, and the root license remains discoverable.

Historical commands and recorded source paths remain intact in byte-pinned artifacts. Reproduce those exact launchers at their recorded Git revisions. To replay the matrix-transient audit with its original code, run `python dev/tools/benchmark/matrix_transient_audit.py --source-root /path/to/original-worktree --output /new/path/results.json`. The old worktree must contain the original pre-migration source tree. Do not replace the historical result or contract.
