# Compact proof transport pilot — protocol v1

This protocol is fixed before compact-transport measurements. Compression uses
the standard zlib codec; it is not a new algebraic proof algorithm. Neither a
compression ratio nor a checksum establishes mathematical validity.

## Frozen cases and comparison

Use all 37 entries, including adverse/strict-boundary cases, from
`benchmarks/suites/fixtures/hybrid_pilot_v1.json`, SHA-256
`500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3`.
Generate each v2 certificate once before timing from the original represented
coefficients and binary64 threshold. Retain the generated status and proof hash.

Two timed boundaries perform the same strict-PASS approval check against the
original caller input, precision and threshold:

1. Canonical JSON serialization, bounded JSON parsing and the independent
   rational certificate consumer.
2. The same serialization, compact encoding, bounded compact decoding, bounded
   JSON parsing and the same independent rational consumer.

The second lane includes compression and decompression costs. Producer work,
file I/O, worker supervision and network transport are excluded from **both**
lanes. This is a proof transport/consumer comparison, not an end-to-end engine
speed claim. Rejection and UNKNOWN proofs must never become approvals; this
comparison does not time independent rejection-witness validation.

## Observations and failure handling

For every case/method, retain one first-call observation, five warmups and at
least 30 untrimmed timed observations. Shuffle method order with seed 20261129.
Retain bytes, exact serialized-payload hashes, result, p50/p95/p99 and all raw
timings. Decode the compact result back to the exact original JSON bytes and
check that identity before accepting its observation. Errors fail the run and
remain in the ledger. No case is removed in response to compression or timing.

Report aggregate mean-byte reduction and each case's byte reduction separately.
Report PASS, rejection and UNKNOWN populations separately. A 70% reduction target
is assessed from the measured whole frozen population; favorable large proofs
alone cannot establish it. A speed regression remains visible even when bytes
improve. A source change requires a new append-only run path.

Record source revision/clean state, relevant source digests, fixture digest,
Python/zlib/OS/CPU versions, random seed, all source statuses and output hashes.
This is one shared virtual host, not a dedicated machine or independent
reproduction. RSS, long-duration robustness, transport authentication and the
master plan's external/release gates are outside this experiment.
