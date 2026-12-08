// SPDX-License-Identifier: MIT
#include "dexted_dsp/phase_delay.hpp"
#include <array>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <vector>

namespace {

void require(bool condition, const char* msg) {
    if (!condition) {
        std::cerr << "FAIL: " << msg << "\n";
        std::exit(1);
    }
}

void test_linear_phase_fir_and_nyquist_zero() {
    // Symmetric linear-phase FIR: B(z) = 0.25 + 0.5 z^-1 + 0.25 z^-2, A(z) = 1.
    // Exact group delay is identically 1.0 samples everywhere except the zero at z = -1 (Nyquist).
    const std::array<double, 5> fir = {0.25, 0.5, 0.25, 0.0, 0.0};

    const dexted_dsp_delay_band_spec pass_spec{
        0.0, 18000.0, 48000.0,
        0.999, 1.001, 1e-6,
        1u, 1u, 1u
    };
    const auto prod = dexted_dsp::phase_delay_detail::produce_delay_band(
        fir.data(), 1u, &pass_spec, 48u, 40000u, true
    );
    require(prod.status == 1, "linear-phase FIR should certify constant group delay 1.0 on [0, 18 kHz]");
    require(!prod.cover.empty(), "linear-phase FIR cover must be non-empty");
    const int ver = dexted_dsp::verify_delay_band_cover_f64(
        fir.data(), 1u, &pass_spec, &prod.bracket, prod.cover.data(), prod.cover.size(), 2000000u
    );
    require(ver == 1, "independent consumer must verify linear-phase FIR delay cover");

    // Strict inequality: max_delay == 1.0 must fail closed (0).
    const dexted_dsp_delay_band_spec strict_eq_max{
        0.0, 12000.0, 48000.0,
        0.0, 1.0, 0.0,
        0u, 1u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(fir.data(), 1u, &strict_eq_max) == 0,
            "strict equality max_delay == 1.0 must reject");

    // Strict inequality: min_delay == 1.0 must fail closed (0).
    const dexted_dsp_delay_band_spec strict_eq_min{
        0.0, 12000.0, 48000.0,
        1.0, 0.0, 0.0,
        1u, 0u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(fir.data(), 1u, &strict_eq_min) == 0,
            "strict equality min_delay == 1.0 must reject");

    // Nyquist transmission zero (z = -1 -> 24000 Hz) must be rejected!
    const dexted_dsp_delay_band_spec with_nyquist_zero{
        0.0, 24000.0, 48000.0,
        0.5, 1.5, 0.0,
        1u, 1u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(fir.data(), 1u, &with_nyquist_zero) == 0,
            "band containing Nyquist transmission zero must reject");

    const dexted_dsp_delay_band_spec at_nyquist_zero{
        24000.0, 24000.0, 48000.0,
        0.5, 1.5, 0.0,
        1u, 1u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(fir.data(), 1u, &at_nyquist_zero) == 0,
            "single-point band at Nyquist transmission zero must reject");
}

void test_negative_group_delay() {
    // First-order minimum-phase lead section: H(z) = (1 - 0.5 z^-1) / (1 - 0.1 z^-1).
    // At DC (z = 1): tau_g(0) = (-0.5 / 0.5) - (-0.1 / 0.9) = -1 + 1/9 = -8/9 ~= -0.8889 samples.
    const std::array<double, 5> lead = {1.0, -0.5, 0.0, -0.1, 0.0};

    const dexted_dsp_delay_band_spec neg_pass{
        0.0, 1000.0, 48000.0,
        -1.0, -0.5, 0.2,
        1u, 1u, 1u
    };
    const auto prod = dexted_dsp::phase_delay_detail::produce_delay_band(
        lead.data(), 1u, &neg_pass, 48u, 40000u, true
    );
    require(prod.status == 1, "negative group-delay band [-1.0, -0.5] should certify");
    const int ver = dexted_dsp::verify_delay_band_cover_f64(
        lead.data(), 1u, &neg_pass, &prod.bracket, prod.cover.data(), prod.cover.size(), 2000000u
    );
    require(ver == 1, "independent consumer must verify negative group-delay cover");

    // Floor above actual DC group delay (-0.5 > -0.8889) must reject!
    const dexted_dsp_delay_band_spec neg_fail_min{
        0.0, 1000.0, 48000.0,
        -0.5, 0.5, 0.0,
        1u, 1u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(lead.data(), 1u, &neg_fail_min) == 0,
            "negative group delay below floor must reject");

    // Ceiling below actual DC group delay (-0.95 < -0.8889) must reject!
    const dexted_dsp_delay_band_spec neg_fail_max{
        0.0, 1000.0, 48000.0,
        -2.0, -0.95, 0.0,
        1u, 1u, 0u
    };
    require(dexted_dsp::certify_delay_band_f64(lead.data(), 1u, &neg_fail_max) == 0,
            "negative group delay above ceiling must reject");
}

void test_multisection_ripple_and_antitamper() {
    // Two-section 4th-order lowpass cascade at fs = 48000 Hz.
    const std::array<double, 10> sos_f64 = {
        0.04953299635725993, 0.09906599271451986, 0.04953299635725993, -1.3072850288491234, 0.5054170142781631,
        0.04953299635725993, 0.09906599271451986, 0.04953299635725993, -1.0842021724855044, 0.2823341579145441
    };

    const dexted_dsp_delay_band_spec ripple_pass{
        0.0, 2000.0, 48000.0,
        4.0, 10.0, 1.5,
        1u, 1u, 1u
    };
    const auto prod = dexted_dsp::phase_delay_detail::produce_delay_band(
        sos_f64.data(), 2u, &ripple_pass, 48u, 40000u, true
    );
    require(prod.status == 1, "2-section cascade should satisfy loose group-delay + ripple spec");
    require(!prod.cover.empty(), "2-section cascade cover must be non-empty");
    const int ver_ok = dexted_dsp::verify_delay_band_cover_f64(
        sos_f64.data(), 2u, &ripple_pass, &prod.bracket, prod.cover.data(), prod.cover.size(), 2000000u
    );
    require(ver_ok == 1, "independent consumer must verify 2-section ripple cover");

    // Tight ripple (0.05 samples) on [0, 3500 Hz] must reject!
    const dexted_dsp_delay_band_spec ripple_fail{
        0.0, 3500.0, 48000.0,
        0.0, 0.0, 0.05,
        0u, 0u, 1u
    };
    require(dexted_dsp::certify_delay_band_f64(sos_f64.data(), 2u, &ripple_fail) == 0,
            "tight ripple spec must reject 2-section IIR cascade");

    // Budget exhaustion on tight-enough ripple must fail closed with -3 (unknown), never 1.
    const auto limited = dexted_dsp::phase_delay_detail::produce_delay_band(
        sos_f64.data(), 2u, &ripple_pass, 0u, 1u, false
    );
    require(limited.status == -3, "exhausted depth/node budget must return -3 (unknown)");

    // Anti-tamper 1: Narrowing the cosine bracket inward must be rejected by 192-bit cosine verifier.
    dexted_dsp_cosine_q64 narrowed = prod.bracket;
    narrowed.lo_mag_lo += 1000ULL;
    const int ver_narrow = dexted_dsp::verify_delay_band_cover_f64(
        sos_f64.data(), 2u, &ripple_pass, &narrowed, prod.cover.data(), prod.cover.size(), 2000000u
    );
    require(ver_narrow == 0, "inwardly narrowed cosine bracket must be rejected");

    // Anti-tamper 2: Dropping a leaf (or corrupting depth if single leaf) breaks cover completeness.
    if (prod.cover.size() > 1u) {
        const int ver_dropped = dexted_dsp::verify_delay_band_cover_f64(
            sos_f64.data(), 2u, &ripple_pass, &prod.bracket,
            prod.cover.data(), prod.cover.size() - 1u, 2000000u
        );
        require(ver_dropped == 0, "dropped leaf must be rejected");
    }
    std::vector<dexted_dsp_dyadic_leaf> bad_leaves = prod.cover;
    bad_leaves[0].depth += 1u;
    const int ver_bad_depth = dexted_dsp::verify_delay_band_cover_f64(
        sos_f64.data(), 2u, &ripple_pass, &prod.bracket,
        bad_leaves.data(), bad_leaves.size(), 2000000u
    );
    require(ver_bad_depth == 0, "corrupted leaf depth must be rejected");

    // float32 producer + independent consumer parity!
    std::array<float, 10> sos_f32{};
    for (std::size_t i = 0u; i < 10u; ++i) sos_f32[i] = static_cast<float>(sos_f64[i]);
    const auto prod32 = dexted_dsp::phase_delay_detail::produce_delay_band(
        sos_f32.data(), 2u, &ripple_pass, 48u, 40000u, true
    );
    require(prod32.status == 1, "float32 2-section cascade should certify");
    const int ver32 = dexted_dsp::verify_delay_band_cover_f32(
        sos_f32.data(), 2u, &ripple_pass, &prod32.bracket, prod32.cover.data(), prod32.cover.size(), 2000000u
    );
    require(ver32 == 1, "independent float32 consumer must verify cover");

    // Unstable denominator must reject (0).
    const std::array<double, 5> unstable = {1.0, 0.0, 0.0, -1.5, 1.0};
    require(dexted_dsp::certify_delay_band_f64(unstable.data(), 1u, &ripple_pass) == 0,
            "unstable denominator must reject");

    // Invalid specs must return -1.
    const dexted_dsp_delay_band_spec above_nyq{0.0, 25000.0, 48000.0, 0.0, 10.0, 0.0, 0u, 1u, 0u};
    require(dexted_dsp::certify_delay_band_f64(sos_f64.data(), 2u, &above_nyq) == -1, "above Nyquist -> -1");
    const dexted_dsp_delay_band_spec bad_bounds{0.0, 1000.0, 48000.0, 5.0, 5.0, 0.0, 1u, 1u, 0u};
    require(dexted_dsp::certify_delay_band_f64(sos_f64.data(), 2u, &bad_bounds) == -1, "min >= max -> -1");
    const dexted_dsp_delay_band_spec zero_rip{0.0, 1000.0, 48000.0, 0.0, 0.0, 0.0, 0u, 0u, 1u};
    require(dexted_dsp::certify_delay_band_f64(sos_f64.data(), 2u, &zero_rip) == -1, "ripple <= 0 -> -1");
    const dexted_dsp_delay_band_spec no_flags{0.0, 1000.0, 48000.0, 0.0, 10.0, 1.0, 0u, 0u, 0u};
    require(dexted_dsp::certify_delay_band_f64(sos_f64.data(), 2u, &no_flags) == -1, "all flags 0 -> -1");
}

void test_cos_to_hz_enclosure_and_biquad_peak_hz() {
    constexpr double fs = 48000.0;
    constexpr double kPi = 3.141592653589793238462643383279502884;
    dexted_dsp_hz_enclosure enc{};

    // Exact special points: DC (c = 1), Nyquist/2 (c = 0), Nyquist (c = -1).
    require(dexted_dsp::cos_to_hz_enclosure(1.0, 1.0, fs, &enc) == 1, "DC cos_to_hz");
    require(enc.status == 1 && enc.low_hz == 0.0 && enc.high_hz == 0.0, "DC must be exact 0.0 Hz");

    require(dexted_dsp::cos_to_hz_enclosure(0.0, 0.0, fs, &enc) == 1, "Nyquist/2 cos_to_hz");
    require(enc.status == 1 && enc.low_hz == 12000.0 && enc.high_hz == 12000.0, "Nyquist/2 must be exact 12000.0 Hz");

    require(dexted_dsp::cos_to_hz_enclosure(-1.0, -1.0, fs, &enc) == 1, "Nyquist cos_to_hz");
    require(enc.status == 1 && enc.low_hz == 24000.0 && enc.high_hz == 24000.0, "Nyquist must be exact 24000.0 Hz");

    // Exact rational angles: cos(pi/3) = 0.5 -> 8000 Hz, cos(2*pi/3) = -0.5 -> 16000 Hz.
    require(dexted_dsp::cos_to_hz_enclosure(0.5, 0.5, fs, &enc) == 1, "cos=0.5");
    require(enc.low_hz <= 8000.0 && 8000.0 <= enc.high_hz, "cos=0.5 must enclose 8000.0 Hz");
    require((enc.high_hz - enc.low_hz) < 1e-10, "cos=0.5 enclosure must be ultra-tight");

    require(dexted_dsp::cos_to_hz_enclosure(-0.5, -0.5, fs, &enc) == 1, "cos=-0.5");
    require(enc.low_hz <= 16000.0 && 16000.0 <= enc.high_hz, "cos=-0.5 must enclose 16000.0 Hz");
    require((enc.high_hz - enc.low_hz) < 1e-10, "cos=-0.5 enclosure must be ultra-tight");

    // Interval [0.25, 0.75] -> true [acos(0.75)/pi * 24000, acos(0.25)/pi * 24000].
    require(dexted_dsp::cos_to_hz_enclosure(0.25, 0.75, fs, &enc) == 1, "interval [0.25, 0.75]");
    const double true_lo = std::acos(0.75) * (fs / (2.0 * kPi));
    const double true_hi = std::acos(0.25) * (fs / (2.0 * kPi));
    require(enc.low_hz <= true_lo && true_hi <= enc.high_hz, "interval enclosure must be outward");
    require((true_lo - enc.low_hz) < 1e-10 && (enc.high_hz - true_hi) < 1e-10, "interval enclosure must be tight");

    // Near-DC and near-Nyquist stress cases (where naive acos loses precision).
    const double near_dc = 1.0 - 1e-12;
    require(dexted_dsp::cos_to_hz_enclosure(near_dc, near_dc, fs, &enc) == 1, "near-DC cos");
    const double approx_near_dc = std::sqrt(2.0e-12) * (fs / (2.0 * kPi));
    require(enc.low_hz > 0.0 && enc.low_hz <= enc.high_hz, "near-DC bounds ordered and positive");
    require(std::abs(enc.low_hz - approx_near_dc) < 1e-5 && (enc.high_hz - enc.low_hz) < 1e-9,
            "near-DC enclosure accurate and tight");

    const double near_nyq = -1.0 + 1e-12;
    require(dexted_dsp::cos_to_hz_enclosure(near_nyq, near_nyq, fs, &enc) == 1, "near-Nyquist cos");
    const double approx_near_nyq = 24000.0 - std::sqrt(2.0e-12) * (fs / (2.0 * kPi));
    require(enc.low_hz <= enc.high_hz && enc.high_hz < 24000.0, "near-Nyquist bounds ordered and < Nyquist");
    require(std::abs(enc.low_hz - approx_near_nyq) < 1e-5 && (enc.high_hz - enc.low_hz) < 1e-9,
            "near-Nyquist enclosure accurate and tight");

    // Invalid inputs for cos_to_hz_enclosure.
    require(dexted_dsp::cos_to_hz_enclosure(0.5, 0.25, fs, &enc) == -1, "cos_lo > cos_hi -> -1");
    require(dexted_dsp::cos_to_hz_enclosure(-1.1, 0.0, fs, &enc) == -1, "cos_lo < -1 -> -1");
    require(dexted_dsp::cos_to_hz_enclosure(0.0, 0.5, 0.0, &enc) == -1, "fs == 0 -> -1");
    require(dexted_dsp::cos_to_hz_enclosure(std::numeric_limits<double>::quiet_NaN(), 0.5, fs, &enc) == -1, "NaN -> -1");

    // biquad_peak_hz_f64: symmetric resonator with poles at r = 0.8, angle = pi/3 (8000 Hz)
    // A(z) = 1 - 2*0.8*cos(pi/3) z^-1 + 0.64 z^-2 = 1 - 0.8 z^-1 + 0.64 z^-2.
    // For H(z) = 1 / A(z), |A(e^jw)|^2 is minimized at c* = -a1*(1+a2)/(4*a2) = 0.8*1.64 / 2.56 = 0.5125.
    const std::array<double, 5> resonator = {1.0, 0.0, 0.0, -0.8, 0.64};
    require(dexted_dsp::biquad_peak_hz_f64(resonator.data(), fs, 32u, &enc) == 1, "biquad_peak_hz_f64 resonator");
    const double expected_peak_hz = std::acos(0.5125) * (fs / (2.0 * kPi));
    require(enc.low_hz <= expected_peak_hz && expected_peak_hz <= enc.high_hz,
            "resonator peak Hz must lie inside certified enclosure");
    require((enc.high_hz - enc.low_hz) < 1e-4, "resonator peak Hz enclosure must be tight");

    // Pure allpass (flat magnitude): peak hull covers [0, fs/2].
    const std::array<double, 5> allpass = {0.5, 0.0, 1.0, 0.0, 0.5};
    require(dexted_dsp::biquad_peak_hz_f64(allpass.data(), fs, 24u, &enc) == 1, "allpass peak Hz");
    require(enc.low_hz == 0.0 && enc.high_hz == 24000.0, "flat allpass peak Hz spans [0, Nyquist]");

    // float32 resonator peak Hz.
    const std::array<float, 5> res_f32 = {1.0f, 0.0f, 0.0f, -0.8f, 0.64f};
    require(dexted_dsp::biquad_peak_hz_f32(res_f32.data(), fs, 28u, &enc) == 1, "biquad_peak_hz_f32");
    require(enc.low_hz > 7000.0 && enc.high_hz < 9000.0 && enc.low_hz <= enc.high_hz,
            "float32 resonator peak Hz in expected range");

    // Unstable biquad returns status 0.
    const std::array<double, 5> bad_biq = {1.0, 0.0, 0.0, 0.0, 1.0};
    require(dexted_dsp::biquad_peak_hz_f64(bad_biq.data(), fs, 24u, &enc) == 0 && enc.status == 0,
            "unstable biquad_peak_hz must return 0");
}

} // namespace

int main() {
    test_linear_phase_fir_and_nyquist_zero();
    test_negative_group_delay();
    test_multisection_ripple_and_antitamper();
    test_cos_to_hz_enclosure_and_biquad_peak_hz();
    std::cout << "ALL PHASE_DELAY & HZ_ENCLOSURE TESTS PASSED\n";
    return 0;
}
