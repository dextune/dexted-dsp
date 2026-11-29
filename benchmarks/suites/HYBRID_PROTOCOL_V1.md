# Hybrid exact-engine pilot v1

The frozen fixture [hybrid_pilot_v1.json](fixtures/hybrid_pilot_v1.json) contains
all 25 existing designed-SOS cases, preserving their precision and holdout
membership, plus 12 synthetic controls fixed before final timings. Its byte
SHA-256 is `500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3`.
The generator records the original fixture and independent oracle source
hashes. Expected verdicts come from the existing SymPy exact-root oracle,
without calling the hybrid producer. Controls cover 1,2,4,8,16,32 sections,
compensation, nondyadic strict equality and adjacent binary64 thresholds.

The controls were chosen to exercise new mechanisms and are not a held-out
claim of general performance. The existing holdout is reported as a separate
split; there are no field data, customer exports or external reproduction.

Methods are legacy v1, hybrid with preparation included, and hybrid using a
prepared producer. All methods include proof generation, canonical JSON
serialization, JSON decoding and the applicable independent checker. Every
raw trial retains producer/serialization/decode/checker timing components and
total time. Prepared construction is measured separately in untrimmed samples
and excluded only from the explicitly named prepared-warm method. The
consumer still reconstructs the original rational inputs on each call.

There are five warmups and at least 30 measured repetitions per case/method;
the method order is shuffled using fixed seed 20261129. All errors, UNKNOWNs,
unfavorable timings and status counts remain in the output. Any false claim
or unverified PASS makes the run fail. Legacy rejection timing has a weaker
output contract because v1 has no independent rejection certificate; that
cost must not be compared as equivalent proof work.

This in-process pilot excludes CLI parsing, process startup, supervision,
I/O and optional peak inspection. It does not measure RSS, independent hosts
or enforce a hard timeout. No release SLO or 9.5+ gate is passed by this pilot.
All source file hashes, source commit/dirty state, environment, frozen fixture
digest and raw observations are recorded. Source dirty state is disclosed;
for final evidence use a committed source checkout before creating the output.

```sh
python benchmarks/suites/generate_hybrid_fixtures.py --check
PYTHONPATH=src python benchmarks/suites/run_hybrid_v1.py --trials 30 --output validation/hybrid/new-run.json.gz
PYTHONPATH=src python benchmarks/suites/run_hybrid_v1.py --trials 30 --single-biquad-baseline --output validation/hybrid/new-biquad-run.json.gz
```

Existing output paths are refused. Historical benchmark files remain frozen.
Compare family/section/precision/split results, including regressions, rather
than using a pooled average to claim universal acceleration.

The second command selects **all** frozen one-section cases and adds the
existing `certify`/`verify_biquad` API. That is a stronger same-claim baseline
than invoking general SOS subdivision for one section. Improvements relative
to legacy SOS dispatch must not be presented as improvements over this
dedicated quadratic predicate without the corresponding measurements.

The runner supports losslessly compressed `.json.gz` with a fixed gzip header
timestamp of zero. There is no observation reduction. To inspect raw JSON:

```sh
python -c 'import gzip,sys;sys.stdout.buffer.write(gzip.open(sys.argv[1],"rb").read())' validation/hybrid/new-run.json.gz
python benchmarks/suites/audit_hybrid_v1.py validation/hybrid/new-run.json.gz
```

## Optional native proof pipeline

After building the native library, use the same frozen 37 cases:

```sh
PYTHONPATH=src python benchmarks/suites/run_hybrid_v1.py --trials 30 --native-library /absolute/path/to/libdexted_dsp.so --output validation/hybrid/new-native-run.json.gz
```

This adds `NativeCascade.certify_bytes -> parse_certificate_json ->
NativeCascadeVerifier.verify`, selecting binary32/binary64 from each case.
All Python comparator methods also use the same bounded parser in this lane.
The native producer stage includes its coefficient snapshot, **all** native
calls including an output-buffer retry, report construction and canonical
serialization. The separate native serialization timing is consequently zero
and explicitly labelled as already included, not excluded work. The library
load is outside the timed request and is disclosed separately. Library bytes,
native source files and available CMake build configuration are hashed/recorded.

The native/v1 rejection is a predicate outcome; it does not have the v2 exact
rejection-certificate contract. UNKNOWNs, differing resource budgets and
unequal rejection output must remain visible and cannot be marketed as
equivalent verified work. Native mode requires an integrated v2 parser and
the corresponding native proof APIs; it does not silently fall back if either
is unavailable.
