# 10. Execution runbook: available procedures and future work

[Document home](README.md) · [Evidence notes](evidence/README.md)

## 1. What this package provides

The industrial requirements, WBS, and validation protocol are accompanied by a standalone planning toolkit. `tooling/longrun.py` streams the entire dataset and runs regression checks with SciPy as the reference processor. `tooling/test_longrun.py` checks the generator and manifest, and runs state-related negative controls. This planning work did not change the production library runtime or API.

Run the commands from the repository root. If you only have the ZIP, run the same commands from the extracted directory containing `docs/plan`. Testing the existing library requires a full checkout and an installed Dexted package.

## 2. Set up the environment

The verified bootstrap combination is Python 3.13, NumPy 2.3.5, and SciPy 1.17.0. These are pinned for reproducibility, not identified as the latest releases. Without retaining raw long-duration data, the run can use a few hundred MB of memory and little output storage; actual resource use depends on the host.

```bash
python -m venv .venv
# POSIX: source .venv/bin/activate
# PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r docs/plan/tooling/requirements-tested.txt
python docs/plan/tooling/longrun.py validate
python -m unittest discover -s docs/plan/tooling -p 'test_*.py' -v
```

Expected manifest totals: 24 records, 76 record-hours, 248 channel-hours, and 93,081,600,000 uncompressed bytes. This step does not test every actual sample.

## 3. Quick smoke test: report the actual duration

```bash
python docs/plan/tooling/longrun.py run --profile smoke --out validation/industrial/smoke-001
```

Run each of the 6 scenarios for only **2 seconds**. The result records `profile=smoke`, the actual `duration_seconds=2`, and the originally planned duration separately. Do not count the smoke test as 3 hours of long-duration validation. The runner refuses an existing output directory.

## 4. Full pilot: generate and check all 6 records at 30 minutes each

```bash
python docs/plan/tooling/longrun.py run --profile pilot --out validation/industrial/pilot-001
```

By default, the runner generates, processes, and hashes every frame without retaining the raw waveform. Expect 6 records, 3 record-hours, and 1,036,800,000 scalar samples. Phase and counter-based noise use absolute indices across the full record rather than reusing a short clip. Processing time may be shorter than signal duration; it is not the wall-clock duration of a soak test.

## 5. Include coefficient certification with an installed Dexted package

In a full repository checkout, run:

```bash
python -m pip install ./src/python
python docs/plan/tooling/longrun.py run --profile pilot --with-dexted --out validation/industrial/pilot-with-core-001
```

This option certifies the reference SOS used for each record with `certify_cascade`, then rechecks it with `verify_cascade`. SciPy still processes the waveform. The runner fails explicitly if the current Dexted package is not installed. Check the summary field `dexted_core_executed` to determine whether the recorded local pilot used this option. If it is false, do not claim that Dexted validated 3 hours of real data.

The runner fails if certification for the reference filter returns UNKNOWN or REJECTED. This small bootstrap is not the benchmark runner that must retain and count all UNKNOWN outcomes across the large coefficient corpus. That runner improvement is work package B01.

## 6. Retain raw long-duration files when necessary

```bash
python docs/plan/tooling/longrun.py run --profile pilot --retain-waveforms --out validation/industrial/pilot-materialized-001
```

This generates about 4.1472GB of little-endian interleaved float32 input. Interpret filenames such as `A01.f32le` using the sample rate and channel count in the manifest. The raw files contain no audio container header. Do not upload them without authorization or add them to Git history unnecessarily.

To check SHA-256, compare the raw file bytes with the summary's input_sha256. If the waveform was not retained, regenerate it in the same pinned generator and environment and compare the hash. If another OS or libm introduces slight byte differences, use the original retained raw files for identical-input comparisons.

## 7. Full 24-record, 76-hour profile

```bash
python docs/plan/tooling/longrun.py run --profile qualification --confirm-long-run --out validation/industrial/full-001
```

Retention of raw waveforms is enabled only by the separate `--retain-waveforms` option. Calculate storage requirements before running. To run selected records, use options such as `--record C01 --record D01`, and report the actual count. A subset does not complete qualification.

## 8. Read results and handle errors

Each `<record>.json` gives the actual frame count, input/output hashes, numerical engine, maximum f32/f64 error, differences due to state partitioning, whether the core ran, elapsed time, and RSS measured over the process lifetime. The summary is generated only after all requested records finish. A directory from an interrupted run is partial evidence; do not rename it to imply completion.

`status=passed` means that the reference-runtime test met its conditions. External data, mathematical audit, a 24h/72h wall-clock soak, and full industrial approval have separate statuses. The RSS measurement includes the entire process and cannot be attributed to native code or Dexted alone.

## 9. Operational commands not yet implemented

The WBS calls for a runner for 100,000 coefficient cases, actual customer adapters, automation for exact high-Q settling and dwell, isolated RSS benchmarking, real-time playback on devices, orchestration for 24h/72h worker soaks, and acquisition of external datasets. Do not present hypothetical, nonfunctional CLI commands as working examples.

The [CI design template](templates/ci-lanes.md) describes execution responsibilities for PR, nightly, weekly, and release lanes. The plan alone does not automatically enable a new long-running CI workflow. R03 calls for workflow implementation only after operating costs, runners, permissions, and retention policies have been approved.

## 10. Audit the local documentation package

```bash
python docs/plan/tooling/audit_plan.py
```

This checks consistency across goals, work dependencies, long-duration manifest totals, internal links, and evidence scope. It is not proof of industrial algorithmic correctness. When publishing to GitHub, include all of `docs/plan` and the documentation hub link in one atomic tree and commit. If HEAD changes, reapply the work to the new base without overwriting the intervening changes.
