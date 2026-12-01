# Command-line interface

The CLI processes JSON coefficient/config files without executing them. It is an **offline verifier**, not an audio processor.

```bash
dexted-dsp check dev/examples/safe.json --output certificate.json
dexted-dsp verify dev/examples/safe.json certificate.json
# The following example deliberately fails the strict-gain condition:
dexted-dsp check dev/examples/hidden_peak.json
```

| Exit code | Meaning |
|---|---|
| `0` | Certified, or certificate verified |
| `1` | Condition failed / certificate invalid |
| `2` | Invalid input or execution error |
| `3` | Unknown due to proof resource limits |

For automated deployment gates, accept **only zero**. A failed sufficient-condition certificate does not prove that every surrounding device or application is unstable.

[Full CLI contract](API.md) · [Test guide](../guides/TESTING.md)

## New commands

`dexted-dsp demo hidden-peak` demonstrates an exact global peak missed by a sampled grid. `dexted-dsp inspect dev/examples/safe.json --output proof.json --report report.md` produces bound/reason/proof envelope. Existing `verify` rechecks both v1 core and new inspection proofs. `unknown` exits 3. [Developer contract](../product/inspection.md).


## Inspection/v2 options

`dexted-dsp inspect input.json --region-bits 32 --output proof.json` includes exact cosine-domain peak intervals for one stable biquad. Input JSON may contain `sample_rate_hz: 48000`; this metadata is bound into the proof and validated by `verify`. Existing v1 proof commands remain supported. [Proof contract](../product/inspection.md).

## Bounded file boundary

Filter files are limited to **128 KiB**, and certificate files to **4 MiB**.
The CLI opens a regular file once and reads at most the configured cap plus one
byte. Duplicate object keys, nonfinite or oversized numeric tokens, excessive
nesting, unknown filter fields and trailing data are rejected before arithmetic.
The filter snapshot owns its ordered coefficients, declared precision, threshold
and optional sample rate. Inspection and verification use that same snapshot
throughout the request, even if the input path is subsequently changed.

Output paths that already alias the input through a symbolic or hard link are
rejected. This is file-input protection, not an atomic device deployment gate;
another process can still change paths after they have been checked.

## Supervised verification

`dexted-dsp check input.json --isolated --timeout 5 --output proof.json` includes
proof generation and independent verification in one disposable worker.
The deadline covers the whole child request. Linux address-space enforcement
defaults to 256 MiB; this is not a hard RSS quota. See the
[worker contract](worker.md) for supported platforms, explicit wall-only mode,
failure states, and the remaining industrial resource gates.
