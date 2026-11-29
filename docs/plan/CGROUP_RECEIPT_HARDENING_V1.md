# Linux cgroup receipt hardening (preflight)

2026-11-29; engineering rubric B03/B04/B13/B14. Existing kernel
qualification evidence remains at its pinned source. This is a narrowly
scoped conservative policy, not a new hard RSS claim.

Hypothesis: even if a worker produces a valid proof, a malformed or
policy-mismatched terminal kernel receipt, residual process, OOM/pids
event or memory.max event must block approval. A memory.events max event
means an attempted charge encountered the configured limit; reclaim can
succeed without an observed overshoot. Classify it conservatively as
resource_limited, not as proof of OOM. Do not loosen the older peak or
policy checks. Verify receipt type and exact caller-bound memory/pids
limits, swap=0, nonnegative integer counters and boolean flags. Missing
or malformed receipts are internal errors, never successful. No change
to ordinary unconstrained/address-space-only paths.

Test actual positive worker and second verifier with controlled mock
cgroup receipts: valid receipt accepted, memory.max without OOM blocked,
OOM/pids/peak blocked, malformed/wrong-limit/policy-change/residual
blocked. Preserve prior cgroup kernel tests; run actual delegated kernel
checks only on explicitly authorized ephemeral CI subtree. Mock
observations are not kernel observations. No user-host controller changes,
OOM injection or long soak without a qualified, explicitly delegated
execution environment.
