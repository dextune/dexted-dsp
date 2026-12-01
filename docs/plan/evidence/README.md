# Industrial planning toolkit evidence

[Plan index](../README.md) · [Execution runbook](../10_EXECUTION_RUNBOOK.md)

## What ran

The fixed manifest's A01–A06 ran to completion: six 30-minute synthetic stereo 48 kHz inputs, generated and processed by streaming. Totals: **3 record-hours, 1,036,800,000 scalar samples and 4,147,200,000 input bytes**. Raw waveforms were not retained; the full input and output SHA-256 digests and actual frame counts were recorded. Regenerate under the same pinned environment, or use `--retain-waveforms` to create the full files.

[Per-record JSON](bootstrap-pilot.json) · [Execution log](bootstrap-pilot.log) · [16 toolkit regression tests](tooling-tests.log)

| ID | Family | Signal length (s) | Frames processed | Largest difference across block partitions | Largest absolute f32 vs f64 error |
|---|---|---:|---:|---:|---:|
| A01 | sweep | 1800 | 86,400,000 | 0 | 3.81707378e-08 |
| A02 | multitone | 1800 | 86,400,000 | 0 | 2.32887661e-08 |
| A03 | wideband | 1800 | 86,400,000 | 0 | 3.16918552e-08 |
| A04 | transients | 1800 | 86,400,000 | 0 | 2.74896784e-08 |
| A05 | silence_recovery | 1800 | 86,400,000 | 0 | 3.39172466e-08 |
| A06 | drift | 1800 | 86,400,000 | 0 | 3.65359665e-08 |

The largest observed error was **3.81707378483e-08**, a numerical regression result for the supplied two-section dyadic reference filter. It is not an industrial accuracy specification for other inputs, filters or processors. The predeclared tolerance `3e-6` applies to this reference filter.

## What did not run

The Dexted core was **not called** (`dexted_core_executed=false`). Waveform processing used SciPy `sosfilt`; alternative chunk partitions of the same engine check state continuity, not an independent mathematical oracle.

Real industrial material, the complete 24-record/76-hour profile, 24h/72h wall-clock soaks, customer hardware and external review are not covered. The 100,000 coefficient-case corpus and 3,000 real exports are targets. `--with-dexted` can invoke the installed library for coefficient certification; it was not part of this local evidence.

## Runtime and memory scope

The combined recorded execution time was about 95.301 seconds for 3 signal-hours. This measures the whole toolkit, including synthesis, hashing, three numerical lanes and result accounting. It is neither Dexted latency nor real-time audio throughput.

RSS is the process-lifetime high-water mark, including Python, NumPy, SciPy and every lane. It is not Dexted's incremental or native memory cost. Environment and runner/manifest hashes are in the JSON.

## Reproduce

```bash
python -m unittest discover -s docs/plan/tooling -p 'test_*.py' -v
python docs/plan/tooling/audit_plan.py
python docs/plan/tooling/longrun.py run --profile pilot --out validation/runs/industrial/20261201-001500-pilot-example
```

Use a new run directory with its actual UTC timestamp. OS and libm variation can change raw hashes; for comparisons needing exactly the same input, provide the already-generated originals and their hashes under appropriate rights.
