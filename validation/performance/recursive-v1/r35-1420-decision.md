# R35-1420 signed primitive Sturm: arithmetic feasibility passes, integration pending

2026-11-30 KST. Current accepted source was read from main 4b3c618; source and
test trees are byte-identical to repaired R32 25c7592. Baseline profile and
pre-implementation declaration: 01f89a3b6a88a3447244627edb078d21e4a59824.
Standalone kernel and screen frozen at eb093357296333940ab020b4988a8e1520f51698
before execution. No production dispatch was added.

## Observed results

On Technobot N100, CPython 3.12.3, CPU0: one diagnostic batch for each of
37 original hybrid cases, all passed; actual profile worker/launcher exits 0.
The consumer Sturm function accounts for 0.015/0.017/0.018 s cumulative
within the three tangent instrumented complete roundtrip batches of
0.036/0.040/0.041 s. No inference about uninstrumented latency or speedup.

One finite screen, actual exit 0: 246 polynomials, 6,395 resource/claim
comparisons, zero observed disagreements. Distinguish the 1,552 *admitted*
integer evaluations (exact claim and exact consumed work match the old
rational path) from the 4,843 *declines* (4,750 literal errors, 93 literal
successes). The decline comparisons intentionally replay the unchanged
rational implementation; they do not independently establish correctness
of an integrated admission or exception path. All 246 generous-cap cases
admit. The 37 unchanged public canonical producer/consumer roundtrips pass;
all three actual Sturm claims also admit the standalone kernel:

| Fixture | Roots (-1,1) | Old/new work | Largest raw remainder numerator / denominator bits |
|---|---:|---:|---:|
| tangent-equality | 1 | 136 | 42 / 36 |
| tangent-one-ulp-above | 0 | 147 | 1045 / 1097 |
| tangent-one-ulp-below | 2 | 147 | 1052 / 1105 |

The integer kernel is independent of the producer's Sturm code. Positive
denominator updates and positive primitive-content removal preserve the sign
of each normalized rational stage. The work debit is computed from actual
degree drops. Conservative upper bounds check pre-cancellation products,
reciprocal estimates, sum denominators and Horner prefixes. This screen
does not prove universal resource compatibility, allocation-failure behavior,
or any caller-visible hook semantics. High-degree/raw-growth admissions
remain unqualified beyond the fixed screen.

The gzip archive restores the original complete 4.6 MB JSON byte-for-byte.
The read-only audit checks the raw hash, all source maps, script and fixture
hashes, actual launcher/worker exits, every row, and all wire hashes; exit 0.
The existing paired archive adapter accepts only the frozen paired driver
schema, so these diagnostic-only records have a separate lossless evidence
map, not a synthetic paired report or historical archive index entry.
To reproduce the read-only audit in a fresh checkout, restore
`r35-1420-screen.json` from its gzip into the evidence directory first,
and use a new output/receipt location (the audit intentionally refuses to
overwrite its existing evidence map).

## Decision and exact resume point

Arithmetic screen passed; P3 remains a promising *unqualified* route.
No production adoption, no paired p50/p95/p99/CPU/RSS results, no supported
version/native candidate suite or candidate CI claimed. There was no
performance rejection, and no new speedup claim. Do not repeat this
identical screen to seek different results.

Next: first check owner and fresh main. Before integrating this kernel,
write a bounded admission proof and separate implementation plan for the
native Fraction and _Budget protocol: raw module/class/instance descriptors,
code and closure mutation (including the R33 forwarding-code counterexample),
pre-import hooks, operator/builtins/global dependencies, and non-warming
numeric ABC state, including registered descendants and invalidated caches.
The older R27 guard is historical evidence, not automatically sufficient.
Either prove unsupported states take the unchanged literal path before
observable callbacks, or close this integration variant as incompatible.
Consider retaining the literal control/endpoint operations if doing so
preserves observable ordering and still eliminates rational remainder and
normalization work, with a new frozen identity and independent debit proof.
Quantify admission/setup and guard misses; the only current material
Sturm targets are three degree-four tangent workloads. If the guard cannot
amortize or be defended, move to P1 quotient-to-norm or a distinct native
proof allocation/representation route. A defensible integrated identity must
then receive the full focused, native-enabled Python/3.10/3.13, CMake/CTest,
CI and two frozen complete hybrid37 paired comparisons. No repository-wide
exhaustion; native proof throughput, memory, cache and parallel routes remain.
This is offline mathematical verification, not audio sample throughput.
