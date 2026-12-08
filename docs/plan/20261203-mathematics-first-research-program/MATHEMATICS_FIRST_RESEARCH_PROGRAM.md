# Mathematics-first production research

Use the [state ledger](MATHEMATICS_FIRST_RESEARCH_PROGRAM.json), [evidence index](../../../validation/README.md), and [mathematical contract](../../research/MATHEMATICS.md) when evaluating a verified checkpoint. The current ledger starts at the December 3 production-readiness work. Earlier runs keep their original provenance.

For the exact coefficient model, preserve strict Schur stability and whole-band strict gain checks. Compare changes on identical coefficient bits, thresholds, and budgets. Record failure and UNKNOWN separately. Deployment transformations must re-parse or decode the final values and pass the independent serialized-proof checker before publication. Treat physical DSP arithmetic and runtime clipping as distinct targets with explicit test platforms.

For Crouzeix work, use the established complete Crouzeix–Palencia constant $1+\sqrt 2$. Compare a numerical-range bound against an independently evaluated direct matrix norm, and record when the enclosure is too loose to decide. Keep the proposed constant 2 and its downstream consequences conditional.

For Exact DFT research, compare exact frequency samples with floating-point transforms of the same input and verify whether a finite set of samples answers the intended question. The published exact-DFT power-saving construction requires its own implementation and resource comparison. The current four-bin experiment uses ordinary Gaussian-rational arithmetic. The 0.07 run repeats the experiment and records a numerical-range enclosure screen on three public SOS cascades. See the [current measurements](../../../validation/runs/deployment/20261203-190647-verified-deployment-handoff/README.md).

Before a scheduled run, apply [the repository run contract](../../../AGENTS.md#scheduled-run-contract). Suggested next investigations are a verified tighter numerical-range enclosure, rigorous off-grid frequency bounds, and platform-specific fixed-point accumulator and rounding checks using the vendor intrinsics.
