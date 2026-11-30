# R33-1218 v1 correctness rejection and continuation

2026-11-30 12:29 KST. Baseline production source abbcd1cd; declaration and
current profiles published at 7d486f8086ee12d7fb6dbba40758c5204febd136.
Exact-commit CI for that evidence-only checkpoint 46346801476 passed.
The first declaration commit attempt failed for missing local Git author
identity; no source or remote change occurred. Retried with per-command agent
identity only; fast-forward push succeeded. Host/global configuration unchanged.

The frozen prototype commit is 5d85c876a445d48493cf893f5bb17aa28e426cfc.
The complete patch (including tests), source hashes, focused and full
Python test logs, independent comparison script, both raw output logs and
actual launcher receipts are retained alongside this decision. The arithmetic
kernel represents a node by scaled integers, with implicit denominator
multiplication by 2**degree each split. No producer code changed.

* Current baseline profiles: 91 instrumented complete batches (18 original
  matrix, 37 hybrid, 36 supplementary); both child exits 0, launcher exit 0;
  source map unchanged. Not paired performance observations.
* Focused tests: 6/6 pass, exit 0 (rational child equivalence, malformed
  cover, cap and work boundaries, normal comparison hook replacement,
  optional allocation fallback, 37 frozen fixture proofs).
* Full Python suite: 466 methods, 437 pass and 29 explicit skips; exit 0.
  Skips are 18 native-library absent, eight optional symbolic dependencies
  and three cgroup environment skips. This is not native-enabled qualification,
  nor Python 3.10/3.13 qualification.
* Independent protocol review (separate literal source and frozen candidate
  processes): both launcher exits 0; nevertheless **four observations differ**.
  In the normal forwarding case, old Fraction __lt__ code hook is called
  nine times and the candidate zero times. A raising hook causes old
  ArithmeticError at remaining work 999936, while candidate returns True
  at the same remaining work. The identity-only function guard is insufficient.
  Independently, a changed numbers.Integral.__subclasshook__ after clearing
  ABC caches runs once on the literal comparison against int, but never in
  the candidate. Its raising version also changes rejection to success.
  Both are concrete compatibility counterexamples to the proposed comparison
  elision; the successful receipt is only script execution, not a passing
  equality gate. Neither result is hidden by the focused/full-suite passes.

Decision: reject v1 at the predeclared correctness gate. No timed
baseline/candidate trials, no new p50/p95/p99 or improvement percentage,
no native/CMake/supported-version candidate gate, and no production merge.
Do not replay v1 timing. The accepted repaired-R32 line is unchanged.

A substantive repair would need either literal comparison/charge semantics
with owned integer nodes, or a demonstrably side-effect-free comparison
protocol that declines on mutable callable code and ABC cache misses without
warming caches or observing foreign descriptors. Prove old error/debit order
on every fallback, and independently review registered ABC descendant hooks,
__class__ access and pre-import instrumentation. P3 fraction-free signed
Sturm, P1 quotient-to-norm and N1 native qualification remain open; no
exhaustion is claimed. Any new candidate is a separately frozen identity.
