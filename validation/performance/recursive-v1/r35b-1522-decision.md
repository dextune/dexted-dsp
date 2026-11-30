# R35b-1522: reference attestation rejected by independent super-resolution review

2026-11-30 KST, Technobot N100 / CPython 3.12.3 CPU0. The latest main at
acquisition was a719e4f3e9c3aaf0534af797e811f66452053dff. Its exact-main CI
46359744607 and specification audit 46359744665 both passed. The accepted
src/tests are byte-identical to 25c7592. R35 arithmetic feasibility remains
separate from this new admission experiment; its standalone screen was not
repeated.

## Finite initial screen

The pre-implementation plan was committed at 636078a. Frozen prototype
2299033c3ac1aa9a6062117903134a887a46a62f implements raw structural
attestation of selected Fraction and budget descriptors, callable code and
closure state, named globals and native arithmetic module bindings against
an isolated reference. It uses a read-only Rational ABC cache observation
and declines cold or invalidated cache, foreign state and tight resource
cases without changing the caller budget. This is standalone evidence code,
not an installed production path.

One finite initial execution, actual launcher exit 0, all 35 subprocess
exits 0. All 17 case groups matched: four synthetic inputs admitted, twelve
declined and replayed the literal path, all 37 canonical fixture roundtrips
matched, and the three real tangent cases admitted (136/147/147 work).
The pre/post-import comparison code, forwarding code, captured multiplication
closure, comparison operator, ABC hook, per-instance budget and foreign
math cases all declined and preserved observed callback/exception semantics.
No new independent arithmetic case was substituted for a decline. The case
named exact-work in the frozen driver actually supplies 60 units against
a 49-unit debit; do not describe it as an exact boundary test.

## Independent review — decisive failure

Before review implementation, 7d8da7e declared a separate clean/control
and two inherited-constructor mutation tests. The independent review driver
was frozen at a28f8dae45ffd1b654d3fe1027c2437943295baa; the admission code
remained byte-identical to 2299033. All six child exits were zero, but the
review launcher observed exit **1**, for two genuine unequal observations:

| Case | Literal | R35b |
|---|---|---|
| Clean control | same claim, 49-unit debit | same claim, 49-unit debit |
| Forwarding Rational.__new__ | 86 inherited constructor callbacks, remaining 99951 | admitted, 0 callbacks, remaining 99951 |
| Raising Rational.__new__ | ArithmeticError before first debit, remaining 100000, 1 callback | admitted, returned a root claim, remaining 99951, 0 callbacks |

Fraction.__new__ and _from_coprime_ints use super(Fraction, cls).__new__.
Attesting the *effective* Fraction.__new__ descriptor does not attest
the later superclass resolution. Both mutated cases passed the incomplete
guard. The initial screen is therefore insufficient. **Reject R35b
admission as frozen.** Do not run paired timings or repeat it seeking
favorable results. The exact primitive PRS arithmetic screen is retained,
but no production dispatch, performance gain, supported-version candidate
suite, native/CMake/CTest gate or candidate CI qualification is claimed.

## Lossless evidence and resume

The separate evidence map records raw/gzip SHA-256 and bytes, frozen source
and script identities, observed launcher exits 0/1, all 41 subprocess
exits, canonical proof hashes and both counterexamples. The read-only audit
passed with actual exit 0; this attests evidence integrity, not admission.
The existing paired archive schema is intentionally not used for these
non-timed diagnostics. Restore both raw JSON files from the corresponding
gzip archives to reproduce the audit/review inputs, without overwriting an
existing receipt or output. Both favorable and unfavorable observations are
retained.

Next checkpoint: retain accepted production and re-read latest main/owner.
A new P3 admission identity, if pursued, must capture **all relevant raw MRO
layers and super resolution**, nested code global references (including the
nested changes function), callable closure/defaults/code and native module/
ABC dependencies. The present per-request structural hashing is deliberately
expensive; a separately declared compile-once, read-only identity-check
graph might amortize it, but trusted pre-import attestation, mutation
coverage, supported runtimes and actual guard cost are unproven. Do not
treat an identity snapshot of an already instrumented environment as proof
of native capability. If the dependency boundary cannot be proved, or
admission/setup consumes the available gain, close this P3 integration route
and reprofile P1 quotient-to-norm or distinct native proof allocation paths.
No global exhaustion or audio throughput claim.
