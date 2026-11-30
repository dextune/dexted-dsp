# R34 / N1: baseline native batch scope diagnostic
Declared 2026-11-30 13:25 KST, before diagnostic execution. Source main
403e533e730b0dd04d2664bfc1c2975259be856d; exact-commit CI 46347845215 and
specification audit 46347845259 succeeded. No repository AGENTS.md tracked;
host AGENTS.md read. Owner acquired after released R33 and idle DSP panes.

R33 v1 is closed on observable comparison/ABC incompatibility. Rather than
elide Python callbacks again, inspect distinct native C ABI batch overhead.
This is an additional, predicate-only diagnostic, not a substitute for the
frozen Python producer/canonical JSON/independent consumer roundtrip and not
a timing qualification. The C ABI predicate does not produce proofs.

Run once on CPU0, Technobot, Python 3.12.3 / GCC 13.3 Release, independent
checkout and isolated dependencies (Boost 1.83, CMake 3.31.6).
For each precision f32/f64, gamma 1, 0.1, smallest subnormal, test 4096
deterministic rows in each of three groups: small dyadic, general random
represented binary64 converted to target precision, and mixed extreme /
invalid / equality controls. Seed 20261130, retain exact fixture bits in
compressed JSON. For each group run one baseline C ABI batch; independently
attribute finite/stability gate, row+gamma decode, arithmetic width/fallback
and arithmetic evaluation with an instrumented helper (not a speedup
estimate). Verify every status against the independent Fraction reference
for valid rows and invalid status otherwise; confirm diagnostic and ABI
status equality. Save raw per-case wall/CPU, RSS, all statuses, source,
fixture, driver, library hashes and observed exit; no repeated favorable runs.

Potential next candidate only if profile supports it: hoist common gamma
validation/decode/width into one immutable batch-local context, preserve
per-row finite check before stability, per-row exception status, original
checked width and cpp_int overflow fallback. Do not precompute arbitrary
precision gamma powers if this shifts per-row allocation failure behavior.
A separate finite declaration and frozen candidate are required before any
comparative timing; full regression, native/CTest, supported Python and
exact-source CI still required before adoption. No audio throughput claim.
