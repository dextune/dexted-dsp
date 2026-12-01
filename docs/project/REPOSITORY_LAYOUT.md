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
| `src/`, `cpp/` | Python and native C++ implementations. Native tests and CMake helpers stay with their component. |
| `docs/` | Canonical English documentation. GitHub discovers `CONTRIBUTING.md` and `SECURITY.md` here. `ISSUE_TEMPLATE/` supports the direct prefilled issue link in the contributing guide. |
| `dev/` | Python tests, examples, maintainer tools and inactive workflow examples. |
| `benchmarks/` | Benchmark protocols, drivers, fixtures, measured reference data and narrowly scoped frozen source snapshots. |
| `validation/` | Validation manifests, proof artifacts and immutable measurements. |

The old root `tests/`, `examples/` and `tools/` are now grouped under `dev/`. The former `.github/` directory is not required for the current local-only testing workflow: its YAML is preserved as inactive reference under `dev/github/workflows/`, and it will no longer auto-run. The bug report opens from the direct link; automatic issue-template chooser discovery is not assumed. No repository setting was changed.

## Migration status

The multilingual duplicate guides were retired, and the unique maintained planning chapters and work-package descriptions were translated into English. Requirements, gate IDs, technical constants, examples and source links remain traceable. Engineering plans still distinguish desired future gates from observed results.

The benchmark audit tools can check the [exact pre-layout source pins](../../benchmarks/archive/layout-20261201/README.md) by recorded hash. These are frozen references, not current tools. Historical raw data, measurement and proof manifests, and benchmark result files were not rewritten. A few archived report navigation links now point to the original source at a Git revision, verified against the historical manifest hashes where recorded.

Historical command paths in byte-pinned protocols remain intact; use their recorded Git revision to replay those exact launchers. For a separate new matrix-transient attempt in this layout, the producer is `PYTHONPATH=src python dev/tools/matrix_transient_audit.py --output /new/path/results.json`. Do not replace the historical result or contract.
