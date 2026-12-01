# Integrated Python SOS verifier validation

The Python v1 consumer uses exact, shared Bernstein controls by default for bounded dyadic covers. It retains the pre-existing Fraction checker for wider cases. No format, public Python signature, producer, native ABI or optional v2 change. The clean wheel installs with no runtime dependencies. Local source install does not imply a PyPI or GitHub Release.

## Matched performance comparison

A is the unchanged v1 verifier from 82e7bb4cf335a124552a2749bb11c0b4e4f0990e; B invokes the actual integrated Python package code. Both generate identical v1 proof bytes and encode/decode the same JSON before independent verification. Full is 20 exposed source-derived filter chains (17 Beocreate and 3 WebRTC, 18 certificates and two preserved rejections); short has three small protected controls; null runs A versus A on the full workload.

| VM process | Workload | A → B p50 | A → B p95 |
| ---: | --- | --- | --- |
| 1 | full | 868.592 → 52.557 ms | 911.952 → 63.321 ms |
| 1 | short | 0.371 → 0.253 ms | 0.515 → 0.382 ms |
| 1 | null | 883.970 → 896.828 ms | 925.521 → 964.169 ms |
| 2 | full | 894.727 → 52.691 ms | 1216.999 → 66.609 ms |
| 2 | short | 0.352 → 0.245 ms | 0.422 → 0.279 ms |
| 2 | null | 891.812 → 854.159 ms | 982.436 → 966.872 ms |

Both main comparisons passed the preregistered threshold. Source-derived full p50: **868.592 → 52.557 ms (16.53×); 894.727 → 52.691 ms (16.98×)**. Two fresh processes, 30 pairs each per full and short lane, two warmups, alternating AB/BA and reversed start; eight A/A pairs each. The prior research prototype is a different checkpoint. RSS A 32064 KiB versus B 33060 KiB, a 996 KiB increase within the predeclared 1 MiB margin; this is not a memory improvement claim. CPU and raw time receipts are archived. These data are not about general DSP throughput or platform-wide speed.

## Correctness and installation

- 71 equal decisions, unchanged canonical proof bytes, 644 invalid or boundary cases and 120 exact polynomial comparisons against separate direct transforms.
- Four focused API and algebra tests, including degree 64/depth 128, strict cap equality, overlapping covers, signed binding, unchanged wider-cover and bit-width fallback. The full source test suite ran 476; 445 passed with 31 skips.
- Built an sdist offline, built a wheel from the sdist, installed into a clean venv and ran public Python API and CLI from outside the checkout. CLI generation, verification and the supervised second process produced the same proof bytes. Malformed coverage and the hidden peak rejected with exit 1; the explicit budget example remained unknown with exit 3. Deployment authorization stayed false.
- Two initial packaging smoke invocations successfully built and installed but asserted the cascade-specific rejection status for a biquad. Both failed receipts are included; correcting the expected established biquad status allowed all checks to pass. Paths in package output are redacted; original log hashes are recorded. No effect on benchmark runs.
- No native changes or builds, GitHub Actions, non-Linux/platform qualification, external independent audit or distribution upload.

## Reproduce

Use this report's containing Git revision with exact candidate input hashes. From the root, set EVIDENCE to the absolute evidence directory and PYTHON to the measured Python interpreter.

    sha256sum -c "$EVIDENCE/inputs.sha256"
    (cd "$EVIDENCE" && sha256sum -c drivers.sha256)
    export PYTHONPATH=src/python OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
    for lane in preflight 0 1 rss-a rss-b; do
      timeout 125 taskset -c 0 "$PYTHON" "$EVIDENCE/bench.txt" "$EVIDENCE" "$lane"
    done
    timeout 95 taskset -c 0 "$PYTHON" -m unittest discover -s dev/tests -v
    REPO="$PWD" EVIDENCE="$EVIDENCE" bash "$EVIDENCE/build-and-smoke.txt"

[Protocol](protocol.md) · [Summary](summary.json) · [Raw pass 1](bench-0.jsonl) · [Raw pass 2](bench-1.jsonl) · [Source regressions](tests.log.gz) · [Installed package](package.log) · [Manifest](manifest.json) · [Docs validation](docs-check.log).
