# GitHub and package release guide


[Dexted DSP](../../README.md)

## 1. Ownership and scope before publication

Repository: `https://github.com/dextune/dexted-dsp`. DEXTUNE maintains Dexted DSP. A Git commit is not a PyPI release. Review package-name availability, metadata, inherited copyright and the checks below before publishing any distribution. Do not invent a DOI, endorsement, external audit or CI status.

Maintain the canonical English README, strict input contract, fail-closed `unknown` outcome and attribution boundaries. Describe the mathematical model and separate device-specific validation from research results.

## 2. Local release gate

Run from a full Git checkout with CMake and a C++20 compiler. Use Python 3.12 or 3.13 for the [pinned benchmark environment](../guides/TESTING.md#5-audit-saved-benchmark-evidence-without-timing-anything).

```bash
python -m pip install '.[dev,bench,audit,camilladsp]'
python -m unittest discover -s dev/tests -v
python dev/tools/documentation/documentation_smoke.py
python dev/tools/documentation/check_repository_layout.py
python dev/tools/documentation/check_documentation.py
python dev/tools/documentation/check_links.py
python dev/tools/validation/sympy_oracle_audit.py --count 64 --split holdout --check-reference validation/oracle/reference_holdout_64.json
python dev/tools/validation/multidomain_sympy_audit.py
python -m pip install -r benchmarks/biquad/requirements-bench-tested.txt
python dev/tools/benchmark/restore_fixtures.py
python dev/tools/benchmark/audit_benchmark.py --recheck-fixtures
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
git diff --check
```

Compare new results with the [0.7.0 qualification records](#070-practical-qualification). Preserve all refusals, inconclusive verdicts and regressions. Record the exact source and build settings for a new run. Leave archived hashes and results unchanged.

### 0.7.0 practical qualification

1. Review [host approvals, quality and export latency](../../validation/runs/release/20261213-120939-practical-070/README.md) for the selected presets. Record the policy and independently reviewed coefficient digest. Review application quality thresholds separately.
2. Follow the [test guide](../guides/TESTING.md#scalar-cmsis-dsp-qualification) to reproduce the [firmware checks](../../validation/runs/release/20261213-124000-cortex-m-070/README.md) and [fixed Q31 comparison and SIMD audit](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md). Record QEMU parity and optional FVP model timings separately.
3. For a hardware deadline claim, attach [physical measurements](../../examples/cmsis-realtime/cmsis-realtime.md#physical-cortex-m-port) for the actual callback and board configuration. The current reports cover the host and simulation only.

The [0.5.1 Linux checkpoint](../../validation/runs/release/20261208-085404-cmsis-scalar-051/README.md) and [0.07 validation report](../../validation/runs/deployment/20261203-190647-verified-deployment-handoff/README.md) apply only to their recorded sources and artifacts.

## 3. Contribute to the existing repository

Clone the maintained repository rather than initializing an unrelated history. Contributors without write permission should use a fork and a pull request.

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
git switch -c improve-dexted-dsp
# Edit files, run the documented checks, then review the diff.
git status --short
git diff --check
git add .
git commit -m "Improve Dexted DSP"
git push -u origin HEAD
```

Run the release checks above before committing. Push a topic branch, review the GitHub diff and recorded VM validation results, then merge through your normal review process. Do not force-push the main branch. Build outputs in `dist/` are local artifacts, not source files to commit.

## 4. Build and check the real distribution

The current project and CLI version is `0.7.0` (standard Semantic Versioning, so `dexted_dsp.__version__` and installed wheel metadata both report `0.7.0`). Follow the [versioning rules](../../AGENTS.md#versioning-and-releases) when preparing a release. Check the [README badge](assets/badges/version.svg) against the wheel version after regenerating the documentation assets.

```bash
python -m build --outdir dist .
python -m twine check --strict dist/*.whl dist/*.tar.gz
python -m venv .wheel-test
# On Windows use .wheel-test\Scripts\python.exe and clear PYTHONPATH.
unset PYTHONPATH
.wheel-test/bin/python -m pip install --no-index --no-deps dist/dexted_dsp-0.7.0-py3-none-any.whl
.wheel-test/bin/python -m dexted_dsp --version
.wheel-test/bin/python -m unittest discover -s dev/tests -v
.wheel-test/bin/python dev/tools/documentation/documentation_smoke.py
```


Do not set `PYTHONPATH=src/python` during the wheel test. The wheel is pure Python and excludes the native shared library. Native consumers use CMake. The self-contained Python sdist includes package source, build metadata/backend, typing information, license and notice. Examples, native sources, developer tools, and benchmark evidence belong to the Git source archive and are not bundled into the sdist.

Check that both archives carry the MIT license and third-party notice. Test the wheel and sdist in fresh environments without the Git checkout. Record the tested source, build tools, archive hashes, and exact install and proof-verification results. A source build can download its setuptools requirement. Use the wheel for offline first use.

For an existing published release, bump the version before publishing changed artifacts. The package remains **unpublished**. Before a release, verify the public project URLs and the package-specific English README. Keep the canonical English documentation and the distributed license and notice aligned with the repository.

## 5. Publish only after review

After the documented local checks and permissions review, create the intended version tag and attach the source ZIP, wheel, sdist and checksum to GitHub Releases. PyPI publication is optional: verify the name, test with TestPyPI, and configure an approved publishing method. No tokens, passwords or automatic upload code are bundled.

Do not advertise `pip install dexted-dsp` from an index as this project's installation until the name and published files are actually yours. Building and uploading are different steps. See [PyPA's official packaging tutorial](https://packaging.python.org/en/latest/tutorials/packaging-projects/).

## 6. Maintenance

For behavior or certificate-schema changes, version the change, add regression tests, remeasure fairly and update the canonical English guides. Use `MANIFEST.sha256` and release checksums as byte-integrity records; they do not prove the mathematics. Do not convert a timing advantage into a claim of perceptual or medical safety.

[OpenAI source revision](https://github.com/openai/math/tree/adc7f1241b42e322a6451854ab7e4b4c146bf78a)
