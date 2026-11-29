# One-million-attempt Python biquad fuzz run

The unchanged `tools/nightly_fuzz.py` completed on clean public revision
`ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1`, with no observed disagreement
between the Python integer and Fraction single-biquad predicates.

| Result | Observed value |
|---|---:|
| Attempted input rows | 1,000,000 |
| Finite rows compared | 984,565 |
| Invalid rows rejected | 15,435 |
| Observed predicate mismatches | 0 |
| Runner status / process exit | `completed` / 0 |
| Wall runtime | 121.563517 seconds |
| Seed | 20261129 |

The two outcome counts sum to all 1,000,000 attempts. The tool does not
deduplicate: this is not a claim of one million unique filters or one million
finite comparisons. The run covers Python single-biquad predicates, not SOS,
hybrid/native engines, deployment behavior or an external oracle. It is finite
internal evidence, not a universal proof or an external human audit.

## Frozen contract and execution

The exact child command was:

```sh
PYTHONPATH=src python tools/nightly_fuzz.py --count 1000000 --seed 20261129
```

Before execution, the [contract](ac11e6b_seed20261129_1m/contract.json) and
[preexecution record](ac11e6b_seed20261129_1m/preexecution.json) pinned the
source revision, seed, conventions, limits and 30 source/package files. The
contract SHA-256 before and after the run was
`2b6d751f7166d2a278f519061d3e2ac62693556c42240ea82b9b26245d578ecb`.
No source or fuzz-tool code was changed. All 30 input hashes remained unchanged.

The inspected iterator attempts 800,000 raw binary32-bit-pattern rows and
200,000 near-unit-pole construction rows, then explicitly rounds coefficients
to binary32. That rounding is not assumed to preserve strict stability. A
positive binary64 threshold is drawn only for a valid finite row. Both
predicates consume the same represented coefficients and shared input model;
their integer and Fraction arithmetic implementations are separate.

The installed `computation-audit` runner launched at
`2026-11-29T08:33:05.956576+00:00`, with a 240-second wall limit, 180-second
CPU limit, 2,147,483,648-byte `RLIMIT_AS`, one-core affinity, conventional
thread settings of one, and a 1 MiB combined-log cap. The `prlimit
--cpu=180:180` launcher also fixed the inherited CPU hard limit at 180 seconds.
Address space is not RSS; thread settings are conventional, and the unchanged
workload starts no worker threads. This run was not a timing benchmark.

Only one fuzz run was attempted. There was no limit increase, retry or discarded
failed run. The tool prints aggregate counts only at completion, so no partial
iteration count was estimated while it ran. Cross-command sandbox PID
namespaces prevented an independent live-process observation; no such
observation is claimed.

## Preserved evidence

* [Original runner manifest](ac11e6b_seed20261129_1m/manifest.json)
* [Original stdout](ac11e6b_seed20261129_1m/stdout.txt)
* [Original stderr](ac11e6b_seed20261129_1m/stderr.txt), empty
* [Separate interpretation and semantic checks](ac11e6b_seed20261129_1m/interpretation.json)

The manifest and logs were copied byte for byte. The installed manifest
validator returned `valid evidence record (run status: completed)` against the
measured checkout. The separate interpretation checks completion, seed, total
attempts, the sum of finite/invalid outcomes and unchanged source hashes.
Runner success itself is not treated as mathematical verification.

For reproduction, use a fresh checkout of the recorded revision, the retained
contract, the same declared `execution_artifacts` as repeated runner `--input`
arguments, a new output directory and the recorded limits. Python, libc,
hardware, runner/validator hashes and environment controls are preserved in
the records. The seed alone does not promise identical floating-point input
generation across different Python/libm implementations.
