# 0.05 standalone release candidate

The Python wheel and source distribution were tested outside the checkout on Linux x86-64 and CPython 3.12.16. The 0.05 runtime revision is `d7cbaf8e914c1515f8ec251c5a7b1586588616f4`. The [source-input hashes](SOURCE.json) also identify the updated packaging metadata and the bundled SOS example. The candidate is a local distribution bundle.

| Check | Observed result |
| --- | --- |
| Strict distribution metadata | Twine passed both archives. Each archive includes the matching MIT license and third-party notice. All 47 Python runtime files in the earlier verified 0.05 wheel matched byte-for-byte. |
| Wheel installed from the extracted bundle | Files matched their SHA-256 digests. Pip installed the wheel with both the index and dependency resolution disabled. The hidden-peak demo and independently verified SOS proof passed. |
| Source distribution installed from the extracted bundle | An isolated source build installed successfully. Installed metadata listed both license files. The installed package independently verified the wheel's proof. |
| Expected rejection | The bundled filter exceeded a 0.1 ceiling. Verification rejected a changed caller ceiling. The front-page example rejected equality at the 0.5 ceiling. |
| GitHub archive installation | A clean environment installed from the pinned runtime source archive and ran the hidden-peak demo. The final packaging inputs are recorded separately. |

[Bundle checksums](SHA256SUMS) · [Exact install and proof smoke script](verify_candidate.sh) · [Run manifest](manifest.json)

## Reproduce

Use the [packaging guide](../../../../docs/project/RELEASING.md) to build the Python archives from the matching source. Check the observed build tool versions in [SOURCE.json](SOURCE.json) and run the strict metadata check.

```bash
python -m build --no-isolation --outdir dist src/python
python -m twine check --strict dist/*.whl dist/*.tar.gz
bash validation/runs/release/20261203-041718-standalone-candidate/verify_candidate.sh /absolute/path/dexted-dsp-0.05-release-candidate.zip
```

The script checks the original bundle hashes and starts fresh wheel and sdist environments. The sdist build can download its setuptools requirement. The hashes identify tested bytes. Rebuilding a package without a fixed build environment and timestamps can produce different archive bytes.

The first smoke invocation used the wrong expected CLI version banner. The version command returns `0.05`. The corrected invocation retained the attempted install, repeated it from scratch, and exercised both the checks and the expected nonzero exits. See the [attempt log](smoke-first.log) and [completed smoke log](smoke.log).

This run covers Python packaging and the proof workflow for the represented coefficient model. The [0.05 verifier benchmark](../../performance/20261203-031959-v1-proof-verifier/README.md) contains the separate performance comparison. Runtime overflow, rounding, and saturation on target hardware remain outside this check.

The installed wheel completed 315 discovered tests with four pre-existing skips and passed all 12 documentation smoke checks. Three skipped tests require a delegated Linux cgroup-v2 parent. The fourth requires archived proof evidence. The repository layout and documentation manifest checks still fail for the same pre-existing reasons. The link check found 35 missing references, down from 36 in the baseline, and no new missing references. Archived logs retain their output with trailing whitespace normalized where needed. The manifest records both hashes where normalization occurred.
