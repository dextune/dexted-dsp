# DSP library modernization and adoption roadmap

Updated 2026-12-06 for release **`0.2.0`**. This roadmap tracks Dexted DSP's transition from an experimental research repository into a practical, zero-dependency Python and C++20 engineering library.

## Completed in `0.2.0`

1. **Governance and Semantic Versioning (`0.2.0`):** Replaced the VM-bound research-bot rules and `0.0x` counter in [AGENTS.md](../../../AGENTS.md) with standard Semantic Versioning (`0.2.0`), aligning `dexted_dsp.__version__`, PEP-440 wheel metadata, native CMake, and 3-OS GitHub Actions CI (`.github/workflows/ci.yml`).
2. **Zero-dependency C++20 native library:** Removed `Boost.Multiprecision` from `src/cpp/` via `include/dexted_dsp/bigint.hpp`, verified across all five native `ctest` suites, standalone `find_package(DextedDSP)` CMake consumer builds, and the 256-case Python `ctypes` bridge on Windows MSVC.
3. **Ergonomic Python & CLI workflows (1–64 sections):** Added `check_filter` and `coerce_sos` for direct SciPy/NumPy `(N, 6)` SOS input, introduced `dexted-dsp/cascade-partitioned/v1` for 33–64 section cascades while preserving cross-section compensation, and set `--engine auto` as the default across `check` and `export-cmsis`.
4. **Industry DSP ecosystem & CI integration:** Added CMSIS-DSP Direct Form II Transposed (`df2t_f32`, `df2t_f64`) headers, Room EQ Wizard (REW) `.txt` compatibility (`PEQ`, `NO`, `AP`, `BP`), downstream CMake/Makefile/`pre-commit`/GitHub Action (`action.yml`) gates, deterministic SVG visuals, topic-named `examples/`, and a SHA-256 pinned browser demo (`dev/tools/build/stage_web_demo.py`).

## Remaining external milestones toward `1.0.0`

| Track | Scope | Exit criterion |
| --- | --- | --- |
| **Public package & release tag** | Verify PyPI namespace ownership, test on TestPyPI, publish `dexted-dsp` `0.2.0` via OIDC Trusted Publishing (`publish.yml`), and deploy the staged SHA-256 pinned web demo to GitHub Pages. | Clean `pip install dexted-dsp` on Linux, macOS, and Windows from PyPI with matching release checksums. |
| **Upstream C/target kernel replay** | Compile generated `df2t_f32`, `df2t_f64`, `q31`, and `q15` headers against upstream Arm CMSIS-DSP kernels (host scalar and Cortex-M/Helium QEMU) to characterize fixed-point accumulator headroom and rounding boundaries alongside transfer proofs. | Reproducible target-kernel test harness in CI or standalone validation scripts. |
| **Peer review & community adoption** | Submit a concise software paper (for example to JOSS) using the [independent review packet](../../research/review/INDEPENDENT_REVIEW_PACKET.md) and gather feedback from downstream CamillaDSP, AutoEq, REW, and embedded audio users. | Independent external mathematical/code review and documented third-party integrations. |
