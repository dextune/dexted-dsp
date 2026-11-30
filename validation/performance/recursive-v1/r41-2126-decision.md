# R41-2126 bounded independent cold-process batch: diagnostic pass, not adoption

Technobot N100/CPython3.12.3. Starting main d6b37e941404d99db3cf92ae7c8806a63ea0dd4f; exact-commit CI 46410418992 and specification audit 46410418962 succeeded. Previous DSP owner released, idle DSP shells not running experiments. Independent clone and finite lease acquired. No repository AGENTS tracked, home AGENTS read. [Predeclared plan](r41-2126-plan.md), [frozen driver](r41-2126-batch.py) f0db168c4d691a84da1012b37509c46fb52f0605. Other Papercraft benchmark PID 3303764 (base), later 3307510 and 3311122 (quick base/candidate) and lock holder 3299246 were observed during preparation. No DSP screen or timing started until lock holder exited at 21:37:53 KST. No other process stopped or changed. Each lane had pre/post competitor snapshots outside timing; no known test/build overlap, not continuous monitoring.

One serial cold worker on CPU0 versus two concurrent cold workers on CPU0/CPU1, static precision halves, all 66 immutable fixture jobs, original canonical bytes, unchanged independent native and Python consumers, exact ordered result merging. Cold preparation, child launch/import/input parsing, per-job Biquad creation, producer/JSON parsing/verification, serialization/IPC and teardown included. Original CPU0 sequential scope remains intact; this compares an extra core, not a single-core arithmetic acceleration. No public API semantics assumed.

Screen: 66 valid fixtures per schedule plus a separate 66-job run per schedule with two injected malformed gamma values each; 260 valid outcomes and four expected ValueError receipts, ordering equal. The two frozen comparisons completed 30 measured pairs each (120 batches, 7,920 job observations), plus 16 first/warmup batches (1,056 job observations); no extra comparison. All 9,240 job observations including screen and all 210 actual worker exits audited, all worker and launcher exits 0, all valid canonical proof bytes and native/Python verdicts equal, no unexpected failure. Hashes matched before/after, and no production source/test/CMake file changed.

Batch metrics, milliseconds except RSS (KiB):

| Metric | A serial | A two workers | B serial | B two workers |
|---|---:|---:|---:|---:|
| Wall p50 | 365.652 | 268.681 | 365.690 | 268.686 |
| Wall p95 | 418.308 | 319.528 | 418.593 | 296.701 |
| Wall p99 | 419.136 | 364.882 | 420.064 | 319.326 |
| Total CPU p50 | 357.174 | 481.560 | 357.175 | 478.155 |
| Total CPU p95 | 396.448 | 547.178 | 396.837 | 536.986 |
| Total CPU p99 | 409.008 | 569.131 | 398.995 | 544.746 |
| Worker peak sum p50 | 26480 | 52960 | 26272 | 52544 |
| Worker peak sum p95 | 32168 | 64336 | 30753.2 | 61506.4 |
| Worker peak sum p99 | 32168 | 64336 | 31119.08 | 62238.16 |

Paired wall median reduction 26.56%/26.64%; p95 reduction 23.61%/29.12%. Repeated material batch gain gate passes. Total paired CPU median increases 35.04%/33.77%; sum of individual worker peak RSS doubles, an upper bound on simultaneous worker RSS, excluding parent; per-worker and parent high-water values are retained, not measured aggregate physical memory. This is not free speedup, per-case sequential nonregression, proof-level latency guarantee, or audio throughput. Two cores explicitly required.

Decision: **positive isolated batch feasibility only; production unchanged**. The scheduler has bounded fixed-size JSON jobs, per-batch timeout and worker reaping; it does not implement general public callback/fail-fast behavior, persistent workers or adversarial resource envelopes. No original fixed Python paired qualification, full candidate Python3.10/3.13/native suite or candidate CI claimed. Existing production source and its previous CI are separate from new evidence commits.

[Lossless evidence map](r41-2126-evidence-map.json) and [independent audit receipt](r41-2126-audit.launcher.json) retain the three raw gzip reports, source/library/fixture/driver identities, all observed child exits and independently recomputed p50/p95/p99. Original Python archive adapter expects a different schema, so its archive index is untouched. All raw bytes restore exactly. No favorable rerun or host pooling.

Next: predeclare a distinct persistent bounded worker protocol that measures serial and two-worker cold startup separately and repeated full batches including per-batch preparation/IPC, resource limits, explicit worker exit and error/result order; quantify whether startup duplication and static imbalance explain the CPU/RSS cost. Test cancellation/timeout and memory upper bounds before considering an opt-in production API. Original per-case sequential protections and full supported-version/native/CI gates remain required for adoption. P1/P3 callback admission and independent native memory work still open; no exhaustion.
