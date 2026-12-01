# Mathematics-first research program — initial checkpoint
Date: 2026-12-01. This program supplements, not replaces, the 9.5 master plan, M0–M7 and G0–G7. Original v0.1.0 905b5efb and sources.json bind both tracks. Current main baseline 2dcbc544. Retain the R32 repaired baseline, all rejected candidates and previous evidence; no pooling across hosts. Program milestones P0 provenance/corpus, P1 mathematics/implementation, P2 causal ablations, P3 real workflow, P4 independent replication/qualification. No self-awarded scores.

| ID | Research question | Predeclared decision and next action |
|---|---|---|
| RP-A01 | Can verified numerical-range geometry tighten characteristic quotient symbol bounds? | Fixed 14 exposed cases, strict targets U; see preregistration. Advance to independent timing only after finite correctness and bound-quality gate. |
| RP-A02 | Does constant 2 add useful coverage, and is its dependency admissible? | Verify upstream formalization at pinned revision, theorem statement, axioms, comparator and kernel checks, external mathematics review. Keep conditional path segregated and disabled. Quantify marginal changes separately from symbol improvements. |
| RP-B01 | Does exact DFT theory help exact SOS polynomial arithmetic? | Source model audit below; compare independently implemented small exact convolution/transform kernels to direct and FLINT in a future preregistration. No claim that conventional FFT/NTT realizes the paper's exponent. Seek a finite-width reusable network with actual crossover; no production adoption without exact output and resource qualification. |
| RP-C01 | Can fraction-free/target-aware independent SOS proofs beat strong baseline? | Existing primitive FLINT evidence, preserve all adverse cases; select structural candidate and existing frozen regression gate. |
| RP-D01 | Practical corpus and workflow | Develop manifest of public licensed represented coefficient sources, separate synthetic/field cases. Existing miniDSP/WebRTC/Beocreate demonstrations are not external adoption. |
| RP-E01 | Independent quality gates | New candidate-frozen validation sets, independent host and external expert/user evidence where available. No AI self-review substitution. |

## Upstream source review (2026-12-01)
Git remote HEAD observed 3344da59991ed94f9ba711217b29c1d760badfa6. GitHub path-specific commits API returned only adc7f1241b42e322a6451854ab7e4b4c146bf78a for both pinned manuscript directories (not proof of absence of all errata). Current tree API was truncated; targeted raw files nevertheless retrieved:
- https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/ComparatorChallenges/CompleteCrouzeix.json SHA256 458866285eca662c7e35786aef3332e44d4d46edee29a4c0c09a8a67a46fa22c: solution OAI.Analysis.NumericalRange.Main, declaration OAI.CompleteCrouzeix.main, permitted axioms propext, Quot.sound, Classical.choice; nanoda false. Challenge file SHA256 6b63c6180f5507b341b323af4668050a32226526f56359563286efc509e8afbc is a statement with sorry, not itself a proof. Its finite positive dimensions, Kronecker polynomial and L2 operator norm align with the project contract.
- https://github.com/openai/math/blob/3344da59991ed94f9ba711217b29c1d760badfa6/lean/OAI/Analysis/NumericalRange/Main.lean SHA256 fbbd1e3e5006b9a851b91899e9544793d6e426cf92ab8216a68e4136bf80a8b4 contains a proof body importing DomainBound; no transitive axiom or kernel verification performed. Catalogue also lists DirectCrouzeix and StructuralCrouzeix. Toolchain v4.34.1; no lean/lake on N100 PATH. Comparator README requires comparator/landrun/lean4export plus lake cache. Inspect exact DirectCrouzeix config next; do not install large dependencies or change host without separate resource plan. Existing theorem-review-20261129.json unchanged. Source presence is meaningful progress, not independent verification or permission to enable constant 2.
- Exact DFT pinned introduction: unrestricted exact complex field operations and specified roots, not bit complexity or stable floating point. The explicit block uses m=10^6 and W*=2^71 arrays, exponent theta≈0.99999999999978936; author explicitly gives no useful crossover estimate. Full network is not feasible on N100. Explore finite exact substructures and polynomial convolution only if an independently verified practical candidate can be derived. Conventional exact convolution is a comparator, not itself evidence for the novel theorem.

## Cadence and resumption
Every effective checkpoint records hypothesis, source identity, artifacts, actual exit and next command in companion JSON. Count only substantive progress, not blocked runs. Every 10 effective checkpoints adversarial review; every 30 revisit both research axes; initial horizon 100. Keep no-regression/host lock/owner and publication contracts. Any performance experiment uses the unchanged relevant gate, or separately preregistered new capability contract. No changes to production or qualification in this initial screen. Corpus/holdout policy: candidate frozen before new validation generation; exposed sets become regression; external truly blinded/field data are separate. Before P2 set numerical targets and uncertainty for each scope, before P3 identify representative use cases and licenses, before P4 obtain actual external review/replication.


