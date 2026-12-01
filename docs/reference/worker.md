# Supervised decision requests

`dexted_dsp.worker.run_isolated(payload, limits)` accepts **bytes only** in the
existing CLI JSON filter format. It starts one disposable Python process, parses
one immutable filter snapshot, produces a mathematical proof, serializes that
proof, and independently verifies the serialized representation. A claimed
PASS additionally crosses a fresh disposable verification process, which
checks the caller's original bytes, exact certificate bytes, mathematical
identity, expected schema and policy receipt. The producer's status alone is
never sufficient. Both processes use the same remaining whole-request deadline
and caller-owned address-space policy. The parent accepts a positive terminal
result only after successful completion of both checks before that deadline. `bool(result)` raises `TypeError`; use `result.verified` explicitly.

```python
from dexted_dsp.worker import WorkerLimits, run_isolated

request = b'{"type":"biquad","precision":"float64","coefficients":[0.25,0,0,-0.5,0]}'
result = run_isolated(request, WorkerLimits(wall_seconds=5))
assert result.verified
assert not result.deployment_allowed
```

No SciPy, NumPy, SymPy, or extra worker dependency is required. The process is
started with the same Python interpreter and installed package as the caller.
It does not accept executable Python objects or arbitrary callable jobs. The
supervisor is a resource boundary, not a filesystem or network sandbox.

## Limits and platform support

| Constraint | Implementation and scope |
|---|---|
| Wall deadline | Caller-owned, default 5 seconds, maximum 30 seconds. Covers both interpreter startups, input parsing, producer, serialization, both proof checks and parent transport together. |
| Input bytes | Default/maximum 128 KiB, checked before parent hashing or parsing. |
| Proof bytes | Default/maximum 4 MiB; worker terminal transport also capped at 4 MiB including envelope overhead. |
| Subdivision | Existing defaults depth 48 and 20,000 nodes; maxima 128 and 100,000. |
| Address space | Linux `RLIMIT_AS`, default 256 MiB, configurable 32 MiB through 1 GiB. Installation is verified before arithmetic; already oversized startup mappings are refused. |
| Hard RSS | **Unsupported.** Any non-None `max_rss_bytes` requirement returns `unsupported` before work starts. Address space is not resident memory. |

On Windows and macOS the default requested address-space policy returns
`unsupported`. A caller requiring only wall supervision can explicitly choose
`WorkerLimits(address_space_bytes=None)`. An unsupported quota never silently
falls back to unlimited work. This implementation does **not** satisfy the
industrial plan's cgroup/Job Object hard-RSS requirement or its 24/72-hour soak
gate.

The parent uses bounded temporary files rather than pipe payloads. A full proof
cannot fill a pipe while the parent is waiting for process exit. A partial result
or a valid-looking result followed by a hung/crashed child cannot approve. A
timeout sends termination, waits up to 250 ms, then kills and attempts to reap for
up to 750 ms. These cleanup times are operating targets, not a real-time WCET
proof. `KeyboardInterrupt` propagates after child cleanup.

`elapsed_seconds` includes parent preparation, child execution, response reading,
and cleanup. A timeout observation is a timeout, not a completed latency sample.
`memory_enforcement='unconfirmed'` means no successful terminal receipt arrived;
the parent makes no claim that the child's requested quota was installed.

## Result contract

| State | `execution_status` | Meaning |
|---|---|---|
| Proven and independently checked | `completed` | `verified` can be true only with certified mathematics and `proof_status='valid'`. |
| Rejected or unresolved mathematics | `completed` | Separate `math_status`; always blocked. |
| Invalid JSON/filter | `invalid_input` | `math_status` is null; no mathematical rejection is asserted. |
| Deadline exhausted | `timeout` | No PASS, including when a result file appeared before the child hung. |
| Allocation/proof/transport cap exhausted | `resource_limited` | No PASS; a known producer decision may remain as diagnostic information. |
| Requested quota unavailable | `unsupported` | No unlimited fallback. |
| Crash, missing/malformed result, failed verification | `internal_error`, or `completed` with invalid proof | No PASS. A signal alone is not labelled as a confirmed OOM event. |

`request_digest` hashes the original bounded byte string; an oversized request is
not hashed and has an empty digest. The nested decision's `input_digest` preserves
the existing coefficient/threshold identity convention. The immutable request
parser also provides a distinct digest including precision and sample-rate
metadata. These are identity checks, not signatures or deployment attestations.
The caller must still bind an approved policy and the actual deployment bytes.

## CLI

```bash
dexted-dsp check dev/examples/safe.json --isolated --timeout 5 --output proof.json
dexted-dsp verify dev/examples/safe.json proof.json
dexted-dsp check dev/examples/safe.json --engine hybrid --isolated --output hybrid-proof.json
# Explicit wall-only supervision where RLIMIT_AS is unsupported:
dexted-dsp check dev/examples/safe.json --isolated --address-space-mib 0
```

