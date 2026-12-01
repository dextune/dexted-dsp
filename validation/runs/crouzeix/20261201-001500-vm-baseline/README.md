# RP-A02: VM baseline replay and conditional constant ablation

Scheduled checkpoint: 2026-12-01 00:15 UTC / 09:15 KST. Tested revision: `ee77de0e3245ffdcf3ad7d34d8d6ddc108b38599`. Execution: a single logical CPU on the Dot cloud VM; [environment](environment.txt), [input hashes](input-sha256.txt), [predeclared protocol](preregistration.md) and [artifact manifest](manifest.json).

The existing 14 exposed cases were replayed with the unchanged independent FLINT Gram checks. All four exact bounds and the target agreed with the archived screen for every case. All 106 matrix-quotient regression tests passed. No timing trials, new holdout, production changes, or new kernel replay.

| Geometry | Established bound strict passes | Conditional constant-2 strict passes | New strict crossings |
|---|---:|---:|---:|
| Baseline | 2/10 | 2/10 | 0 |
| Polygon, four segments per edge | 2/10 | 2/10 | 0 |

Four zero-target checks are exact-zero controls, not strict passes. Strict means the rational bound is less than the positive target; do not reuse counts derived from a non-strict predicate. For fixed geometry, an additional strict pass requires `U2 < target <= Ubase`. Artificial targets chosen at the midpoint of each nonempty window pass this direction check for six cases per geometry; those are deliberate sensitivity controls, not candidate evidence or field inputs.

The [archived screen](../../../competitive-exact/research-program-a01-20261201/summary.json) used a different host. Only exact results were compared across hosts; no latency comparison or hardware-independence claim. [Third-party DirectCrouzeix replay](https://github.com/carlostoledo1891/cert-machine/actions/runs/38019899278/job/114118560580) concerns the upstream formal release, not this application's certification. The experimental screen already checks characteristic reduction against another implementation, a certified outer enclosure, exact Bernstein identities and rational Gram bounds. The application bridge still needs a written proof of the boundary-to-interior norm argument, tensor ordering and scope of certificate trust. Constant 2 stays disabled in production.

## Reproduce

From the pinned repository root on a Linux VM, install `python-flint==0.9.0` in a dedicated environment. Set `PYTHON` to its interpreter, and substitute an allowed core only if the stock screen's core-zero precheck can still be met.

```sh
PYTHONPATH=src:benchmarks/competitive OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout 150 taskset -c 0 "$PYTHON" benchmarks/competitive/research_polygon_screen.py
PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout 120 taskset -c 0 "$PYTHON" -m unittest discover -s tests -p 'test_matrix_quotient*.py'
```

Both child processes exited 0. [Raw exact output](screen.jsonl) · [Test log](tests.log) · [Exact decision summary](summary.json). To independently tally, decode each hexadecimal rational pair from the raw rows, use `old_upper`, `old_conditional_2` and the last level's `upper` and `conditional_2`, then compare each strictly with `target`. For equal-bounds cases no midpoint control exists. The next useful comparison is a candidate-frozen holdout with independently determined positive targets, not a tuned repeat of these 14 cases.