## Dot VM checkpoint 01 (RP-A02)

[VM baseline and controlled ablation](../../validation/runs/crouzeix/20261201-001500-vm-baseline/README.md): preserved exact outputs on 14 exposed cases and did not add strict passes. Published upstream dual-kernel evidence is available for the exact release; application proof and independent validation remain open. Keep both research tracks and predeclare a fresh holdout next. VM results are not pooled with N100.


## Dot VM checkpoint 02 (RP-A02)

[Application bridge and controls](../../validation/runs/crouzeix/20261201-011329-matrix-bridge-controls/README.md): the matrix-valued boundary-to-interior argument uses scalarization with two independent unit vectors and handles degenerate enclosures separately. In six frozen known-answer cases, polygon geometry added two strict passes; factor 2 added none. No timing or release gate. Broader candidate-frozen validation, serialized polygon consumer, and external review remain open. RP-B01 stays active.


## Dot VM checkpoint 03 (RP-B01)

[Exact convolution feasibility controls](../../validation/runs/exact-dft/20261201-021400-integer-convolution-feasibility/README.md) verify a conventional small finite-field baseline against direct DFT and FLINT. In two fixed synthetic SOS chains, five integer products exceed the chosen signed interval, including four denominator products. Next quantify bit growth and preregister a wider range and equal-contract comparison. This is not the pinned exact-complex DFT construction. RP-A02 and its separate held-out targets remain active.


## Dot VM checkpoint 04 (RP-B01)

[Source-derived coefficient growth](../../validation/runs/exact-dft/20261201-031751-source-corpus-coefficient-growth/README.md) verifies 346 direct/FLINT products across 20 archived chains. No actual coefficient group fits the wider trial prime; the shorter operand still contains at most three coefficients. Test direct three-term/FLINT and coefficient normalization boundaries before investing in multi-prime transforms. No timing or production changes.


## Dot VM checkpoint 05 (RP-A02)

[Complex and degenerate enclosure controls](../../validation/runs/crouzeix/20261201-042134-degenerate-enclosure-controls/README.md): both bound geometries pass the same 2/7 strict targets; direct FLINT passes 4/7. Point and segment controls point to a narrower checked normal-matrix path. Factor 2 remains conditional and added no passes. No production change.


## Dot VM checkpoint 06 (RP-A02)

[Checked affine-Hermitian controls](../../validation/runs/crouzeix/20261201-051255-affine-hermitian-controls/README.md) recover four strict passes in six designed target checks, including the two exposed point and segment cases. Direct FLINT passes the same four. The rotated interior peak is not missed, and the nonnormal claim is refused. No production change. Interleave RP-B01 normalization while preparing a larger matrix-valued holdout and independent consumer.


## Dot VM checkpoint 07 (RP-B01)

[Exact content normalization](../../validation/runs/exact-dft/20261201-061819-content-normalization/README.md) restores all direct/FLINT arrays and reproduces canonical v1 reports. Extracting content does not add single-prime coverage; the largest reduced product is 763 bits. Preregister a direct versus FLINT same-contract timing comparison without compromising either research axis.


## Dot VM checkpoint 08 (RP-B01)

[Paired exact SOS multiplication](../../validation/runs/exact-dft/20261201-071820-paired-sos-multiplication/README.md) keeps exact outputs and proof bytes but does not meet the preregistered 5% end-to-end gate: median changes -0.05% and +0.20%. Keep production direct multiplication. Prioritize RP-A02 matrix-valued holdout next; revisit crossover only for preregistered longer/reusable workloads and unchanged proof contracts.


## Dot VM checkpoint 09 (RP-A02)

[Matrix-valued controls](../../validation/runs/crouzeix/20261201-081500-matrix-valued-affine-holdout/README.md) closed all 12 exact positives, including 12 not closed by either general lane. No speed or production claim. [Tenth effective checkpoint review](../../validation/runs/crouzeix/20261201-081500-matrix-valued-affine-holdout/tenth-checkpoint-review.md) retains both tracks and the established safety constants. Next: independent research wire consumer and hostile controls.


## Continuous VM performance campaign: exact SOS consumer

[Paired runtime experiment](../../validation/runs/performance/20261201-083844-dyadic-sos-verifier/README.md): 867.342 → 49.648 ms (17.47×); 865.465 → 50.508 ms (17.14×) on the 20-chain batch; the preregistered vm research gate passed. The prototype preserves exact tests and uses package code as an unchanged producer and reference oracle. Do not equate the measured proof workflow with general audio speed or public package performance. Next: stress wide/deep/long cases and use the required implementation model for any production design.


## Integrated Python SOS consumer

[Integrated implementation and clean-install evidence](../../validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md) passed the matched performance and correctness gates on the recorded VM. The default Python v1 verifier adopts the bounded exact shared path, with the existing Fraction fallback. Preserve both research tracks without making them a release claim. Prioritize compatibility and external reproducibility rather than repeated tuning on the same cohort.
