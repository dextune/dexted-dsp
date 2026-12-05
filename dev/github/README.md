# GitHub Actions and CI integration

- `.github/workflows/ci.yml` runs automated cross-platform checks on Linux, macOS, and Windows across Python 3.10, 3.12, and 3.13, plus the zero-dependency C++20 `ctest` suite and installed CMake consumer check.
- `.github/workflows/publish.yml` builds source and wheel distributions and supports OIDC Trusted Publishing to PyPI on authorized GitHub Releases.
- Root [`action.yml`](../../action.yml) provides a reusable GitHub Composite Action (`check`, `headroom`, `optimize-stages`, and `export-cmsis` modes) for downstream firmware and audio repositories. See the [DSP integration guide](../../docs/guides/DSP_INTEGRATION.md) for CMake, Makefile, and `pre-commit` alternatives.
