import Lake
open Lake DSL

package «dexted_verifier» where
  leanOptions := #[
    ⟨`autoImplicit, false⟩
  ]

@[default_target]
lean_lib «DextedVerifier» where
  roots := #[`DextedVerifier]

lean_exe «dexted_verifier» where
  root := `DextedVerifier
