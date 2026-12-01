# Numerical comparison pilot

The fixed nine **synthetic** binary32 fixtures here are also used by the existing
competitive benchmark. This pilot does not estimate how frequently a problem
occurs in the field. It evaluates four numerical estimators of peak gain and
compares decisions with the existing exact SymPy oracle. It does **not** treat
any numerical estimator as an exact oracle or as a verifier.

## Reproduce

Use CPython 3.13; the reference run used 3.13.5 on Linux x86-64. From the Dexted
DSP repo root, if the four source files in this directory are tracked under
`benchmarks/numerical`:

```sh
uv venv --python 3.13 .venv-numerical
uv pip install --only-binary :all: --python .venv-numerical/bin/python \
  -r benchmarks/numerical/runners/numerical-compare-requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv-numerical/bin/python benchmarks/numerical/runners/test_numerical_compare.py -v
.venv-numerical/bin/python benchmarks/numerical/runners/numerical_compare.py \
  --repo . --out /tmp/dexted-numerical-pilot.json
```

The same script and tests may run from another directory: replace the script
paths above and pass the checkout root to `--repo`. An output path must be new.
The script refuses dependency-version and fixture-hash drift, uses the engine in
the supplied checkout, and records its source hashes. In another environment
check that the available Slycot binary wheel matches your platform. The
reference Linux x86-64 CPython 3.13 wheel's SHA-256 is
`451dcc0fc43f68e6b39f972f47c09965f606908b90d6716754192c420d5b0996`
([PyPI Slycot release files](https://pypi.org/project/slycot/0.7.1/#files)).
Slycot is an optional benchmarking dependency. It is not used by Dexted's
production engine and no copy of its wheel is bundled.

## Methods and scoring

- SciPy's [freqz_sos](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz_sos.html):
  inclusive 1,024 points; inclusive 65,537 points; then the dense grid with
  bounded scalar optimization of up to 64 of the strongest neighboring maxima.
  The final method is still a numerical estimate; a peak outside the candidate
  neighborhoods can be missed. The raw report records skipped/truncated
  refinements and successful optimizations.
- [SLICOT AB13DD](https://www.slicot.org/objects/software/shared/doc/AB13DD.html)
  via python-control `linfnorm` bound to the installed Slycot backend, with no
  SciPy fallback. Build a sectionwise state-space cascade without multiplying
  all transfer-function polynomials. Cross-check complex responses at 257
  fixed frequencies plus the section-pole angles. Record sampled condition
  numbers and recheck AB13DD's gain against the SOS response at the reported
  frequency. Any cross-check disagreement, exception or unavailable numeric
  result is recorded; a passing cross-check is not a proof of conditioning.
- Dexted `certify_and_verify`: certify the same binary32 coefficient values
  with depth 32 and node budget 5,000, then reverify positive certificates.
  Engine outcomes are compared to exact rational root-counting, not to the
  numerical methods.
- The four numerical methods report a separate **borderline** status when the
  estimated gain lies within relative `1e-9` of the strict limit. This is an
  uncertainty policy, not a guaranteed error bar. The raw strict comparison
  is also preserved separately. The exact gate fails on any mismatch, UNKNOWN
  or unverifiable PASS. Its successful exit does not imply all comparison
  methods agree; check the table and unavailable counts in the result.

## Local run result

Nine fixtures, 30 warm trials per fixture/method. The exact oracle called for
7 passes and 2 rejects. No trial errors in this run.

| Method | Pass | Reject | Borderline | False accepts | Median of case p50 (ms) |
|---|---:|---:|---:|---:|---:|
| SciPy fixed 1,024 | 8 | 0 | 1 | 1 | 0.179 |
| SciPy fixed 65,537 | 7 | 1 | 1 | 0 | 2.911 |
| SciPy 65,537 + local refinement | 7 | 1 | 1 | 0 | 3.828 |
| SLICOT AB13DD | 7 | 1 | 1 | 0 | 0.140 |
| Dexted certify + reverify | 7 | 2 | 0 | 0 | 0.681 |

The fixed 1,024-point estimator saw **0.039743×** on the deliberately constructed
hidden-peak fixture with a **2.0×** actual peak and a strict **1.0×** limit. Both
denser methods and AB13DD caught that same violation. The other exact rejection
was gain equal to limit: under the chosen uncertainty policy every numerical
estimator returned borderline, while Dexted rejected as required.

On the nearly flat two-section compensation fixture the local search saw 26,161
floating-point local-maximum candidates, refined only 64, and took about
221 ms at p50 in this run. A cross-check on an independently generated
four-section SciPy filter also passed; it is a unit test, not part of the nine
timed cases.

Timings are **warm, in-process, on one shared VM**. They exclude import, exact
oracle, array/grid preparation, report I/O and SLICOT state-space preparation
plus response cross-check (the latter separately cost 0.94–1.85 ms across the
nine cases). Oracle computation, numerical and proof decisions and benchmark
timing have different roles; do not interpret the table as a headline speed
claim or compare warm core time to end-to-end timings. This optional pilot did
not measure memory, native C++, ARM64 or externally reproduced numbers. The
raw report is `numerical-pilot-locked.json`; use it for per-case peak estimates,
p50/p95, raw timings, environment, warnings and input/source fingerprints.
