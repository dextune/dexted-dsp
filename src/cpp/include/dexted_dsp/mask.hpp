// SPDX-License-Identifier: MIT
// Exact 1..64-section frequency-band mask producer, independent rational consumer,
// and exact strict/weak minimum-phase predicate in zero-dependency C++20.
#pragma once

#include "dexted_dsp/c_api.h"
#include "dexted_dsp/bigint.hpp"
#include "dexted_dsp/biquad.hpp"
#include "dexted_dsp/partitioned.hpp"
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <utility>
#include <vector>

#if defined(__FAST_MATH__) || (defined(_M_FP_FAST) && _M_FP_FAST)
#error "Dexted DSP exact verifiers must not be built with fast-math"
#endif

namespace dexted_dsp {

namespace mask_detail {

inline BigInt ceil_div_nonneg(const BigInt& num, const BigInt& den) {
    if (num.is_zero()) return BigInt(0);
    return (num + den - BigInt(1)) / den;
}

inline BigInt floor_shift_signed(const BigInt& val, unsigned shift) {
    if (val.is_zero() || shift == 0u) return val;
    if (!val.is_negative()) return val >> shift;
    const BigInt mag = -val;
    const BigInt mask = (BigInt(1) << shift) - BigInt(1);
    BigInt q = mag >> shift;
    if (!(mag & mask).is_zero()) q += BigInt(1);
    return -q;
}

inline BigInt ceil_shift_signed(const BigInt& val, unsigned shift) {
    return -floor_shift_signed(-val, shift);
}

inline void double_to_nonneg_rational(double val, BigInt& num_out, BigInt& den_out) {
    const Dyadic d = detail::decode_ieee(val);
    if (d.mant == 0) {
        num_out = BigInt(0);
        den_out = BigInt(1);
        return;
    }
    const std::uint64_t mag = static_cast<std::uint64_t>(d.mant);
    num_out = BigInt(mag);
    den_out = BigInt(1);
    if (d.exp >= 0) {
        num_out <<= static_cast<unsigned>(d.exp);
    } else {
        den_out <<= static_cast<unsigned>(-d.exp);
    }
}

// Return outward Q64 bounds [q_lo, q_hi] with q_lo / 2^64 <= cos(pi * r_num / r_den) <= q_hi / 2^64
// for 0 <= r_num <= r_den, r_den > 0.
inline void cos_pi_ratio_q64(const BigInt& r_num, const BigInt& r_den, BigInt& q_lo, BigInt& q_hi) {
    const BigInt one_q64 = BigInt(1) << 64u;
    if (r_num.is_zero()) {
        q_lo = one_q64;
        q_hi = one_q64;
        return;
    }
    if (r_num == r_den) {
        q_lo = -one_q64;
        q_hi = -one_q64;
        return;
    }
    const BigInt twice_num = r_num << 1u;
    if (twice_num == r_den) {
        q_lo = BigInt(0);
        q_hi = BigInt(0);
        return;
    }
    if (twice_num > r_den) {
        BigInt s_lo, s_hi;
        cos_pi_ratio_q64(r_den - r_num, r_den, s_lo, s_hi);
        q_lo = -s_hi;
        q_hi = -s_lo;
        return;
    }

    // 0 < r < 1/2. Certified 128-bit dyadic bracket on pi:
    // pi * 2^128 = 0x3.243f6a8885a308d313198a2e03707344a409...
    const BigInt pi_128_lo =
        (BigInt(0x3ULL) << 128u) +
        (BigInt(0x243f6a8885a308d3ULL) << 64u) +
        BigInt(0x13198a2e03707344ULL);
    const BigInt pi_128_hi = pi_128_lo + BigInt(1);
    const BigInt scale_128 = BigInt(1) << 128u;

    const BigInt x_lo = (pi_128_lo * r_num) / r_den;
    const BigInt x_hi = ceil_div_nonneg(pi_128_hi * r_num, r_den);

    // Lower bound at x_hi using odd degree M=15
    BigInt acc_lo = scale_128;
    BigInt t_lo = scale_128;
    BigInt t_hi = scale_128;
    const BigInt x_hi_sq = x_hi * x_hi;
    for (unsigned m = 1u; m <= 15u; ++m) {
        const BigInt denom = BigInt(static_cast<std::uint64_t>((2u * m - 1u) * (2u * m))) << 256u;
        t_lo = (t_lo * x_hi_sq) / denom;
        t_hi = ceil_div_nonneg(t_hi * x_hi_sq, denom);
        if ((m & 1u) != 0u) acc_lo -= t_hi;
        else acc_lo += t_lo;
    }

    // Upper bound at x_lo using even degree M=16
    BigInt acc_hi = scale_128;
    t_lo = scale_128;
    t_hi = scale_128;
    const BigInt x_lo_sq = x_lo * x_lo;
    for (unsigned m = 1u; m <= 16u; ++m) {
        const BigInt denom = BigInt(static_cast<std::uint64_t>((2u * m - 1u) * (2u * m))) << 256u;
        t_lo = (t_lo * x_lo_sq) / denom;
        t_hi = ceil_div_nonneg(t_hi * x_lo_sq, denom);
        if ((m & 1u) != 0u) acc_hi -= t_lo;
        else acc_hi += t_hi;
    }

    q_lo = floor_shift_signed(acc_lo, 64u);
    if (q_lo < -one_q64) q_lo = -one_q64;
    q_hi = ceil_shift_signed(acc_hi, 64u);
    if (q_hi > one_q64) q_hi = one_q64;
}

inline bool encode_cosine_q64(const BigInt& lo_q64, const BigInt& hi_q64, dexted_dsp_cosine_q64& out) {
    const BigInt limit = BigInt(1) << 64u;
    if (lo_q64 < -limit || hi_q64 > limit || lo_q64 > hi_q64) return false;
    auto pack_one = [](const BigInt& v, std::int32_t& s_out, std::uint64_t& m_hi, std::uint64_t& m_lo) {
        if (v.is_zero()) {
            s_out = 0;
            m_hi = 0ULL;
            m_lo = 0ULL;
            return;
        }
        s_out = v.is_negative() ? -1 : 1;
        const BigInt mag = abs(v);
        m_lo = static_cast<std::uint64_t>(mag);
        m_hi = static_cast<std::uint64_t>(mag >> 64u);
    };
    pack_one(lo_q64, out.lo_sign, out.lo_mag_hi, out.lo_mag_lo);
    pack_one(hi_q64, out.hi_sign, out.hi_mag_hi, out.hi_mag_lo);
    return true;
}

inline bool validate_and_enclose_band(
    const dexted_dsp_mask_band_spec& spec,
    BigInt& out_lo_q64,
    BigInt& out_hi_q64,
    bool& has_inward,
    BigInt& in_lo_q64,
    BigInt& in_hi_q64,
    bool& has_min,
    BigInt& p_min2,
    BigInt& q_min2,
    bool& has_max,
    BigInt& p_max2,
    BigInt& q_max2
) {
    if (!detail::finite_bits(spec.low_hz) || !detail::finite_bits(spec.high_hz) ||
        !detail::finite_bits(spec.sample_rate_hz)) {
        return false;
    }
    if (spec.low_hz < 0.0 || spec.high_hz < spec.low_hz || spec.sample_rate_hz <= 0.0) {
        return false;
    }
    if ((spec.has_min_gain != 0u && spec.has_min_gain != 1u) ||
        (spec.has_max_gain != 0u && spec.has_max_gain != 1u) ||
        (spec.has_min_gain == 0u && spec.has_max_gain == 0u)) {
        return false;
    }

    has_min = (spec.has_min_gain == 1u);
    has_max = (spec.has_max_gain == 1u);
    BigInt p_min(0), q_min(1), p_max(0), q_max(1);
    if (has_min) {
        if (!detail::finite_bits(spec.min_gain) || spec.min_gain < 0.0) return false;
        double_to_nonneg_rational(spec.min_gain, p_min, q_min);
        p_min2 = p_min * p_min;
        q_min2 = q_min * q_min;
    }
    if (has_max) {
        if (!detail::valid_gamma(spec.max_gain)) return false;
        double_to_nonneg_rational(spec.max_gain, p_max, q_max);
        p_max2 = p_max * p_max;
        q_max2 = q_max * q_max;
    }
    if (has_min && has_max && (p_min * q_max >= p_max * q_min)) {
        return false;
    }

    BigInt f_lo_n, f_lo_d, f_hi_n, f_hi_d, fs_n, fs_d;
    double_to_nonneg_rational(spec.low_hz, f_lo_n, f_lo_d);
    double_to_nonneg_rational(spec.high_hz, f_hi_n, f_hi_d);
    double_to_nonneg_rational(spec.sample_rate_hz, fs_n, fs_d);

    // r_lo = 2 * f_lo / fs, r_hi = 2 * f_hi / fs
    const BigInt r_lo_num = (f_lo_n << 1u) * fs_d;
    const BigInt r_lo_den = f_lo_d * fs_n;
    const BigInt r_hi_num = (f_hi_n << 1u) * fs_d;
    const BigInt r_hi_den = f_hi_d * fs_n;
    if (r_hi_num > r_hi_den) return false; // exceeds Nyquist

    BigInt hi_cos_lo, hi_cos_hi, lo_cos_lo, lo_cos_hi;
    cos_pi_ratio_q64(r_hi_num, r_hi_den, hi_cos_lo, hi_cos_hi);
    cos_pi_ratio_q64(r_lo_num, r_lo_den, lo_cos_lo, lo_cos_hi);

    out_lo_q64 = hi_cos_lo;
    out_hi_q64 = lo_cos_hi;
    in_lo_q64 = hi_cos_hi;
    in_hi_q64 = lo_cos_lo;
    has_inward = (in_lo_q64 <= in_hi_q64);
    return true;
}

inline bool point_violates_mask(
    const std::vector<partitioned_detail::SectionQuad>& quads,
    const BigInt& u,
    const BigInt& w,
    bool has_min,
    const BigInt& p_min2,
    const BigInt& q_min2,
    bool has_max,
    const BigInt& p_max2,
    const BigInt& q_max2
) {
    const BigInt w2 = w * w;
    const BigInt uw = u * w;
    const BigInt u2 = u * u;
    BigInt prod_n(1);
    BigInt prod_d(1);
    for (const auto& q : quads) {
        prod_n *= (q.n0 * w2 + q.n1 * uw + q.n2 * u2);
        prod_d *= (q.d0 * w2 + q.d1 * uw + q.d2 * u2);
    }
    if (has_max && q_max2 * prod_n >= p_max2 * prod_d) return true;
    if (has_min && q_min2 * prod_n <= p_min2 * prod_d) return true;
    return false;
}

struct MaskBandResult {
    int status = -1;
    bool denominator_stable = false;
    std::uint32_t nodes = 0u;
    std::uint32_t max_depth = 0u;
    dexted_dsp_cosine_q64 bracket{};
    std::vector<dexted_dsp_dyadic_leaf> cover;
};

template <class Float>
inline MaskBandResult produce_mask_band(
    const Float* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec_ptr,
    unsigned max_depth,
    std::size_t max_nodes,
    bool record_cover
) {
    MaskBandResult res;
    if (!rows || !spec_ptr || count == 0u || count > partitioned_detail::kMaxPartitionedSections) {
        res.status = -1;
        return res;
    }
    if (max_depth > partitioned_detail::kMaxDepth || max_nodes == 0u || max_nodes > 200000u) {
        res.status = -1;
        return res;
    }
    for (std::size_t i = 0u; i < count * 5u; ++i) {
        if (!detail::finite_bits(rows[i])) {
            res.status = -1;
            return res;
        }
    }

    BigInt c_lo_q64, c_hi_q64, in_lo_q64, in_hi_q64;
    BigInt p_min2, q_min2, p_max2, q_max2;
    bool has_inward = false, has_min = false, has_max = false;
    if (!validate_and_enclose_band(
            *spec_ptr, c_lo_q64, c_hi_q64, has_inward, in_lo_q64, in_hi_q64,
            has_min, p_min2, q_min2, has_max, p_max2, q_max2)) {
        res.status = -1;
        return res;
    }
    if (!encode_cosine_q64(c_lo_q64, c_hi_q64, res.bracket)) {
        res.status = -1;
        return res;
    }

    std::vector<partitioned_detail::SectionQuad> quads(count);
    for (std::size_t i = 0u; i < count; ++i) {
        if (!partitioned_detail::build_section_quad(rows + 5u * i, quads[i])) {
            res.status = 0;
            res.denominator_stable = false;
            return res;
        }
    }
    res.denominator_stable = true;

    const BigInt den_q64 = BigInt(1) << 64u;
    if (c_lo_q64 == c_hi_q64) {
        res.nodes = 1u;
        res.max_depth = 0u;
        if (point_violates_mask(quads, c_lo_q64, den_q64, has_min, p_min2, q_min2, has_max, p_max2, q_max2)) {
            res.status = 0;
            return res;
        }
        res.status = 1;
        if (record_cover) res.cover.push_back({0ULL, 0ULL, 0u, 0u});
        return res;
    }

    if (has_inward) {
        if (point_violates_mask(quads, in_lo_q64, den_q64, has_min, p_min2, q_min2, has_max, p_max2, q_max2) ||
            point_violates_mask(quads, in_hi_q64, den_q64, has_min, p_min2, q_min2, has_max, p_max2, q_max2)) {
            res.status = 0;
            res.nodes = 1u;
            res.max_depth = 0u;
            return res;
        }
    }

    const BigInt delta = c_hi_q64 - c_lo_q64;
    struct Node {
        BigInt index;
        unsigned depth;
    };
    std::vector<Node> stack;
    stack.push_back({BigInt(0), 0u});
    std::size_t nodes = 0u;
    unsigned seen_depth = 0u;
    bool incomplete = false;

    while (!stack.empty()) {
        if (nodes >= max_nodes) {
            incomplete = true;
            break;
        }
        Node cur = std::move(stack.back());
        stack.pop_back();
        ++nodes;
        if (cur.depth > seen_depth) seen_depth = cur.depth;

        const BigInt w = den_q64 << cur.depth;
        const BigInt u0 = (c_lo_q64 << cur.depth) + cur.index * delta;
        const BigInt u1 = u0 + delta;
        const BigInt m_sum = u0 + u1;

        const BigInt w2 = w * w;
        const BigInt two_w2 = w2 << 1u;
        const BigInt u0_w = u0 * w;
        const BigInt u1_w = u1 * w;
        const BigInt m_w = m_sum * w;
        const BigInt u0_2 = u0 * u0;
        const BigInt u1_2 = u1 * u1;
        const BigInt two_u0_u1 = (u0 * u1) << 1u;

        BigInt prod_un(1), prod_ld(1), prod_ln(1), prod_ud(1);
        bool upper_ok = true;
        bool lower_ok = true;

        for (const auto& q : quads) {
            const BigInt bd0 = (q.d0 * w2 + q.d1 * u0_w + q.d2 * u0_2) << 1u;
            const BigInt bd1 = q.d0 * two_w2 + q.d1 * m_w + q.d2 * two_u0_u1;
            const BigInt bd2 = (q.d0 * w2 + q.d1 * u1_w + q.d2 * u1_2) << 1u;
            BigInt low_d = bd0 < bd1 ? bd0 : bd1;
            if (bd2 < low_d) low_d = bd2;
            BigInt high_d = bd0 > bd1 ? bd0 : bd1;
            if (bd2 > high_d) high_d = bd2;

            const BigInt bn0 = (q.n0 * w2 + q.n1 * u0_w + q.n2 * u0_2) << 1u;
            const BigInt bn1 = q.n0 * two_w2 + q.n1 * m_w + q.n2 * two_u0_u1;
            const BigInt bn2 = (q.n0 * w2 + q.n1 * u1_w + q.n2 * u1_2) << 1u;

            if (has_max) {
                if (low_d <= 0) {
                    upper_ok = false;
                } else {
                    BigInt high_n(0);
                    if (bn0 > high_n) high_n = bn0;
                    if (bn1 > high_n) high_n = bn1;
                    if (bn2 > high_n) high_n = bn2;
                    prod_un *= high_n;
                    prod_ld *= low_d;
                }
            }
            if (has_min) {
                BigInt low_n = bn0 < bn1 ? bn0 : bn1;
                if (bn2 < low_n) low_n = bn2;
                if (high_d <= 0 || low_n <= 0) {
                    lower_ok = false;
                } else {
                    prod_ln *= low_n;
                    prod_ud *= high_d;
                }
            }
        }

        bool leaf_ok = true;
        if (has_max && (!upper_ok || q_max2 * prod_un >= p_max2 * prod_ld)) leaf_ok = false;
        if (leaf_ok && has_min && (!lower_ok || q_min2 * prod_ln <= p_min2 * prod_ud)) leaf_ok = false;

        if (leaf_ok) {
            if (record_cover) {
                const auto lo = static_cast<std::uint64_t>(cur.index);
                const auto hi = static_cast<std::uint64_t>(cur.index >> 64u);
                res.cover.push_back({hi, lo, static_cast<std::uint32_t>(cur.depth), 0u});
            }
            continue;
        }

        if (cur.depth >= max_depth) {
            incomplete = true;
            continue;
        }

        // Midpoint c_mid = m_sum / (2 * w); compare against inward Q64 bracket:
        // in_lo_q64 / 2^64 <= m_sum / (2 * 2^(64 + depth)) <=> (in_lo_q64 << (depth + 1)) <= m_sum
        if (has_inward) {
            const unsigned shift_mid = cur.depth + 1u;
            if ((in_lo_q64 << shift_mid) <= m_sum && m_sum <= (in_hi_q64 << shift_mid)) {
                if (point_violates_mask(quads, m_sum, w << 1u, has_min, p_min2, q_min2, has_max, p_max2, q_max2)) {
                    res.status = 0;
                    res.nodes = static_cast<std::uint32_t>(nodes);
                    res.max_depth = static_cast<std::uint32_t>(cur.depth + 1u);
                    res.cover.clear();
                    return res;
                }
            }
        }

        if (nodes + stack.size() + 2u > max_nodes) {
            incomplete = true;
            break;
        }
        const BigInt left_idx = cur.index << 1u;
        stack.push_back({left_idx + BigInt(1), cur.depth + 1u});
        stack.push_back({left_idx, cur.depth + 1u});
    }

    res.nodes = static_cast<std::uint32_t>(nodes);
    res.max_depth = static_cast<std::uint32_t>(seen_depth);
    if (incomplete || (record_cover && res.cover.size() > DEXTED_DSP_PROOF_MAX_LEAVES)) {
        res.status = -3;
        res.cover.clear();
        return res;
    }
    res.status = 1;
    return res;
}

template <class Float>
inline int check_minimum_phase_impl(const Float* rows, std::size_t count, int strict_mode) {
    if (!rows || count == 0u || count > partitioned_detail::kMaxPartitionedSections) return -1;
    if (strict_mode != 0 && strict_mode != 1) return -1;
    for (std::size_t i = 0u; i < count * 5u; ++i) {
        if (!detail::finite_bits(rows[i])) return -1;
    }

    for (std::size_t idx = 0u; idx < count; ++idx) {
        const Float* v = rows + 5u * idx;
        if (detail::abs_at_least_one(v[4])) return 0;
        std::array<Dyadic, 5> row{};
        int scale_exp = 0;
        for (unsigned j = 0u; j < 5u; ++j) {
            row[j] = detail::decode_ieee(v[j]);
            scale_exp = std::max(scale_exp, -row[j].exp);
        }
        const BigInt s = BigInt(1) << static_cast<unsigned>(scale_exp);
        std::array<BigInt, 5> w{};
        for (unsigned j = 0u; j < 5u; ++j) {
            w[j] = detail::scaled_integer<BigInt>(row[j], scale_exp);
        }
        const BigInt a2_abs = abs(w[4]);
        if (a2_abs >= s || (s + w[3] + w[4]) <= 0 || (s - w[3] + w[4]) <= 0) {
            return 0;
        }
        const BigInt& b0 = w[0];
        const BigInt& b1 = w[1];
        const BigInt& b2 = w[2];
        if (b0.is_zero()) return 0;
        const BigInt abs_b0 = abs(b0);
        const BigInt abs_b2 = abs(b2);
        const BigInt p_plus = b0.is_negative() ? -(b0 + b1 + b2) : (b0 + b1 + b2);
        const BigInt p_minus = b0.is_negative() ? -(b0 - b1 + b2) : (b0 - b1 + b2);
        if (strict_mode == 1) {
            if (!(abs_b2 < abs_b0 && p_plus > 0 && p_minus > 0)) return 0;
        } else {
            if (!(abs_b2 <= abs_b0 && p_plus >= 0 && p_minus >= 0)) return 0;
        }
    }
    return 1;
}

} // namespace mask_detail

namespace mask_verifier_detail {

inline BigInt ceil_div_pos(const BigInt& num, const BigInt& den) {
    if (num.is_zero()) return BigInt(0);
    return (num + den - BigInt(1)) / den;
}

// Independent 192-bit dyadic cosine enclosure:
// returns [lo_192, hi_192] such that lo_192 / 2^192 <= cos(pi * r_num / r_den) <= hi_192 / 2^192
inline void verifier_cos_pi_192(const BigInt& r_num, const BigInt& r_den, BigInt& lo_192, BigInt& hi_192) {
    const BigInt one_192 = BigInt(1) << 192u;
    if (r_num.is_zero()) {
        lo_192 = one_192;
        hi_192 = one_192;
        return;
    }
    if (r_num == r_den) {
        lo_192 = -one_192;
        hi_192 = -one_192;
        return;
    }
    const BigInt twice = r_num << 1u;
    if (twice == r_den) {
        lo_192 = BigInt(0);
        hi_192 = BigInt(0);
        return;
    }
    if (twice > r_den) {
        BigInt s_lo, s_hi;
        verifier_cos_pi_192(r_den - r_num, r_den, s_lo, s_hi);
        lo_192 = -s_hi;
        hi_192 = -s_lo;
        return;
    }

    const BigInt pi_192_lo =
        (BigInt(0x3ULL) << 192u) +
        (BigInt(0x243f6a8885a308d3ULL) << 128u) +
        (BigInt(0x13198a2e03707344ULL) << 64u) +
        BigInt(0xa4093822299f31d0ULL);
    const BigInt pi_192_hi = pi_192_lo + BigInt(1);

    const BigInt x_lo = (pi_192_lo * r_num) / r_den;
    const BigInt x_hi = ceil_div_pos(pi_192_hi * r_num, r_den);

    // Degree 34 / 36 (m=17 odd lower, m=18 even upper)
    BigInt acc_lo = one_192;
    BigInt t_lo = one_192;
    BigInt t_hi = one_192;
    const BigInt x_hi_sq = x_hi * x_hi;
    for (unsigned m = 1u; m <= 17u; ++m) {
        const BigInt denom = BigInt(static_cast<std::uint64_t>((2u * m - 1u) * (2u * m))) << 384u;
        t_lo = (t_lo * x_hi_sq) / denom;
        t_hi = ceil_div_pos(t_hi * x_hi_sq, denom);
        if ((m & 1u) != 0u) acc_lo -= t_hi;
        else acc_lo += t_lo;
    }

    BigInt acc_hi = one_192;
    t_lo = one_192;
    t_hi = one_192;
    const BigInt x_lo_sq = x_lo * x_lo;
    for (unsigned m = 1u; m <= 18u; ++m) {
        const BigInt denom = BigInt(static_cast<std::uint64_t>((2u * m - 1u) * (2u * m))) << 384u;
        t_lo = (t_lo * x_lo_sq) / denom;
        t_hi = ceil_div_pos(t_hi * x_lo_sq, denom);
        if ((m & 1u) != 0u) acc_hi -= t_lo;
        else acc_hi += t_hi;
    }

    lo_192 = acc_lo < -one_192 ? -one_192 : acc_lo;
    hi_192 = acc_hi > one_192 ? one_192 : acc_hi;
}

inline bool decode_nonneg_double(double v, BigInt& num, BigInt& den) {
    std::int64_t m = 0;
    int e = 0;
    if (!partitioned_verifier_detail::decode_exact(v, m, e) || m < 0) return false;
    if (m == 0) {
        num = BigInt(0);
        den = BigInt(1);
        return true;
    }
    num = BigInt(static_cast<std::uint64_t>(m));
    den = BigInt(1);
    if (e >= 0) num <<= static_cast<unsigned>(e);
    else den <<= static_cast<unsigned>(-e);
    return true;
}

inline bool unpack_q64(std::int32_t s, std::uint64_t mag_hi, std::uint64_t mag_lo, BigInt& out) {
    if (s != -1 && s != 0 && s != 1) return false;
    if (s == 0) {
        if (mag_hi != 0ULL || mag_lo != 0ULL) return false;
        out = BigInt(0);
        return true;
    }
    if (mag_hi > 1ULL || (mag_hi == 1ULL && mag_lo != 0ULL)) return false;
    if (mag_hi == 0ULL && mag_lo == 0ULL) return false;
    BigInt mag = (BigInt(mag_hi) << 64u) + BigInt(mag_lo);
    out = (s < 0) ? -mag : mag;
    return true;
}

template <class Float>
inline int verify_mask_cover_impl(
    const Float* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec_ptr,
    const dexted_dsp_cosine_q64* bracket_ptr,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations
) {
    if (!rows || !spec_ptr || !bracket_ptr || !leaves || count == 0u || count > 64u ||
        leaf_count == 0u || leaf_count > DEXTED_DSP_PROOF_MAX_LEAVES ||
        max_operations == 0u || max_operations > 20000000u) {
        return -1;
    }
    const auto& spec = *spec_ptr;
    if ((spec.has_min_gain != 0u && spec.has_min_gain != 1u) ||
        (spec.has_max_gain != 0u && spec.has_max_gain != 1u) ||
        (spec.has_min_gain == 0u && spec.has_max_gain == 0u)) {
        return -1;
    }

    BigInt f_lo_n, f_lo_d, f_hi_n, f_hi_d, fs_n, fs_d;
    if (!decode_nonneg_double(spec.low_hz, f_lo_n, f_lo_d) ||
        !decode_nonneg_double(spec.high_hz, f_hi_n, f_hi_d) ||
        !decode_nonneg_double(spec.sample_rate_hz, fs_n, fs_d) ||
        fs_n.is_zero() || spec.high_hz < spec.low_hz) {
        return -1;
    }
    const BigInt r_lo_num = (f_lo_n << 1u) * fs_d;
    const BigInt r_lo_den = f_lo_d * fs_n;
    const BigInt r_hi_num = (f_hi_n << 1u) * fs_d;
    const BigInt r_hi_den = f_hi_d * fs_n;
    if (r_hi_num > r_hi_den) return -1;

    const bool has_min = (spec.has_min_gain == 1u);
    const bool has_max = (spec.has_max_gain == 1u);
    BigInt p_min(0), q_min(1), p_max(0), q_max(1);
    if (has_min && !decode_nonneg_double(spec.min_gain, p_min, q_min)) return -1;
    if (has_max && (!decode_nonneg_double(spec.max_gain, p_max, q_max) || p_max.is_zero())) return -1;
    if (has_min && has_max && (p_min * q_max >= p_max * q_min)) return -1;
    const BigInt p_min2 = p_min * p_min;
    const BigInt q_min2 = q_min * q_min;
    const BigInt p_max2 = p_max * p_max;
    const BigInt q_max2 = q_max * q_max;

    BigInt cert_lo_q64, cert_hi_q64;
    if (!unpack_q64(bracket_ptr->lo_sign, bracket_ptr->lo_mag_hi, bracket_ptr->lo_mag_lo, cert_lo_q64) ||
        !unpack_q64(bracket_ptr->hi_sign, bracket_ptr->hi_mag_hi, bracket_ptr->hi_mag_lo, cert_hi_q64) ||
        cert_lo_q64 > cert_hi_q64) {
        return 0;
    }

    // Independently check outwardness against 192-bit cosine bounds:
    // cert_lo_q64 / 2^64 <= v_lo_192 / 2^192  and  cert_hi_q64 / 2^64 >= v_hi_192 / 2^192
    BigInt v_lo_192, unused_hi, unused_lo, v_hi_192;
    verifier_cos_pi_192(r_hi_num, r_hi_den, v_lo_192, unused_hi);
    verifier_cos_pi_192(r_lo_num, r_lo_den, unused_lo, v_hi_192);
    if ((cert_lo_q64 << 128u) > v_lo_192 || (cert_hi_q64 << 128u) < v_hi_192) {
        return 0;
    }

    std::vector<partitioned_verifier_detail::VerifierQuad> quads(count);
    for (std::size_t s_idx = 0u; s_idx < count; ++s_idx) {
        std::array<std::int64_t, 5> mants{};
        std::array<int, 5> exps{};
        int scale_shift = 0;
        for (unsigned j = 0u; j < 5u; ++j) {
            if (!partitioned_verifier_detail::decode_exact(rows[5u * s_idx + j], mants[j], exps[j])) return -1;
            scale_shift = std::max(scale_shift, -exps[j]);
        }
        const BigInt s = BigInt(1) << static_cast<unsigned>(scale_shift);
        std::array<BigInt, 5> c{};
        for (unsigned j = 0u; j < 5u; ++j) {
            if (mants[j] == 0) {
                c[j] = BigInt(0);
            } else {
                const std::uint64_t mag = mants[j] < 0
                    ? (static_cast<std::uint64_t>(0) - static_cast<std::uint64_t>(mants[j]))
                    : static_cast<std::uint64_t>(mants[j]);
                BigInt v(mag);
                v <<= static_cast<unsigned>(exps[j] + scale_shift);
                c[j] = mants[j] < 0 ? -v : v;
            }
        }
        const BigInt a2_abs = abs(c[4]);
        if (a2_abs >= s || (s + c[3] + c[4]) <= 0 || (s - c[3] + c[4]) <= 0) {
            return 0;
        }
        const BigInt db = c[0] - c[2];
        const BigInt da = s - c[4];
        quads[s_idx] = {
            db * db + c[1] * c[1],
            BigInt(2) * c[1] * (c[0] + c[2]),
            BigInt(4) * c[0] * c[2],
            da * da + c[3] * c[3],
            BigInt(2) * c[3] * (s + c[4]),
            BigInt(4) * s * c[4]
        };
    }

    const BigInt den_q64 = BigInt(1) << 64u;
    if (cert_lo_q64 == cert_hi_q64) {
        if (leaf_count != 1u || leaves[0].reserved != 0u || leaves[0].depth != 0u ||
            leaves[0].index_hi != 0ULL || leaves[0].index_lo != 0ULL) {
            return 0;
        }
        const BigInt w2 = den_q64 * den_q64;
        const BigInt uw = cert_lo_q64 * den_q64;
        const BigInt u2 = cert_lo_q64 * cert_lo_q64;
        BigInt pn(1), pd(1);
        for (const auto& q : quads) {
            const BigInt dv = q.d0 * w2 + q.d1 * uw + q.d2 * u2;
            if (dv <= 0) return 0;
            pn *= (q.n0 * w2 + q.n1 * uw + q.n2 * u2);
            pd *= dv;
        }
        if (has_max && q_max2 * pn >= p_max2 * pd) return 0;
        if (has_min && q_min2 * pn <= p_min2 * pd) return 0;
        return 1;
    }

    struct ParsedLeaf {
        BigInt idx;
        unsigned depth;
    };
    std::vector<ParsedLeaf> parsed;
    parsed.reserve(leaf_count);
    unsigned max_depth = 0u;
    for (std::size_t i = 0u; i < leaf_count; ++i) {
        const auto& lf = leaves[i];
        if (lf.reserved != 0u || lf.depth > 128u) return 0;
        BigInt idx = (BigInt(lf.index_hi) << 64u) + BigInt(lf.index_lo);
        if (idx >= (BigInt(1) << lf.depth)) return 0;
        if (lf.depth > max_depth) max_depth = lf.depth;
        parsed.push_back({std::move(idx), lf.depth});
    }

    struct ScaledInterval {
        BigInt start;
        BigInt end;
    };
    std::vector<ScaledInterval> intervals;
    intervals.reserve(leaf_count);
    for (const auto& pl : parsed) {
        const unsigned shift = max_depth - pl.depth;
        intervals.push_back({pl.idx << shift, (pl.idx + BigInt(1)) << shift});
    }
    std::sort(intervals.begin(), intervals.end(), [](const ScaledInterval& a, const ScaledInterval& b) {
        return a.start < b.start;
    });
    BigInt cursor(0);
    for (const auto& iv : intervals) {
        if (iv.start != cursor) return 0;
        cursor = iv.end;
    }
    if (cursor != (BigInt(1) << max_depth)) return 0;

    const BigInt delta = cert_hi_q64 - cert_lo_q64;
    std::size_t ops = 0u;
    for (const auto& pl : parsed) {
        if (ops + count > max_operations) return -3;
        ops += count;

        const BigInt w = den_q64 << pl.depth;
        const BigInt u0 = (cert_lo_q64 << pl.depth) + pl.idx * delta;
        const BigInt u1 = u0 + delta;
        const BigInt m_sum = u0 + u1;

        const BigInt w2 = w * w;
        const BigInt two_w2 = w2 << 1u;
        const BigInt u0_w = u0 * w;
        const BigInt u1_w = u1 * w;
        const BigInt m_w = m_sum * w;
        const BigInt u0_2 = u0 * u0;
        const BigInt u1_2 = u1 * u1;
        const BigInt two_u0_u1 = (u0 * u1) << 1u;

        BigInt prod_un(1), prod_ld(1), prod_ln(1), prod_ud(1);
        for (const auto& q : quads) {
            const BigInt bd0 = (q.d0 * w2 + q.d1 * u0_w + q.d2 * u0_2) << 1u;
            const BigInt bd1 = q.d0 * two_w2 + q.d1 * m_w + q.d2 * two_u0_u1;
            const BigInt bd2 = (q.d0 * w2 + q.d1 * u1_w + q.d2 * u1_2) << 1u;
            BigInt low_d = bd0 < bd1 ? bd0 : bd1;
            if (bd2 < low_d) low_d = bd2;
            BigInt high_d = bd0 > bd1 ? bd0 : bd1;
            if (bd2 > high_d) high_d = bd2;
            if (low_d <= 0 || high_d <= 0) return 0;

            const BigInt bn0 = (q.n0 * w2 + q.n1 * u0_w + q.n2 * u0_2) << 1u;
            const BigInt bn1 = q.n0 * two_w2 + q.n1 * m_w + q.n2 * two_u0_u1;
            const BigInt bn2 = (q.n0 * w2 + q.n1 * u1_w + q.n2 * u1_2) << 1u;

            if (has_max) {
                BigInt high_n(0);
                if (bn0 > high_n) high_n = bn0;
                if (bn1 > high_n) high_n = bn1;
                if (bn2 > high_n) high_n = bn2;
                prod_un *= high_n;
                prod_ld *= low_d;
            }
            if (has_min) {
                BigInt low_n = bn0 < bn1 ? bn0 : bn1;
                if (bn2 < low_n) low_n = bn2;
                if (low_n <= 0) return 0;
                prod_ln *= low_n;
                prod_ud *= high_d;
            }
        }
        if (has_max && q_max2 * prod_un >= p_max2 * prod_ld) return 0;
        if (has_min && q_min2 * prod_ln <= p_min2 * prod_ud) return 0;
    }

    return 1;
}

} // namespace mask_verifier_detail

inline int certify_mask_band_f32(
    const float* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 40000u
) {
    return mask_detail::produce_mask_band(rows, count, spec, max_depth, max_nodes, false).status;
}

inline int certify_mask_band_f64(
    const double* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 40000u
) {
    return mask_detail::produce_mask_band(rows, count, spec, max_depth, max_nodes, false).status;
}

inline int verify_mask_band_cover_f32(
    const float* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec,
    const dexted_dsp_cosine_q64* bracket,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return mask_verifier_detail::verify_mask_cover_impl(
        rows, count, spec, bracket, leaves, leaf_count, max_operations
    );
}

inline int verify_mask_band_cover_f64(
    const double* rows,
    std::size_t count,
    const dexted_dsp_mask_band_spec* spec,
    const dexted_dsp_cosine_q64* bracket,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return mask_verifier_detail::verify_mask_cover_impl(
        rows, count, spec, bracket, leaves, leaf_count, max_operations
    );
}

inline int check_minimum_phase_f32(const float* rows, std::size_t count, int strict_mode = 1) {
    return mask_detail::check_minimum_phase_impl(rows, count, strict_mode);
}

inline int check_minimum_phase_f64(const double* rows, std::size_t count, int strict_mode = 1) {
    return mask_detail::check_minimum_phase_impl(rows, count, strict_mode);
}

} // namespace dexted_dsp
