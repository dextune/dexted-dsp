// SPDX-License-Identifier: MIT
// Native C++20 and C ABI tests for 1..64 section partitioned verification and peak bounds.
#include "dexted_dsp/c_api.h"
#include "dexted_dsp/partitioned.hpp"
#include "dexted_dsp/peak.hpp"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

namespace {
void require(bool condition, const char* expr, int line) {
    if (!condition) {
        std::fprintf(stderr, "Assertion failed at line %d: %s\n", line, expr);
        std::exit(1);
    }
}
} // namespace

#define REQUIRE(cond) require((cond), #cond, __LINE__)

int main() {
    // 1. 48-section cascade (exceeds legacy 32-section limit!)
    std::vector<double> rows48;
    rows48.reserve(48u * 5u);
    const double comp0[5] = {0.625, 0.0, 0.0, -0.5, 0.0};   // DC gain = 1.25
    const double comp1[5] = {0.375, 0.0, 0.0, 0.25, 0.0};   // DC gain = 0.30
    for (double v : comp0) rows48.push_back(v);
    for (double v : comp1) rows48.push_back(v);
    for (std::size_t k = 2u; k < 48u; ++k) {
        rows48.push_back(0.98);
        rows48.push_back(0.0);
        rows48.push_back(0.0);
        rows48.push_back(-0.01);
        rows48.push_back(0.005);
    }

    REQUIRE(dexted_dsp_cascade_f64(rows48.data(), 48u, 1.0, 48u, 20000u) == -1);
    REQUIRE(dexted_dsp_partitioned_f64(rows48.data(), 48u, 1.0, 48u, 20000u) == 1);
    REQUIRE(dexted_dsp_partitioned_f64(rows48.data(), 48u, 0.1, 48u, 20000u) == 0);

    // 2. Export 48-section partitioned proof and verify with independent C++ consumer
    dexted_dsp_proof_info info{};
    info.struct_size = sizeof(dexted_dsp_proof_info);
    info.abi_version = DEXTED_DSP_PROOF_ABI_VERSION;
    std::vector<dexted_dsp_dyadic_leaf> leaves(256u);
    const int rc_proof = dexted_dsp_partitioned_proof_f64(
        rows48.data(), 48u, 1.0, 48u, 20000u, &info, leaves.data(), leaves.size()
    );
    REQUIRE(rc_proof == 1);
    REQUIRE(info.required_leaves >= 1u);
    REQUIRE(dexted_dsp_verify_partitioned_cover_f64(
        rows48.data(), 48u, 1.0, leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    ) == 1);

    REQUIRE(dexted_dsp_verify_partitioned_cover_f64(
        rows48.data(), 48u, 0.1, leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    ) == 0);

    std::vector<dexted_dsp_dyadic_leaf> bad_leaves = leaves;
    bad_leaves[0].depth += 1u;
    REQUIRE(dexted_dsp_verify_partitioned_cover_f64(
        rows48.data(), 48u, 1.0, bad_leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    ) == 0);

    // 3. 64-section boundary succeeds, 65-section rejected cleanly with -1
    std::vector<float> rows64(64u * 5u, 0.0f);
    for (std::size_t k = 0u; k < 64u; ++k) rows64[5u * k] = 0.99f;
    REQUIRE(dexted_dsp_partitioned_f32(rows64.data(), 64u, 1.0, 48u, 20000u) == 1);
    std::vector<float> rows65(65u * 5u, 0.0f);
    for (std::size_t k = 0u; k < 65u; ++k) rows65[5u * k] = 0.99f;
    REQUIRE(dexted_dsp_partitioned_f32(rows65.data(), 65u, 1.0, 48u, 20000u) == -1);

    // 4. Single-biquad peak enclosure on off-grid resonant peak at cos(w) = 0 -> exact peak = 2.0
    const double hidden[5] = {1.0, 0.0, 0.0, 0.0, 0.5};
    dexted_dsp_peak_bounds pb{};
    REQUIRE(dexted_dsp_biquad_peak_f64(hidden, 24u, &pb) == 1);
    REQUIRE(pb.status == 1);
    REQUIRE(pb.lower_bound <= 2.0 && pb.upper_bound >= 2.0);
    REQUIRE((pb.upper_bound - pb.lower_bound) < 1e-6);

    const float unstable[5] = {1.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    REQUIRE(dexted_dsp_biquad_peak_f32(unstable, 16u, &pb) == 0);
    REQUIRE(pb.status == 0);

    // 5. 48-section cascade peak enclosure
    dexted_dsp_peak_bounds pb48{};
    REQUIRE(dexted_dsp_cascade_peak_f64(rows48.data(), 48u, 14u, 48u, 20000u, &pb48) == 1);
    REQUIRE(pb48.lower_bound > 0.0 && pb48.upper_bound < 1.0);
    REQUIRE(pb48.lower_bound <= pb48.upper_bound);

    return 0;
}
