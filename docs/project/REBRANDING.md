# Dexted DSP — migration and measurement provenance


Dexted DSP is the maintained project at **dextune/dexted-dsp**. The earlier
conversation artifacts used the working name **CertifiedDSP**. This source
import preserves the numerical algorithms and the inherited MIT notice.
There is no implied OpenAI ownership, endorsement, independent audit or PyPI release.

| Interface | Previous working name | Maintained name |
|---|---|---|
| Python distribution | `certified-dsp` | `dexted-dsp` |
| Python import | `certified_dsp` | `dexted_dsp` |
| CLI | `certdsp` | `dexted-dsp` |
| Module CLI | `python -m certified_dsp` | `python -m dexted_dsp` |
| CMake package | `CertifiedDSP` | `DextedDSP` |
| CMake target | `CertifiedDSP::certified_dsp` | `DextedDSP::dexted_dsp` |
| C++ namespace | `certdsp` | `dexted_dsp` |
| C API | `certdsp_biquad_f32` | `dexted_dsp_biquad_f32` |
| JSON schemas | `certified-dsp/.../v1` | `dexted-dsp/.../v1` |

Regenerate saved certificates with the new package. Old import names and schema
labels are not accepted as aliases. No filter coefficients are changed by this migration.

## Evidence integrity

`benchmarks/results/benchmark.json`, `protocol.json`, `fixtures.npz`,
`environment.json` and `summary.csv` are preserved **byte for byte**.
The speed figures describe that archived run, not newly measured Dexted DSP timings.

Original benchmarked files are stored under `benchmarks/archive/v0.1.0/`.
`benchmarks/results/rebrand-map.json` binds the old hashes and paths to the
renamed files and records the literal substitutions. The audit script checks
both the original hashes and that current sources differ only by those substitutions.
Do not edit the old hash registry to pretend renamed code was the original timed source.

```bash
python -m pip install './src/python[bench]'
python -m pip install -r benchmarks/requirements-bench-tested.txt
python dev/tools/benchmark/restore_fixtures.py
python dev/tools/benchmark/audit_benchmark.py --recheck-fixtures
```

New measurements go in a separate output directory:

```bash
python benchmarks/run.py --n 1024 --trials 9 --seed 20261007 --out validation/runs/biquad/20261201-001500-biquad-example
python benchmarks/plot.py --results validation/runs/biquad/20261201-001500-biquad-example/benchmark.json --out validation/runs/biquad/20261201-001500-biquad-example/figures
```

Historical logs keep their former package names and paths intentionally. Current
installation instructions and runnable examples use Dexted DSP. Generated wheels,
virtual environments and native binaries are not committed to the source repository.

PyPI publication is a separate operation.

## Source-only Git checkout

The generated fixture NPZ is omitted from Git. `dev/tools/benchmark/restore_fixtures.py`
reconstructs it with the pinned NumPy/SciPy versions and refuses to write unless
its bytes match the original SHA-256. Distribution ZIPs may already include it.
The benchmark audit invokes this restoration when the archived input is absent.
