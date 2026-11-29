# Python distribution reproducibility pilot — adverse result and predeclared fix

Measured source `f9c2d39aaf0d7a72d0235b92d59b81ee83381f4b`. Both offline wheel
installs and installed API / CLI smoke checks passed. Two direct wheels
had identical SHA-256 a641d9b308422f3464e8eb8ec9e88de488e4fa82c0e47a4453d0e32e5d084282.
Both sdists had different hashes; all 116 differing member records had
identical contents and differed in archive metadata (including wall-time
directory/generated-file mtimes). The two sdist-rebuilt wheels were equal
to each other but differed from the direct wheels: only ZIP permission
metadata for entry_points.txt and top_level.txt differed. The pilot FAILED
the complete reproducibility requirement. Raw compressed JSON SHA-256
after decompression: a7acc1869e446810d6b3253e8f5cdefa46f97cd0674f448b9c34583b920ac4d0. All 24 subprocess logs retained.
Evidence: [raw report](../../validation/reproducible_distribution/20261129-raw-pilot/report.json.gz),
[raw log bundle](../../validation/reproducible_distribution/20261129-raw-pilot/logs.json.gz).

## Predeclared corrective experiment

Use an in-tree PEP 517 backend delegating to setuptools. When an explicit
valid SOURCE_DATE_EPOCH is supplied, canonicalize wheel ZIP member order,
timestamps and regular-file modes (preserve executable bit), and sdist tar
member order, ownership, timestamps and file/directory mode, plus gzip header
mtime/name. Preserve all member paths and content; no RECORD content
changes. Reject unsupported special/duplicate/unsafe entries, preserve
executable intent, never alter files in source tree. Raw adverse result above
remains retained; compare *fresh* backend-produced artifacts, not retroactive
normalization of old evidence. When SOURCE_DATE_EPOCH is absent retain the
ordinary setuptools build behavior and make no determinism claim. Include
backend and build lock in sdist. Verify roundtrip member contents,
offline install, exact same two-build protocol and sdist-rebuilt wheels.
Do not publish distribution. Windows/macOS and native reproducibility stay
unqualified pending actual runs.
