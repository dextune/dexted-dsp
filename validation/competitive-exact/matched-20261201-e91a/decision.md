# Matched exact target: conditional latency advantage (2026-12-01)

Decision: retain separate benchmark and evidence; production unchanged. Intel N100 CPU0, CPython 3.12.3, python-flint 0.9.0 (same installed distribution records as prior FLINT 3.6.0 experiment), one thread, 1 GiB/20 CPU seconds/25 wall seconds per child. See [preregistration](../../../benchmarks/competitive/matched-target-protocol-v1.md), [summary](summary.json), [lossless raw observations](timing.raw.jsonl.gz). Starting main 8d4a1ac; frozen driver commit 52d131d. No pooling with prior 14-case benchmark or other hosts. Initial plan commit failed because author identity unavailable; corrected via per-command author configuration before freezing the source; no measurement attempted before that.

All 28 fixed target cases (14 original fixtures, two upper thresholds per fixture), 112 child exits zero, 560 timed and 112 warmup observations, no parse/verification/provenance/overlap failures detected. All 126 analytic/synthetic PSD screens passed. Complete proof bytes and exact target binding independently audited. No timing rerun. Original target U is the archived FLINT direct rigorous upper, relaxed target 8U (zero cases use 1/1024 instead). Prior upper values define targets only, not performance baselines. Both lanes measured afresh. The harness reverses method order for each case in block 2, so each method runs first exactly once per case across blocks. Five measured calls per block; p95/p99 and peak RSS descriptive, no population tail significance. No direct independent library equivalent to portable Dexted proof API established.

| Fixed target cohort | Quotient proves target | FLINT checked proves target | Quotient meets speed/p95 gate |
|---|---:|---:|---:|
| U (including zero) | 8/14 | 14/14 | 2/14 |
| Relaxed 8U (or 1/1024) | 14/14 | 14/14 | 8/14 |
| Total | 22/28 | 28/28 | 10/28 |

Selected examples (p50 ms, newly measured; only both-positive lanes have a speed ratio):

| Fixture/target | Quotient | FLINT checked | FLINT/Quotient |
|---|---:|---:|---:|
| complex-matrix-power6 U | 1.958 | 2.474 | 1.263x |
| constant-control U | 0.592 | 0.995 | 1.681x |
| dense-tensor-power16 U | unknown | 319.337 | N/A |
| dense-tensor-power16 relaxed | 13.834 | 318.652 | 23.034x |
| dense-dyadic-n3-m3-d8 relaxed | 2.711 | 41.232 | 15.212x |
| dense-dyadic-n4-m4-d16 U | unknown | 517.294 | N/A |
| dense-dyadic-n4-m4-d16 relaxed | 6.972 | 515.803 | 73.980x |

FLINT proves all strict targets; Quotient has six unknowns and several slower controls, including diagonal and Jordan. Unknown is not an incorrect norm certificate or a negative norm decision. The large ratios are for loose target feasibility against a locally composed exact FLINT Bareiss producer/characteristic-polynomial checked decision, NOT a speed comparison at equally tight achieved upper, a universal FLINT speedup, or proof-equivalent upstream library API. Both FLINT paths share arithmetic backend and Gram construction; their matrix expansion and PSD decision algorithms differ. Dexted uses its existing independent certificate verifier. No audio acceleration claim. The exact target comparison includes input expansion and canonical JSON verification, but imports and fixed case assembly are cold overhead separately recorded. Full per-case CPU/RSS, sampled latency, cold process costs and all unknowns are in the summary.

Prior wheel provenance and official API/algorithm documentation are linked in the preregistration. Exact SOS SymPy/FLINT comparison remains unexecuted in this cohort. Production, CMake and original tests unchanged. Attempt to run fresh Python regression after timing was stopped by the host-wide lock (shell exit 1, no test child launched); Papercraft r9 was observed active. Prior 8d4a1ac CI 46431997912 completed successfully, not new commit CI. No fresh native or Python support-matrix qualification asserted. New benchmark requires independent review and CI; no production adoption.

Reproduction on the same class of otherwise idle host, in a fresh output directory with pinned wheels and CPU0:
```bash
python3 -m venv .venv
.venv/bin/pip install --only-binary=:all: python-flint==0.9.0 sympy==1.14.0 mpmath==1.3.0
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
taskset -c 0 .venv/bin/python benchmarks/competitive/matched_target.py --screen
taskset -c 0 .venv/bin/python benchmarks/competitive/matched_target.py --out /tmp/matched-target-new.jsonl
```
Use tracked durable launchers with unique output paths and the shared host lock; the audit consumes the original raw file and launcher receipts. Never overwrite the archived cohort.

Next: first complete nonoverlapping regression and check current commit CI. Then run the existing separately preregistered exact SOS SymPy/FLINT/Dexted scope. Investigate tightening the six strict-target unknowns via a target-aware quotient certificate, without replacing these measurements or relaxing existing resource/proof requirements. Compare strict-target success, speed and memory, not only the large relaxed-target ratios.
