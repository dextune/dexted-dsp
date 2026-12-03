# Matched v1 proof verifier comparison

The default v1 certificate consumer is the target. Compare the latest 0.04 main revision with source test candidates using identical requests, coefficients, budgets, proof scope and acceptance semantics. The portable proof must remain byte-identical after canonical serialization.

Use the adoption suite's 36 public AutoEq representation pairs and 100 seeded analytic inputs, including the same 40 holdouts. Check the fixture hashes against the published 0.04 receipt. Retain the exact reference expected outcome and complete previous execution/proof states, including all 64-section UNKNOWN results. Validate acceptance against independent represented coefficient values and caller policy.

Measure the in-process check gate and the verifier on already parsed approved certificates. Run four alternating blocks per revision with three warmed repeats per case on the same logical CPU. Retain individual trials. Report public approval p50 and p95, analytic approval p95, full sweep latency, outcome counts, certificate hashes, and a scoped profiler attribution. Use the same budgets and Python environment. Separately check the release wheel from a fresh checkout.

Accept a candidate when the public verified approval p95 improves by at least 20%, the analytic approved tier does not exhibit a material regression, and outcome and certificate comparisons are exact. Test the altered arithmetic against the independent Fraction reference, including cancellations, extreme scales, and fallbacks. Treat each experiment as a measurement of the verifier and gate on this host.
