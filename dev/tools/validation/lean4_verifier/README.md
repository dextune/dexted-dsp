# Minimal Standalone Lean 4 Consumer Kernel (`dexted_verifier`)

Standalone, zero-Mathlib Lean 4 (`v4.14.0`) Proof-Carrying Code (PCC) consumer
kernel for Dexted DSP certificates. The runtime Python (`src/python/`) and
C++20 (`src/cpp/`) libraries retain **zero** dependency on Lean 4 or Mathlib.

## Contents

| File | Responsibility |
| --- | --- |
| `lean-toolchain` | Pinned Lean 4 toolchain (`leanprover/lean4:v4.14.0`). |
| `lakefile.lean` | Lake package (`dexted_verifier`), library (`DextedVerifier`), and executable (`dexted_verifier`). |
| `DextedVerifier.lean` | Self-contained exact rational (`Q`) arithmetic and proofs/checkers for Schur denominator positivity, biquad quadratic positivity on `[-1, 1]`, dyadic cover / Bernstein positivity, and Chebyshev-basis Rational Sum-of-Squares soundness, plus golden vector `main`. |
| `export_lean_vectors.py` | Zero-dependency Python script converting live `biquad/v1`, `cascade/v1`, and `rational-sos/v1` certificates into deterministic Lean 4 vector modules and verifying them against the Python consumers. |

## Build and audit commands

### 1. Deterministic certificate export and Python-consumer check (no Lean required)

```bash
python dev/tools/validation/lean4_verifier/export_lean_vectors.py --check
```

To emit an auditable Lean 4 vector file alongside `DextedVerifier.lean`:

```bash
python dev/tools/validation/lean4_verifier/export_lean_vectors.py --output ExportedVectors.lean
```

### 2. Machine-check theorems and run golden vectors (requires Lean 4 / `lake`)

On a host with `elan` / `lake` installed:

```bash
cd dev/tools/validation/lean4_verifier
lake build
lake exe dexted_verifier
```

`lake exe dexted_verifier` exits `0` if and only if all golden Schur, quadratic,
dyadic-cover, Rational-SOS, and tamper-rejection checks pass.

## Honest scope note

- This kernel formalizes **only the minimal Consumer side** of the Proof-Carrying
  Code boundary, leaving floating-point / arbitrary-precision search heuristics
  in the untrusted Producer.
- `DextedVerifier.lean` (zero `sorry`/`axiom`/`admit`) proves the end-to-end soundness theorems `schurStable_den_pos`, `quadPositiveCheck_eval_pos`, and `verifyRationalSos_sound` (`verifyRationalSos target cert = true -> ∀ c ∈ [-1, 1], target(c) > 0`), and all live Python certificate vectors exported by `export_lean_vectors.py` have been compiled and machine-checked with `leanprover/lean4:v4.14.0` (`lake build`, `lake exe dexted_verifier`, and `lake env lean`). Live `cascade/v1` export uses `verifyDyadicTiling` on leaf coordinates alone. Bernstein control-point reconstruction inside Lean is a later milestone. The denominator theorem concludes positivity for the cosine polynomial via `biquadDenEval_eq_sosForm`.
- On CI hosts where Lean 4 (`elan` / `lake`) is not installed, `export_lean_vectors.py --check` still validates deterministic Lean vector emission and Python consumer parity.
- The formalized theorems establish mathematical transfer-function positivity
  for exact represented coefficients; hardware quantization, accumulator
  overflow, and physical target roundoff remain outside this transfer-function
  claim.
