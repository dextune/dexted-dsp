// SPDX-License-Identifier: MIT
#include "dexted_dsp/c_api.h"
#include "dexted_dsp/mask.hpp"
#include <array>
#include <cstdlib>
#include <iostream>
#include <vector>

namespace {

void require(bool condition, const char* msg) {
    if (!condition) {
        std::cerr << "FAIL: " << msg << "\n";
        std::exit(1);
    }
}

void test_frequency_mask_pass_reject_and_tamper() {
    // 2nd-order Butterworth lowpass at fc = 4000 Hz, fs = 48000 Hz:
    // H(z) = (0.049532996 + 0.099065993 z^-1 + 0.049532996 z^-2) / (1 - 1.307285029 z^-1 + 0.505417014 z^-2)
    // DC gain = 1.0, gain at 2000 Hz ~ 0.969 (> 0.90), gain at 16000 Hz ~ 0.0405 (< 0.06)
    const std::array<double, 5> lp = {
        0.04953299635725993,
        0.09906599271451986,
        0.04953299635725993,
        -1.3072850288491234,
        0.5054170142781631
    };

    const dexted_dsp_mask_band_spec passband{0.0, 2000.0, 48000.0, 0.90, 1.02, 1u, 1u};
    require(dexted_dsp_mask_band_f64(lp.data(), 1u, &passband, 48u, 40000u) == 1, "passband mask should pass");

    dexted_dsp_proof_info info{sizeof(dexted_dsp_proof_info), DEXTED_DSP_PROOF_ABI_VERSION, 0, 0, 0, 0, 0, 0, 0};
    dexted_dsp_cosine_q64 bracket{};
    std::vector<dexted_dsp_dyadic_leaf> leaves(256u);
    const int rc = dexted_dsp_mask_band_proof_f64(
        lp.data(), 1u, &passband, 48u, 40000u, &info, &bracket, leaves.data(), leaves.size()
    );
    require(rc == 1, "passband proof export should succeed");
    require((info.flags & DEXTED_DSP_PROOF_COMPLETE) != 0u, "proof complete flag must be set");
    require(info.required_leaves >= 1u && info.required_leaves <= leaves.size(), "leaf count valid");

    const int ver_ok = dexted_dsp_verify_mask_band_cover_f64(
        lp.data(), 1u, &passband, &bracket, leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    );
    require(ver_ok == 1, "independent C++20 mask consumer should accept valid cover");

    // Tamper 1: Narrowing the cosine bracket inward must be rejected by independent 192-bit cosine check!
    dexted_dsp_cosine_q64 narrowed = bracket;
    narrowed.lo_mag_lo += 1000ULL; // makes positive c_lo larger -> narrows [c_lo, c_hi] inward!
    const int ver_narrow = dexted_dsp_verify_mask_band_cover_f64(
        lp.data(), 1u, &passband, &narrowed, leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    );
    require(ver_narrow == 0, "inwardly narrowed cosine bracket must be rejected");

    // Tamper 2: Dropping a leaf breaks cover completeness when >1 leaf, or corrupting depth fails
    std::vector<dexted_dsp_dyadic_leaf> bad_leaves = leaves;
    bad_leaves[0].depth += 1u;
    const int ver_gap = dexted_dsp_verify_mask_band_cover_f64(
        lp.data(), 1u, &passband, &bracket, bad_leaves.data(), static_cast<std::size_t>(info.required_leaves), 2000000u
    );
    require(ver_gap == 0, "incomplete dyadic cover must be rejected");

    // Stopband pass (< 0.03; gain at 16 kHz is ~0.02354) vs stopband leak (< 0.02 fails at 16 kHz)
    const dexted_dsp_mask_band_spec stop_ok{16000.0, 24000.0, 48000.0, 0.0, 0.03, 0u, 1u};
    require(dexted_dsp_mask_band_f64(lp.data(), 1u, &stop_ok, 48u, 40000u) == 1, "stopband < 0.03 should pass");

    const dexted_dsp_mask_band_spec stop_tight{16000.0, 24000.0, 48000.0, 0.0, 0.02, 0u, 1u};
    require(dexted_dsp_mask_band_f64(lp.data(), 1u, &stop_tight, 48u, 40000u) == 0, "stopband < 0.02 should fail");

    // Strict equality at DC (exact binary coefficients: (0.25+0.5+0.25)/(1-0.5+0.5) == 1.0) must fail closed (0)!
    const std::array<double, 5> exact_dc_unit = {0.25, 0.5, 0.25, -0.5, 0.5};
    const dexted_dsp_mask_band_spec dc_eq{0.0, 0.0, 48000.0, 0.0, 1.0, 0u, 1u};
    require(dexted_dsp_mask_band_f64(exact_dc_unit.data(), 1u, &dc_eq, 48u, 40000u) == 0, "strict equality at DC must reject");

    // Nyquist exceeded -> -1 invalid input
    const dexted_dsp_mask_band_spec above_nyq{1000.0, 25000.0, 48000.0, 0.0, 2.0, 0u, 1u};
    require(dexted_dsp_mask_band_f64(lp.data(), 1u, &above_nyq, 48u, 40000u) == -1, "above Nyquist must return -1");
}

void test_minimum_phase_strict_vs_weak() {
    // Butterworth numerator [0.25, 0.5, 0.25] has double zero at z = -1 (unit circle):
    // weak minimum-phase == 1, strict minimum-phase == 0!
    const std::array<double, 5> butter = {0.25, 0.5, 0.25, -0.2, 0.1};
    require(dexted_dsp_minimum_phase_f64(butter.data(), 1u, 0) == 1, "Butterworth is weak minimum-phase");
    require(dexted_dsp_minimum_phase_f64(butter.data(), 1u, 1) == 0, "Butterworth is not strict minimum-phase");

    // Strict minimum-phase PEQ numerator (zeros strictly inside unit circle, negative b0 allowed!)
    const std::array<double, 5> strict_neg_b0 = {-1.0, 0.5, -0.06, -0.3, 0.1};
    require(dexted_dsp_minimum_phase_f64(strict_neg_b0.data(), 1u, 1) == 1, "strict min-phase with b0 < 0");

    // Pure delay numerator [0.0, 1.0, 0.0] is neither strict nor weak minimum-phase
    const std::array<double, 5> pure_delay = {0.0, 1.0, 0.0, 0.0, 0.0};
    require(dexted_dsp_minimum_phase_f64(pure_delay.data(), 1u, 0) == 0, "pure delay fails weak min-phase");
    require(dexted_dsp_minimum_phase_f64(pure_delay.data(), 1u, 1) == 0, "pure delay fails strict min-phase");

    // Maximum-phase allpass [0.5, -1.0, 0.0] -> root z = 2.0 > 1 -> fails both
    const std::array<double, 5> max_phase = {0.5, -1.0, 0.0, -0.5, 0.0};
    require(dexted_dsp_minimum_phase_f64(max_phase.data(), 1u, 0) == 0, "maximum-phase fails weak");
    require(dexted_dsp_minimum_phase_f64(max_phase.data(), 1u, 1) == 0, "maximum-phase fails strict");
}

} // namespace

int main() {
    test_frequency_mask_pass_reject_and_tamper();
    test_minimum_phase_strict_vs_weak();
    return 0;
}
