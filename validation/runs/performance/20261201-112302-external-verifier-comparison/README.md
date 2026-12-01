# External SOS verification comparison

Tested published main `9a25bc485c6d94d34feb0532d24799709c0c8c3c`. This checkpoint measures the current fixed-IIR/SOS verifier, not the experimental matrix engine, hardware, or audio throughput. No engine code changed.

## What the methods return

- **SciPy grids**: sampled magnitude estimates on an inclusive grid of 1,024 or 65,537 points. **SciPy + peak search**: 16,385 inclusive points plus bounded optimization around up to four sampled maxima and up to eight complex pole angles. Numeric lanes share exact denominator stability checks, not an exact peak bound. The refinement is local; it does not certify a global extremum.
- **python-flint**: exact strict inequality decision for represented coefficients, via rational Sturm remainder signs. Normalizing remainders by positive content and denominator reduces coefficient growth. This is a benchmark implementation built on FLINT's polynomial arithmetic, not a shipped FLINT DSP API. It does not emit a portable certificate.
- **Dexted DSP Python v1**: compute a strict verdict, serialize/parse JSON, and independently verify positive proofs. The recheck-only lane parses and verifies a saved proof. Negative v1 outputs are checked against the exact reference here, not counted as portable rejection proofs. An unknown is not a false pass or a rejection proof.
- **SymPy reference**: exact rational root counting with FLINT ground types. The 34 previously archived reference verdicts were compared again against the primitive FLINT lane; the 32 fresh cases were recomputed against SymPy. Independent algorithmic implementations, not independent external review.

References: [SciPy frequency response](https://docs.scipy.org/doc/scipy-1.17.0/reference/generated/scipy.signal.freqz_sos.html), [SciPy bounded scalar optimization](https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.minimize_scalar-bounded.html), [SymPy polynomial root counting](https://docs.sympy.org/latest/modules/polys/reference.html), [python-flint rational polynomials](https://python-flint.readthedocs.io/en/latest/fmpq_poly.html).

## Results

Each cell reports p50 across the two runs (ms), calculated as the median of the per-case medians. The summary also records the median of per-case p95s. Same coefficients and cap across all lanes; setup, import, process startup and disk I/O are excluded. Recheck is timed on positive proofs only.

| Case group | Checks | SciPy 1,024 | SciPy 65,537 | SciPy + peaks | FLINT exact | Dexted full | Dexted recheck |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Published coefficients | 25 | 0.800–0.888 | 18.26–19.52 | 6.94–7.03 | 8.22–8.44 | 1.98–2.11 | 1.71–2.03 (n=21) |
| Historical controls | 9 | 0.190–0.280 | 3.27–3.71 | 1.52–1.75 | 0.090–0.101 | 0.258–0.288 | 0.175–0.184 (n=7) |
| Fresh synthetic EQ | 24 | 0.181–0.216 | 3.05–3.28 | 1.29–1.56 | 0.080–0.124 | 0.154–0.168 | 0.118–0.136 (n=10) |
| Fresh narrow peaks | 8 | 0.184–0.224 | 2.82–3.28 | 2.32–2.76 | 0.087–0.133 | 0.287–0.329 | 0.217–0.240 (n=4) |
| All cases | 66 | 0.268–0.281 | 4.45–4.63 | 2.18–2.28 | 0.134–0.158 | 0.257–0.283 | 0.230–0.257 (n=42) |
| Published verified positives | 21 | 0.827–0.900 | 18.29–19.61 | 7.07–7.43 | 8.43–8.72 | 2.36–2.69 | 1.71–2.03 (n=21) |
| Beocreate · 6–15 sections | 17 | 0.976–0.980 | 21.01–21.97 | 7.64–7.70 | 14.65–14.69 | 2.72–2.82 | 2.20–2.35 (n=16) |
| Beocreate · verified positives | 16 | 0.981–0.992 | 21.28–22.04 | 7.68–7.74 | 17.83–18.17 | 2.78–2.86 | 2.20–2.35 (n=16) |

### Decision quality

| Method | False pass | False reject | Unresolved | Match |
| :-- | --: | --: | --: | --: |
| SciPy · 1,024 points | 7 | 0 | 0 | 59/66 |
| SciPy · 65,537 points | 4 | 0 | 0 | 62/66 |
| SciPy · grid + local peak search | 0 | 0 | 0 | 66/66 |
| python-flint · exact Sturm decision | 0 | 0 | 0 | 66/66 |
| Dexted DSP · export + recheck | 0 | 0 | 0 | 66/66 |

[Summary](summary.json) includes every disagreement, split by cohort, and both runs' statistics. The 32 new cases were frozen before timing and are synthetic, not blinded customer presets. The 25 published-policy checks are not all different devices. Dexted’s full workflow was **5.19–5.41× faster** than the exact FLINT decision on the 17 longer Beocreate chains. On the verified-positive Beocreate subset, rechecking a saved Dexted proof was **7.72–8.09× faster** than recomputing the exact FLINT decision.

The original classical-rational phase completed 4/66 cases before exiting with code 124. Its raw observations are retained but excluded from aggregate speed claims. The stronger primitive-remainder follow-up completed two runs without changing the fixture set. This is not a test of runtime roundoff, service resource isolation, or product adoption. No native runtime or memory comparison in this checkpoint.

### Additional SymPy timing

A separate timing process on **all 32 fresh short synthetic cases** gave 0.426 ms for SymPy root counting with FLINT ground types and 0.043 ms for the direct primitive FLINT lane (median of per-case p50s; nine recorded repeats). Both agreed on all 32. This is a short-case comparison only. [Raw timing](sympy-short.jsonl) · [Driver](sympy-short.txt).

## Reproduce

From the repository root, make NumPy 2.3.5, SciPy 1.17.0, SymPy 1.14.0 and python-flint 0.9.0 available to CPython 3.12. The repository runtime itself has no dependency on these comparison tools. Set `EVIDENCE` to this directory.

```bash
export PYTHONPATH=src/python SYMPY_GROUND_TYPES=flint
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
taskset -c 0 python3 "$EVIDENCE/compare.txt" freeze > /tmp/dexted-external-fixtures.json
cmp /tmp/dexted-external-fixtures.json "$EVIDENCE/fixtures.json"
for rep in 0 1; do
  taskset -c 0 python3 "$EVIDENCE/strong.txt" "$rep" > "/tmp/dexted-external-strong-$rep.jsonl"
done
```

The strong runner checks the archived partial phase only for overlapping completed cases. Use the archived phase outputs when reproducing; optional initial phase: `timeout 220 taskset -c 0 python3 "$EVIDENCE/compare.txt" 0`. A separate run may give different timings or finish a different number of initial-phase cases. To reproduce the third timing process in a disposable checkout, decompress the archived first strong run to the sidecar `$EVIDENCE/strong-0.jsonl`, then run `taskset -c 0 python3 "$EVIDENCE/sympy-short.txt"`.

[Initial protocol](protocol.md) · [Strong exact comparator protocol](strong-protocol.md) · [Frozen fixtures](fixtures.json) · [Raw run 1](strong-0.jsonl.gz) · [Raw run 2](strong-1.jsonl.gz) · [Manifest](manifest.json)
