# CI lane design template — does not enable new workflows

| Lane | Proposed trigger | Work | Bounds and evidence |
|---|---|---|---|
| Pull request | Core, API, data or tooling change | Existing unit tests, manifest audit, 2-second smoke, small golden/tampering checks and clean install | Account for every case and skip within the budget; never describe this as a full long run |
| Nightly | Approved daily execution | Target of 50,000 coefficient fuzz cases, a standard corpus subset and six 30-minute pilot signals | Immutable case logs; separate slow or unresolved queue |
| Weekly | Approved recurring execution | Full 24-record, 76-hour synthetic suite, real-data subset, three-host differential test and RSS | Approve data rights, download expense and runner capacity |
| Release candidate | Manual approval | Complete fixed holdout and real sessions; 24h×3 and 72h×1 wall-clock soaks; external reproduction | G0–G7 signoff precedes release |
| Source or dependency change | Change driven | Repeat affected proof, native, benchmark and certificate-compatibility checks | Capture a new run without mutating old evidence |

Retrieve large originals by content hash from authorized storage. The install step does not download media. Move expiring CI artifacts to permanent evidence storage and verify integrity.

The planning command `longrun.py run --profile qualification` measures signal material-hours, not wall-clock soak. A soak needs separate worker orchestration and measured monotonic elapsed time. Do not advertise a nonexistent soak CLI as runnable.
