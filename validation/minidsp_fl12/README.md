# miniDSP FL12: exploratory coefficient-precision regression

This is **one field-reported filter with three coefficient exports**, not three
deployment samples. At 96 kHz and a strict peak gain cap of **1.10×**, the exact
coefficient model accepts the binary64 reference, rejects its normally rounded
binary32 version, and accepts the published optimized binary32 replacement.
The cap is an exploratory check chosen for this reproduction, not a miniDSP
specification. All three represented denominators are stable.

## Provenance and representation

Multi-Sub Optimizer (MSO) author Andy C. described FL12 in a 96 kHz miniDSP 2x4
HD project shared by Fackamato and credited Dave Boswell with isolating the
filter. The reported PEQ parameters were center **16.8756 Hz**, RBJ **Q 16.4566**,
and **1.36238 dB cut**. The [original miniDSP forum write-up, post #2](https://www.minidsp.com/community/threads/request-48-khz-firmware-for-2x4-hd.24336/post-78949)
gives the three numeric exports. The [MSO manual](https://www.andyc.diy-audio-engineering.org/mso/html/reference-manual/filter_report.html)
describes the export modes.

[case.json](case.json) transcribes only the coefficient values and identifies
the source. It uses Dexted's normalized denominator
`1 + a1*z^-1 + a2*z^-2`: both published additive-feedback signs are reversed.
The two binary32 rows are represented by exact integer multiples of
`2^-24`. The reproducer checks that ordinarily rounding the binary64 row to
binary32 yields the published ordinary binary32 row exactly.

## Results (local reproduction, 2026-11-29)

![Gain from 0 to 55 Hz for three published coefficient exports. The ordinary binary32 export crosses the 1.10× cap between the coarse grid samples.](fl12-response.svg)

The curves evaluate the published coefficients as
`|B(e^(-j 2πf/fs)) / A(e^(-j 2πf/fs))|`; only the ordinary row's first two
coarse sample positions are shown. The peak marker uses the archived
dense-grid refinement. This is a coefficient-response plot, not a trace from
the physical unit.

| Coefficient row | Dexted CLI / exact SymPy / C++20 | SciPy 1,024 points | SciPy 65,537 points | Dense plus local | SLICOT AB13DD |
|---|---|---:|---:|---:|---:|
| Reference binary64 | PASS / PASS / PASS | 1.000000× | 1.000000× | 1.000000× | 1.000000× |
| Ordinary binary32 | FAIL / FAIL / FAIL | **1.050000×** | 1.392416× | **1.397957×** | **1.397957×** |
| Optimized binary32 | PASS / PASS / PASS | 1.000000× | 1.000000× | 1.000000× | 1.000000× |

The ordinary rounded row's estimated peak is near **16.215 Hz** (about
**+2.91 dB**). A 1,024-point grid including both DC and Nyquist has its first
nonzero point at about **46.92 Hz** and misses the violation. The dense grid and
AB13DD both catch it. Only the exact comparisons in the second column decide
the strict whole-band coefficient condition: the separate rational SymPy
root count and the Dexted result agree, and both positive CLI certificates were
reverified. The SLICOT result is a numerical comparison on an audited
state-space realization, not an oracle; the peak gain it reports agrees with
the SOS response at its returned frequency within **7.7×10^-10** on the
rounded row. Numbers in the last four columns are peak estimates, not
certificates.

The [raw run](results-20261129.json) records the tested revision, fixture and
driver hashes, environment, statuses and numeric comparison observations.

## Reproduce

The frozen driver targets [the original public case checkout](https://github.com/dextune/dexted-dsp/tree/00f2ffc3fc49c103fc0b75459712aab22d474c36).
It does not run from a current-layout checkout. From a clone, first create a
separate detached worktree, then use Python 3.13 with wheels for SciPy and
Slycot in a dedicated environment:

```sh
git worktree add --detach ../dexted-fl12-archive 00f2ffc3fc49c103fc0b75459712aab22d474c36
cd ../dexted-fl12-archive
python3.13 -m venv /tmp/dexted-fl12-env
. /tmp/dexted-fl12-env/bin/activate
python -m pip install --only-binary=:all: \
  numpy==2.3.5 scipy==1.17.0 sympy==1.14.0 control==0.10.2 slycot==0.7.1
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python validation/minidsp_fl12/reproduce.py
```

The driver uses the checkout's actual `python -m dexted_dsp check` and
`verify` CLI entry points. Add `--output /tmp/fl12-new.json` to save a new
result without modifying the archived file. Add `--cxx g++` to run the
C++20 check using Boost.Multiprecision headers; if needed, provide
`--boost-include /path/to/include`. The archived driver requires Slycot for its numerical baseline; the Dexted
package itself does not.

The [December 1 VM replay](../runs/case-replay/20261201-034855-minidsp-fl12-archive/README.md)
verifies the pinned public checkout without changing the November 29 evidence.

## Scope limit

This reproduces the published numeric coefficients, **not** a read-back of
what was installed on the original device. The reported acoustic discrepancy
motivated the test; this does not reproduce that measurement or verify the
optimized coefficients on hardware. It establishes neither device arithmetic
and headroom nor the response of the complete processing chain or room.
These rows are **not counted in a production corpus, independent-device
coverage, locked benchmark or integration gate**.
