# Python distribution reproducibility pilot v1
2026-11-29. Supplements engineering rubric C05/C07/C12/C13/C15. Python-only,
single Linux CPython 3.12 x86_64 host. No native, cross-host, SBOM completeness
or public distribution claim.

Before executing: lock pip, setuptools, wheel, build, packaging and
pyproject-hooks by exact wheel hashes (dev/tools/build/requirements-release-build.lock).
Acquire wheelhouse separately; then each build creates a fresh venv from
the same interpreter and uses only `pip --no-index --require-hashes` for
build tools. Run `pip check`. Build from two independently extracted git
archives of one immutable source commit, UTC, C.UTF-8, PYTHONHASHSEED=0,
SOURCE_DATE_EPOCH equal to commit timestamp. No build isolation fetching,
no dependency resolution over the network. This does not imply an
OS-level network sandbox. Compare raw SHA-256 for both wheels and sdists;
record any differences without hiding or normalizing them post hoc.
Retain source commit/tree, Python/tool versions, environment, build outputs,
tool-wheel hashes, artifact hashes and member metadata differences.
Clean offline install each wheel in a third/fourth fresh venv; run installed
API, independent proof verification and CLI smoke from outside the checkout.
Also rebuild a wheel from each sdist in fresh locked environments and compare.
If raw sdist hashes differ, inspect exact metadata and predeclare a separate
fix and rerun. Do not mark C12 satisfied for a partial or nonidentical result.

No public release, tag, upload to PyPI or external registry is authorized.
