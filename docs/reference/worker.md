# Supervised decision requests

`dexted_dsp.worker.run_isolated(payload, limits)` accepts **bytes only** in the
existing CLI JSON filter format. It starts one disposable Python process, parses
one immutable filter snapshot, produces a mathematical proof, serializes that
proof, and independently verifies the serialized representation. The parent
accepts a terminal result only after a successful child exit before the caller's
deadline. `bool(result)` raises `TypeError`; use `result.verified` explicitly.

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
| Wall deadline | Caller-owned, default 5 seconds, maximum 30 seconds. Covers interpreter startup, input parsing, producer, serialization, and independent verifier together. |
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
dexted-dsp check examples/safe.json --isolated --timeout 5 --output proof.json
dexted-dsp verify examples/safe.json proof.json
dexted-dsp check examples/safe.json --engine hybrid --isolated --output hybrid-proof.json
# Explicit wall-only supervision where RLIMIT_AS is unsupported:
dexted-dsp check examples/safe.json --isolated --address-space-mib 0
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

`tests/test_worker.py` exercises valid biquad/SOS requests, strict equality,
UNKNOWN, invalid input, byte caps, exact caller policy, failed independent
verification, child crashes, missing/oversized/malformed responses, premature
results followed by a hang, timeout cleanup and subsequent recovery. Linux-only
tests check the installed address-space receipt, an allocation exceeding that
quota, and quota-installation failure. These tests are finite regression evidence;
they do not establish cross-host reproduction or long-duration stability.
