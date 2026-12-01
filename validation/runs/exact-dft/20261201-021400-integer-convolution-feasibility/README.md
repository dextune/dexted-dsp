# RP-B01: Small exact integer convolution feasibility

Scheduled checkpoint: 2026-12-01 11:15 KST. Actual start: 2026-12-01 02:14:00 UTC. Tested project revision: `14c6738c48eba33ebb501a431462b493366eea36`. [Preregistered scope and gates](preregistration.md).

| Cases | Exact transform admitted and verified | Refused; exact FLINT and Dexted baseline agree |
|---|---:|---:|
| Six known-answer and boundary controls | 4 | 2 (one magnitude, one length) |
| Sixteen integer products from two four-section SOS chains | 11 | 5 (all magnitude) |
| Total | 15 | 7 |

All 15 accepted transforms agreed in both directions with the independently expressed direct finite-field DFT and yielded the same coefficients as FLINT and Dexted. Both complete gain-gap polynomials and stable verdicts agreed after using the original exact baseline for refused products. These are two fixed synthetic filters, not a prevalence estimate. All five refused chain products had actual coefficients outside the centered interval, not merely pessimistic estimate failures (four denominator products and one numerator product). The full output and both refusal reasons are retained.

## Why the gates matter

Integer coefficients are formed using the project's exact dyadic representation. Zero-padding to at least len(a)+len(b)-1 transforms cyclic convolution into the desired linear polynomial product. The impulse reversal demonstrates a wrong output if padding is omitted. A product coefficient contains at most min(len(a),len(b)) terms, giving the conservative absolute bound recorded per row. When it is at most 32,768, every coefficient has a unique centered representative modulo the checked prime 65,537. At +32,769 the residue would decode as -32,768; it was refused. With the arithmetic result reconstructed, the downstream strict gain/certificate decision has not itself been independently tested by this pilot.

This is ordinary finite-field radix-2 convolution as a baseline for the Exact DFT research track, not an implementation of the pinned manuscript's exact complex-field asymptotic construction. The root, reduction and centered reconstruction are finite and fresh checks; the pilot neither tests the manuscript nor measures a speedup, crossover, buffering cost or continuous-band certification. No shipped code, production status or timing samples changed.

Next: preregister a multi-prime reconstruction or wider-modulus baseline with exact overflow/range guards, measure bit-growth profiles before comparisons, and compare conversion, transform, inverse, recovery and the unchanged strong FLINT path at the same correctness contract before a timing claim. A large enough modulus is necessary, not sufficient for competitiveness on low-degree multiplications.

## Reproduce

At the tested revision, with Python 3.12 and `python-flint==0.9.0` on the designated Dot VM, set `PYTHON` to that interpreter. Use Bash and logical core 0. From the repository root, run `bash <this-run>/reproduce.txt`. The evidence file is self-contained; if checking out the older tested tree, copy only that evidence file into a scratch location and run it with the tested repository as working directory.

[Exact rows](raw.jsonl) · [Reproduction command](reproduce.txt) · [Run exit](run.exit) · [Environment](environment.txt) · [Input hashes](input-sha256.txt) · [Manifest](manifest.json). The observed experiment process exited 0. No GitHub Actions, approximate oracle, or pooled N100 timings were used.
