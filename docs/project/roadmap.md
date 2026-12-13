# Roadmap

The [0.7.0 release candidate](../product/implementation-status.md#070-release-candidate) covers scalar CMSIS-DSP deployment, application quality measurements and reproducible Cortex-M simulation. The next checks focus on firmware integration.

## Practical validation priorities

1. **Measure a physical audio path.** Run the [stereo workload](../../examples/cmsis-realtime/cmsis-realtime.md#physical-cortex-m-port) with the production clock, cache, DMA and interrupts. Record p95, maximum block time and missed deadlines for the complete callback.
2. **Check arithmetic before switching kernels.** Keep the [Q31 Helium counterexample](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) in regression tests. A vector kernel needs its own rounding model and verification profile. The four matching Q15 fixtures cover only those inputs.
3. **Evaluate real presets.** Track Q15 refusals separately from inconclusive bounds. Review any new coefficient digest and set [response, SNR and silence limits](../reference/cmsis-deployment.md#quality-measurement) for the application. Expand the licensed holdout and reproduce timing independently.
4. **Check distribution and integration.** Repeat clean package installs and native consumer tests across platforms. Follow the [publication checklist](RELEASING.md) before publishing a release.

## Research and independent review

Preserve strict fixed-coefficient predicates and independent certificate replay. Open work includes independent mathematical review, certified Hz conversion and SOS peak localization. Evaluate matrix, MIMO and graph-level extensions separately with explicit assumptions and benchmarks. The [prospective benchmark protocol](../../benchmarks/suites/PROTOCOL_V2.md) describes the evidence needed for broader claims.

The Crouzeix `openai/math` result remains a conditional theoretical reference. The production runtime does not use the proposed constant 2.

## Synthetic W3C Cookbook model collection

The [deterministic EQ catalog, exact real-root oracle and 64-case holdout](../../benchmarks/suites/EQ_CATALOG_PROTOCOL.md) provide synthetic regression evidence. Field data still require documented permission and provenance.