With `--isolated`, stdout contains the supervised result including diagnostics.
`--output` writes the underlying v1 or v2 proof selected by `--engine`, so the
existing `verify` command can read it. `WorkerLimits(engine='hybrid')` selects
the hybrid producer for Python callers; the default remains `legacy`.
Exit 0 means a verified decision; 1 means a mathematical rejection;
2 means invalid input, unsupported policy or execution/verification error; 3
means unresolved mathematics, timeout, or a resource cap. Accept only exit 0.
`--timeout` and `--address-space-mib` require `--isolated`. Existing synchronous
`check` and `inspect` commands keep their previous proof schemas. Synchronous
`check` also requires independent serialized-proof verification before exit 0.

## Executed regression scope

`dev/tests/runtime/test_worker.py` exercises valid biquad/SOS requests, strict equality,
UNKNOWN, invalid input, byte caps, exact caller policy, failed independent
verification, child crashes, missing/oversized/malformed responses, premature
results followed by a hang, timeout cleanup and subsequent recovery. Linux-only
tests check the installed address-space receipt, an allocation exceeding that
quota, and quota-installation failure. These tests are finite regression evidence;
they do not establish cross-host reproduction or long-duration stability.

## F06a second-process fault containment

Only a claimed verified PASS starts the second process. Nonapprovals are
returned as before. The parent creates fresh bounded request/proof/policy
files from its original immutable request and the received proof, rather
than using the first process's input files. The second child enforces its
address-space policy before reading the request/proof and checks the proof
with the expected legacy or hybrid schema and represented inputs. The
receipt is bounded to 4 KiB and matched to request, proof, policy and
recomputed gate identity digests. Wrong or missing receipt, invalid proof,
crash, or deadline exhaustion cannot produce approval. A new whole-request
timeout is **not** started for verification. Failure is reported as timeout,
resource_limited or internal_error as appropriate. The public worker_pid
and exit_code fields still describe the initial worker. This deliberately
adds a cold process and repeated checking cost for PASS requests; in-process
decision APIs remain unchanged. It is fault containment, not a sandbox
against a malicious same-UID process, code tampering or an OS hard-RSS
quota. The independent verifier still shares the package's mathematical
checker implementation; this is a separate execution, not external audit.

`dev/tests/runtime/test_worker_second_verifier.py` injects swapped requests, forged
witnesses and digests, wrong schema/precision, proof-cap bypass attempts,
missing/malformed second receipts, crashes, timeout cleanup and quota
installation failure. Valid legacy/hybrid requests are rechecked and
post-fault recovery is tested.

## F06b optional Linux cgroup-v2 charged-memory policy

`run_isolated(..., cgroup_policy=CgroupMemoryPolicy(parent, max_memory_bytes))`
can additionally place both disposable workers into one fresh caller-delegated
Linux cgroup-v2 leaf. The parent path is an explicit non-root cgroup-v2
directory whose memory and pids controllers are already delegated.
The library never changes ancestor controls or silently enables them.
It installs and reads back `memory.max`, `memory.swap.max=0`,
`memory.oom.group=1` and `pids.max`, and requires memory.peak/events and
cgroup.kill. A tiny isolated Python launcher joins the leaf before loading
the package or untrusted request, then execs the normal worker. The second
proof checker joins the same leaf. A fresh leaf is used per request; the
caller process is outside the charge boundary.

Before returning approval, the supervisor kills any residual group processes,
checks the policy and memory/pids event receipts, and removes the leaf.
A residual process or policy change blocks approval even if cleanup succeeds.
Receipt type, counters and caller-owned memory/pids/swap limits must agree.
A memory.max event (including successful reclaim), OOM/pids-limit event,
or peak charge above the requested cap blocks approval. A max event is not
by itself proof of OOM or measured overshoot.
A missing kernel interface, delegation failure or unavailable OS returns
unsupported; there is no unlimited fallback. The same request deadline covers
creation, both worker stages and cleanup. The cleanup time is an operational
target rather than a real-time guarantee. The optional typed
`cgroup_receipt` reports the charged-memory peak and counters; the old
result schema omits this field when the policy is unused.

```python
from dexted_dsp import CgroupMemoryPolicy, WorkerLimits, run_isolated
policy = CgroupMemoryPolicy("/sys/fs/cgroup/my-delegated-dsp", 256 * 1024**2)
result = run_isolated(b'{"type":"biquad","coefficients":[0.25,0,0,-0.5,0]}',
                      WorkerLimits(address_space_bytes=None), cgroup_policy=policy)
assert result.verified  # on an authorized, configured Linux host only
```

Important scope: memory.max is a kernel cgroup *charged-memory* limit,
which includes more than process RSS and may transiently overshoot.
Charges before launcher migration and the outside parent are not included.
It is not an exact per-process or aggregate RSS limit. The existing
max_rss_bytes strict request remains unsupported and never aliases this
policy. The cgroup is not a sandbox against malicious same-UID code or a
privileged actor that can move processes/change controller settings.
The explicit delegation and launcher requirements must be checked on each
supported host. Actual long-duration tests and external review remain open.
