# Mathematics and research provenance

The executable **exact-frequency** filter predicate and cascade verification are classical, locally derived techniques. OpenAI's manuscript collection is a **research reference** for a conditional generalization, not a runtime dependency or a third-party audit.

## Proof notes

- [Exact biquad stability and gain decision](proofs/biquad.md)
- [Cascaded filters and finite interval covers](proofs/cascade.md)
- [Prepared SOS products and exact hybrid Sturm positivity](proofs/hybrid-cascade.md)
- [Minimum-phase, additive group-delay, and interval Sturm proofs](proofs/phase-delay.md)
- [Simple-pole DF1 enclosure and paired Bernstein ratios](proofs/cmsis-modal.md)
- [Zero-state SOS impulse-response L1 enclosure](proofs/bibo-l1.md)
- [State-space WCPG fixed-point verification and overflow witnesses](proofs/wcpg.md)
- [Feedback Delay Network (FDN) and time-varying TPT-SVF stability proofs](proofs/fdn-svf.md)
- [Chebyshev LDL* Rational Sum-of-Squares positivity certificates](proofs/rational-sos.md)
- [Minimal Lean 4 Proof-Carrying Consumer Kernel](proofs/lean4-kernel.md)
- [Conditional Crouzeix matrix-polynomial extension](proofs/crouzeix.md)

## External sources and review trail

- [Literature references](openai-math/REFERENCES.md)
- [Machine-readable upstream source revision and attribution](provenance/sources.json)
- [Research provenance and engineering process](PROVENANCE.md)

The research notes do not constitute a proof-assistant or independent safety audit. The runtime benchmark uses neither a faster FFT from OpenAI nor the general Crouzeix result.

## New bounded-gain mathematics and future research

- [Exact rational peak-gain enclosures](proofs/peak-enclosure.md) — implemented offline for fixed real filters
- [Pinned OpenAI matrix-theorem applicability research](design-notes/openai-math-adapter.md) — hypothesis only, not runtime


- [New: exact biquad peak-location region derivation](proofs/peak-localization.md) — integer/rational stationary-point isolation, no certified Hz interval

## Independent-algorithm review path

The [SymPy rational real-root auditor](../../dev/tools/validation/sympy_oracle_audit.py) is a separate algorithm from the shipped Bernstein certifier. [Review packet](review/INDEPENDENT_REVIEW_PACKET.md). It is **not** independent external human mathematical validation or formal verification.
