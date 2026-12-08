// SPDX-License-Identifier: MIT
// Exact 1..64-section additive affine-over-quadratic group-delay producer,
// independent rational cover verifier, and certified outward cosine-to-Hz
// enclosure in zero-dependency standard C++20.
#pragma once

#include "dexted_dsp/mask.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

#if defined(__FAST_MATH__) || (defined(_M_FP_FAST) && _M_FP_FAST)
#error "Dexted DSP exact verifiers must not be built with fast-math"
#endif

#ifndef DEXTED_DSP_PHASE_DELAY_TYPES
#define DEXTED_DSP_PHASE_DELAY_TYPES
typedef struct dexted_dsp_delay_band_spec {
    double low_hz;
    double high_hz;
    double sample_rate_hz;
    double min_delay_samples;
    double max_delay_samples;
    double max_ripple_samples;
    uint32_t has_min_delay;
    uint32_t has_max_delay;
    uint32_t has_max_ripple;
} dexted_dsp_delay_band_spec;

typedef struct dexted_dsp_hz_enclosure {
    double low_hz;
    double high_hz;
    int32_t status;
} dexted_dsp_hz_enclosure;
#endif

namespace dexted_dsp {

namespace phase_delay_detail {

constexpr unsigned kDelayDyadicShift = 96u;

// Exact floor(num / den) for arbitrary signed num and strictly positive den.
inline BigInt floor_div_pos(const BigInt& num, const BigInt& den) {
    auto [q, r] = divmod(num, den);
    if (r.is_negative()) {
        q -= BigInt(1);
    }
    return q;
}

// Exact ceil(num / den) for arbitrary signed num and strictly positive den.
inline BigInt ceil_div_pos(const BigInt& num, const BigInt& den) {
    auto [q, r] = divmod(num, den);
    if (!r.is_zero() && !r.is_negative()) {
        q += BigInt(1);
    }
    return q;
}

inline void double_to_signed_rational(double val, BigInt& num_out, BigInt& den_out) {
    const Dyadic d = detail::decode_ieee(val);
    if (d.mant == 0) {
        num_out = BigInt(0);
        den_out = BigInt(1);
        return;
    }
    const std::uint64_t mag = d.mant < 0
        ? (static_cast<std::uint64_t>(0) - static_cast<std::uint64_t>(d.mant))
        : static_cast<std::uint64_t>(d.mant);
    num_out = BigInt(mag);
    den_out = BigInt(1);
    if (d.exp >= 0) {
        num_out <<= static_cast<unsigned>(d.exp);
    } else {
        den_out <<= static_cast<unsigned>(-d.exp);
    }
    if (d.mant < 0) {
        num_out = -num_out;
    }
}

inline bool validate_and_enclose_delay_band(
    const dexted_dsp_delay_band_spec& spec,
    BigInt& out_lo_q64,
    BigInt& out_hi_q64,
    bool& has_inward,
    BigInt& in_lo_q64,
    BigInt& in_hi_q64,
    bool& has_min,
    BigInt& p_min,
    BigInt& q_min,
    bool& has_max,
    BigInt& p_max,
    BigInt& q_max,
    bool& has_ripple,
    BigInt& p_rip,
    BigInt& q_rip
) {
    if (!detail::finite_bits(spec.low_hz) || !detail::finite_bits(spec.high_hz) ||
        !detail::finite_bits(spec.sample_rate_hz)) {
        return false;
    }
    if (spec.low_hz < 0.0 || spec.high_hz < spec.low_hz || spec.sample_rate_hz <= 0.0) {
        return false;
    }
    if ((spec.has_min_delay != 0u && spec.has_min_delay != 1u) ||
        (spec.has_max_delay != 0u && spec.has_max_delay != 1u) ||
        (spec.has_max_ripple != 0u && spec.has_max_ripple != 1u) ||
        (spec.has_min_delay == 0u && spec.has_max_delay == 0u && spec.has_max_ripple == 0u)) {
        return false;
    }

    has_min = (spec.has_min_delay == 1u);
    has_max = (spec.has_max_delay == 1u);
    has_ripple = (spec.has_max_ripple == 1u);
    p_min = BigInt(0);
    q_min = BigInt(1);
    p_max = BigInt(0);
    q_max = BigInt(1);
    p_rip = BigInt(0);
    q_rip = BigInt(1);

    if (has_min) {
        if (!detail::finite_bits(spec.min_delay_samples)) return false;
        double_to_signed_rational(spec.min_delay_samples, p_min, q_min);
    }
    if (has_max) {
        if (!detail::finite_bits(spec.max_delay_samples)) return false;
        double_to_signed_rational(spec.max_delay_samples, p_max, q_max);
    }
    if (has_min && has_max && (p_min * q_max >= p_max * q_min)) {
        return false;
    }
    if (has_ripple) {
        if (!detail::valid_gamma(spec.max_ripple_samples)) return false;
        mask_detail::double_to_nonneg_rational(spec.max_ripple_samples, p_rip, q_rip);
    }

    BigInt f_lo_n, f_lo_d, f_hi_n, f_hi_d, fs_n, fs_d;
    mask_detail::double_to_nonneg_rational(spec.low_hz, f_lo_n, f_lo_d);
    mask_detail::double_to_nonneg_rational(spec.high_hz, f_hi_n, f_hi_d);
    mask_detail::double_to_nonneg_rational(spec.sample_rate_hz, fs_n, fs_d);

    const BigInt r_lo_num = (f_lo_n << 1u) * fs_d;
    const BigInt r_lo_den = f_lo_d * fs_n;
    const BigInt r_hi_num = (f_hi_n << 1u) * fs_d;
    const BigInt r_hi_den = f_hi_d * fs_n;
    if (r_hi_num > r_hi_den) return false;

    BigInt hi_cos_lo, hi_cos_hi, lo_cos_lo, lo_cos_hi;
    mask_detail::cos_pi_ratio_q64(r_hi_num, r_hi_den, hi_cos_lo, hi_cos_hi);
    mask_detail::cos_pi_ratio_q64(r_lo_num, r_lo_den, lo_cos_lo, lo_cos_hi);

    out_lo_q64 = hi_cos_lo;
    out_hi_q64 = lo_cos_hi;
    in_lo_q64 = hi_cos_hi;
    in_hi_q64 = lo_cos_lo;
    has_inward = (in_lo_q64 <= in_hi_q64);
    return true;
}

struct DelayPoly {
    BigInt n0, n1, n2, ln0, ln1;
    BigInt d0, d1, d2, ld0, ld1;
};

template <class Float>
inline bool build_delay_poly(const Float* v, DelayPoly& out) {
    if (detail::abs_at_least_one(v[4])) return false;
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
        return false;
    }

    const BigInt& b0 = w[0];
    const BigInt& b1 = w[1];
    const BigInt& b2 = w[2];
    const BigInt& a1 = w[3];
    const BigInt& a2 = w[4];

    const BigInt db = b0 - b2;
    BigInt n0 = db * db + b1 * b1;
    BigInt n1 = BigInt(2) * b1 * (b0 + b2);
    BigInt n2 = BigInt(4) * b0 * b2;
    BigInt ln0 = (b2 - b0) * (b2 + b0);
    BigInt ln1 = (b2 - b0) * b1;
    BigInt gn = partitioned_detail::gcd_bigint(n0, n1);
    gn = partitioned_detail::gcd_bigint(std::move(gn), n2);
    gn = partitioned_detail::gcd_bigint(std::move(gn), ln0);
    gn = partitioned_detail::gcd_bigint(std::move(gn), ln1);
    if (gn > 1) {
        n0 /= gn;
        n1 /= gn;
        n2 /= gn;
        ln0 /= gn;
        ln1 /= gn;
    }

    const BigInt da = s - a2;
    BigInt d0 = da * da + a1 * a1;
    BigInt d1 = BigInt(2) * a1 * (s + a2);
    BigInt d2 = BigInt(4) * s * a2;
    BigInt ld0 = (a2 - s) * (a2 + s);
    BigInt ld1 = (a2 - s) * a1;
    BigInt gd = partitioned_detail::gcd_bigint(d0, d1);
    gd = partitioned_detail::gcd_bigint(std::move(gd), d2);
    gd = partitioned_detail::gcd_bigint(std::move(gd), ld0);
    gd = partitioned_detail::gcd_bigint(std::move(gd), ld1);
    if (gd > 1) {
        d0 /= gd;
        d1 /= gd;
        d2 /= gd;
        ld0 /= gd;
        ld1 /= gd;
    }

    out = {
        std::move(n0), std::move(n1), std::move(n2), std::move(ln0), std::move(ln1),
        std::move(d0), std::move(d1), std::move(d2), std::move(ld0), std::move(ld1)
    };
    return true;
}

inline void quotient_bounds_dyadic(
    const BigInt& l_min,
    const BigInt& l_max,
    const BigInt& m_lo,
    const BigInt& m_hi,
    BigInt& q_lo,
    BigInt& q_hi
) {
    const BigInt& den_lo = l_min.is_negative() ? m_lo : m_hi;
    q_lo = floor_div_pos(l_min << kDelayDyadicShift, den_lo);
    const BigInt& den_hi = l_max.is_negative() ? m_hi : m_lo;
    q_hi = ceil_div_pos(l_max << kDelayDyadicShift, den_hi);
}

inline bool leaf_delay_bounds(
    const std::vector<DelayPoly>& polys,
    const BigInt& u0,
    const BigInt& u1,
    const BigInt& w,
    BigInt& tau_lo_out,
    BigInt& tau_hi_out
) {
    const BigInt m_sum = u0 + u1;
    const BigInt w2 = w * w;
    const BigInt two_w = w << 1u;
    const BigInt two_w2 = w2 << 1u;
    const BigInt u0_w = u0 * w;
    const BigInt u1_w = u1 * w;
    const BigInt m_w = m_sum * w;
    const BigInt u0_2 = u0 * u0;
    const BigInt u1_2 = u1 * u1;
    const BigInt two_u0_u1 = (u0 * u1) << 1u;

    BigInt total_lo(0);
    BigInt total_hi(0);

    for (const auto& p : polys) {
        const BigInt bn0 = (p.n0 * w2 + p.n1 * u0_w + p.n2 * u0_2) << 1u;
        const BigInt bn1 = p.n0 * two_w2 + p.n1 * m_w + p.n2 * two_u0_u1;
        const BigInt bn2 = (p.n0 * w2 + p.n1 * u1_w + p.n2 * u1_2) << 1u;
        BigInt low_n = bn0 < bn1 ? bn0 : bn1;
        if (bn2 < low_n) low_n = bn2;
        if (low_n <= 0) return false;
        BigInt high_n = bn0 > bn1 ? bn0 : bn1;
        if (bn2 > high_n) high_n = bn2;

        const BigInt bd0 = (p.d0 * w2 + p.d1 * u0_w + p.d2 * u0_2) << 1u;
        const BigInt bd1 = p.d0 * two_w2 + p.d1 * m_w + p.d2 * two_u0_u1;
        const BigInt bd2 = (p.d0 * w2 + p.d1 * u1_w + p.d2 * u1_2) << 1u;
        BigInt low_d = bd0 < bd1 ? bd0 : bd1;
        if (bd2 < low_d) low_d = bd2;
        if (low_d <= 0) return false;
        BigInt high_d = bd0 > bd1 ? bd0 : bd1;
        if (bd2 > high_d) high_d = bd2;

        const BigInt ln_a = two_w * (p.ln0 * w + p.ln1 * u0);
        const BigInt ln_b = two_w * (p.ln0 * w + p.ln1 * u1);
        BigInt qn_lo, qn_hi;
        quotient_bounds_dyadic(
            ln_a < ln_b ? ln_a : ln_b,
            ln_a > ln_b ? ln_a : ln_b,
            low_n, high_n, qn_lo, qn_hi
        );

        const BigInt ld_a = two_w * (p.ld0 * w + p.ld1 * u0);
        const BigInt ld_b = two_w * (p.ld0 * w + p.ld1 * u1);
        BigInt qd_lo, qd_hi;
        quotient_bounds_dyadic(
            ld_a < ld_b ? ld_a : ld_b,
            ld_a > ld_b ? ld_a : ld_b,
            low_d, high_d, qd_lo, qd_hi
        );

        total_lo += qn_lo - qd_hi;
        total_hi += qn_hi - qd_lo;
    }

    tau_lo_out = std::move(total_lo);
    tau_hi_out = std::move(total_hi);
    return true;
}

inline bool point_delay_eval(
    const std::vector<DelayPoly>& polys,
    const BigInt& u,
    const BigInt& w,
    BigInt& tau_lo_out,
    BigInt& tau_hi_out
) {
    const BigInt w2 = w * w;
    const BigInt uw = u * w;
    const BigInt u2 = u * u;
    BigInt total_lo(0);
    BigInt total_hi(0);

    for (const auto& p : polys) {
        const BigInt nv = p.n0 * w2 + p.n1 * uw + p.n2 * u2;
        const BigInt dv = p.d0 * w2 + p.d1 * uw + p.d2 * u2;
        if (nv <= 0 || dv <= 0) return false;
        const BigInt ln = w * (p.ln0 * w + p.ln1 * u);
        const BigInt ld = w * (p.ld0 * w + p.ld1 * u);
        const BigInt qn_lo = floor_div_pos(ln << kDelayDyadicShift, nv);
        const BigInt qn_hi = ceil_div_pos(ln << kDelayDyadicShift, nv);
        const BigInt qd_lo = floor_div_pos(ld << kDelayDyadicShift, dv);
        const BigInt qd_hi = ceil_div_pos(ld << kDelayDyadicShift, dv);
        total_lo += qn_lo - qd_hi;
        total_hi += qn_hi - qd_lo;
    }

    tau_lo_out = std::move(total_lo);
    tau_hi_out = std::move(total_hi);
    return true;
}

struct DelayBandResult {
    int status = -1;
    bool denominator_stable = false;
    std::uint32_t nodes = 0u;
    std::uint32_t max_depth = 0u;
    dexted_dsp_cosine_q64 bracket{};
    std::vector<dexted_dsp_dyadic_leaf> cover;
};

template <class Float>
inline DelayBandResult produce_delay_band(
    const Float* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec_ptr,
    unsigned max_depth,
    std::size_t max_nodes,
    bool record_cover
) {
    DelayBandResult res;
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
    BigInt p_min, q_min, p_max, q_max, p_rip, q_rip;
    bool has_inward = false, has_min = false, has_max = false, has_ripple = false;
    if (!validate_and_enclose_delay_band(
            *spec_ptr, c_lo_q64, c_hi_q64, has_inward, in_lo_q64, in_hi_q64,
            has_min, p_min, q_min, has_max, p_max, q_max, has_ripple, p_rip, q_rip)) {
        res.status = -1;
        return res;
    }
    if (!mask_detail::encode_cosine_q64(c_lo_q64, c_hi_q64, res.bracket)) {
        res.status = -1;
        return res;
    }

    std::vector<DelayPoly> polys(count);
    for (std::size_t i = 0u; i < count; ++i) {
        if (!build_delay_poly(rows + 5u * i, polys[i])) {
            res.status = 0;
            res.denominator_stable = false;
            return res;
        }
    }
    res.denominator_stable = true;

    const BigInt p_min_s = p_min << kDelayDyadicShift;
    const BigInt p_max_s = p_max << kDelayDyadicShift;
    const BigInt p_rip_s = p_rip << kDelayDyadicShift;
    const BigInt den_q64 = BigInt(1) << 64u;

    bool has_pt_bounds = false;
    BigInt pt_min_tau_s(0); // smallest observed upper bound -> upper bound on true_min
    BigInt pt_max_tau_s(0); // largest observed lower bound -> lower bound on true_max

    auto check_inward_point = [&](const BigInt& u, const BigInt& w) -> bool {
        if (c_lo_q64 < c_hi_q64) {
            if (!has_inward) return false;
            const BigInt u_s64 = u << 64u;
            if (in_lo_q64 * w > u_s64 || u_s64 > in_hi_q64 * w) return false;
        }
        BigInt t_lo, t_hi;
        if (!point_delay_eval(polys, u, w, t_lo, t_hi)) {
            return true; // In-band transmission zero
        }
        if (has_max && t_lo * q_max >= p_max_s) return true;
        if (has_min && t_hi * q_min <= p_min_s) return true;
        if (!has_pt_bounds) {
            has_pt_bounds = true;
            pt_min_tau_s = t_hi;
            pt_max_tau_s = t_lo;
        } else {
            if (t_hi < pt_min_tau_s) pt_min_tau_s = t_hi;
            if (t_lo > pt_max_tau_s) pt_max_tau_s = t_lo;
        }
        if (has_ripple && (pt_max_tau_s - pt_min_tau_s) * q_rip >= p_rip_s) {
            return true;
        }
        return false;
    };

    if (c_lo_q64 == c_hi_q64) {
        res.nodes = 1u;
        res.max_depth = 0u;
        if (check_inward_point(c_lo_q64, den_q64)) {
            res.status = 0;
            return res;
        }
        BigInt t_lo, t_hi;
        if (!point_delay_eval(polys, c_lo_q64, den_q64, t_lo, t_hi)) {
            res.status = -3;
            return res;
        }
        if ((has_max && t_hi * q_max >= p_max_s) ||
            (has_min && t_lo * q_min <= p_min_s) ||
            (has_ripple && (t_hi - t_lo) * q_rip >= p_rip_s)) {
            res.status = -3;
            return res;
        }
        res.status = 1;
        if (record_cover) res.cover.push_back({0ULL, 0ULL, 0u, 0u});
        return res;
    }

    if (has_inward) {
        if (check_inward_point(in_lo_q64, den_q64) || check_inward_point(in_hi_q64, den_q64)) {
            res.status = 0;
            res.nodes = 1u;
            res.max_depth = 0u;
            return res;
        }
    }

    const BigInt delta = c_hi_q64 - c_lo_q64;
    struct StackNode {
        BigInt index;
        unsigned depth;
    };
    struct LeafRec {
        BigInt index;
        unsigned depth;
        BigInt t_lo;
        BigInt t_hi;
        bool active;
    };

    // Phase A: Resolve local leaf feasibility (nonzero numerator, min_delay, max_delay).
    std::vector<StackNode> stack;
    stack.push_back({BigInt(0), 0u});
    std::vector<LeafRec> leaves;
    std::size_t nodes = 0u;
    unsigned seen_depth = 0u;
    bool incomplete = false;

    while (!stack.empty()) {
        if (nodes >= max_nodes) {
            incomplete = true;
            break;
        }
        StackNode cur = std::move(stack.back());
        stack.pop_back();
        ++nodes;
        if (cur.depth > seen_depth) seen_depth = cur.depth;

        const BigInt w = den_q64 << cur.depth;
        const BigInt u0 = (c_lo_q64 << cur.depth) + cur.index * delta;
        const BigInt u1 = u0 + delta;

        BigInt t_lo, t_hi;
        bool local_ok = leaf_delay_bounds(polys, u0, u1, w, t_lo, t_hi);
        if (local_ok && has_max && t_hi * q_max >= p_max_s) local_ok = false;
        if (local_ok && has_min && t_lo * q_min <= p_min_s) local_ok = false;

        if (local_ok) {
            leaves.push_back({std::move(cur.index), cur.depth, std::move(t_lo), std::move(t_hi), true});
            continue;
        }

        if (cur.depth >= max_depth) {
            incomplete = true;
            continue;
        }

        if (check_inward_point(u0 + u1, w << 1u)) {
            res.status = 0;
            res.nodes = static_cast<std::uint32_t>(nodes);
            res.max_depth = static_cast<std::uint32_t>(cur.depth + 1u);
            return res;
        }

        if (nodes + stack.size() + 2u > max_nodes) {
            incomplete = true;
            break;
        }
        const BigInt left_idx = cur.index << 1u;
        stack.push_back({left_idx + BigInt(1), cur.depth + 1u});
        stack.push_back({left_idx, cur.depth + 1u});
    }

    if (incomplete || leaves.empty()) {
        res.status = -3;
        res.nodes = static_cast<std::uint32_t>(nodes);
        res.max_depth = static_cast<std::uint32_t>(seen_depth);
        return res;
    }

    // Phase B: Adaptive frontier refinement when max_ripple_samples is active.
    if (has_ripple) {
        struct HeapEntry {
            BigInt val;
            std::size_t id;
        };
        struct MinCmp {
            bool operator()(const HeapEntry& a, const HeapEntry& b) const {
                if (a.val != b.val) return a.val > b.val;
                return a.id > b.id;
            }
        };
        struct MaxCmp {
            bool operator()(const HeapEntry& a, const HeapEntry& b) const {
                if (a.val != b.val) return a.val < b.val;
                return a.id > b.id;
            }
        };

        std::priority_queue<HeapEntry, std::vector<HeapEntry>, MinCmp> min_heap;
        std::priority_queue<HeapEntry, std::vector<HeapEntry>, MaxCmp> max_heap;
        for (std::size_t i = 0u; i < leaves.size(); ++i) {
            min_heap.push({leaves[i].t_lo, i});
            max_heap.push({leaves[i].t_hi, i});
        }

        while (true) {
            while (!min_heap.empty() && !leaves[min_heap.top().id].active) min_heap.pop();
            while (!max_heap.empty() && !leaves[max_heap.top().id].active) max_heap.pop();
            if (min_heap.empty() || max_heap.empty()) {
                res.status = -3;
                res.nodes = static_cast<std::uint32_t>(nodes);
                res.max_depth = static_cast<std::uint32_t>(seen_depth);
                return res;
            }

            const std::size_t min_id = min_heap.top().id;
            const std::size_t max_id = max_heap.top().id;
            const BigInt& cur_min_lo = min_heap.top().val;
            const BigInt& cur_max_hi = max_heap.top().val;
            if ((cur_max_hi - cur_min_lo) * q_rip < p_rip_s) {
                break;
            }

            const BigInt span_min = leaves[min_id].t_hi - leaves[min_id].t_lo;
            const BigInt span_max = leaves[max_id].t_hi - leaves[max_id].t_lo;
            const unsigned dep_min = leaves[min_id].depth;
            const unsigned dep_max = leaves[max_id].depth;

            bool has_target = false;
            std::size_t target_id = 0u;
            if (dep_max < max_depth && (span_max >= span_min || dep_min >= max_depth)) {
                target_id = max_id;
                has_target = true;
            } else if (dep_min < max_depth) {
                target_id = min_id;
                has_target = true;
            }

            if (!has_target || nodes + 2u > max_nodes) {
                res.status = -3;
                res.nodes = static_cast<std::uint32_t>(nodes);
                res.max_depth = static_cast<std::uint32_t>(seen_depth);
                return res;
            }

            leaves[target_id].active = false;
            const BigInt idx_p = leaves[target_id].index;
            const unsigned dep_p = leaves[target_id].depth;
            const unsigned child_depth = dep_p + 1u;
            if (child_depth > seen_depth) seen_depth = child_depth;

            const BigInt w_p = den_q64 << dep_p;
            const BigInt u0_p = (c_lo_q64 << dep_p) + idx_p * delta;
            const BigInt u1_p = u0_p + delta;
            if (check_inward_point(u0_p + u1_p, w_p << 1u)) {
                res.status = 0;
                res.nodes = static_cast<std::uint32_t>(nodes + 1u);
                res.max_depth = static_cast<std::uint32_t>(seen_depth);
                return res;
            }

            const BigInt w_c = den_q64 << child_depth;
            const BigInt left_idx = idx_p << 1u;
            for (unsigned side = 0u; side < 2u; ++side) {
                ++nodes;
                const BigInt c_idx = (side == 0u) ? left_idx : (left_idx + BigInt(1));
                const BigInt cu0 = (c_lo_q64 << child_depth) + c_idx * delta;
                const BigInt cu1 = cu0 + delta;
                BigInt clo, chi;
                const bool ok_c = leaf_delay_bounds(polys, cu0, cu1, w_c, clo, chi);
                if (!ok_c ||
                    (has_max && chi * q_max >= p_max_s) ||
                    (has_min && clo * q_min <= p_min_s)) {
                    res.status = -3;
                    res.nodes = static_cast<std::uint32_t>(nodes);
                    res.max_depth = static_cast<std::uint32_t>(seen_depth);
                    return res;
                }
                const std::size_t new_id = leaves.size();
                min_heap.push({clo, new_id});
                max_heap.push({chi, new_id});
                leaves.push_back({c_idx, child_depth, std::move(clo), std::move(chi), true});
            }
        }
    }

    res.nodes = static_cast<std::uint32_t>(nodes);
    res.max_depth = static_cast<std::uint32_t>(seen_depth);

    if (record_cover) {
        std::vector<std::size_t> active_ids;
        active_ids.reserve(leaves.size());
        for (std::size_t i = 0u; i < leaves.size(); ++i) {
            if (leaves[i].active) active_ids.push_back(i);
        }
        if (active_ids.size() > DEXTED_DSP_PROOF_MAX_LEAVES) {
            res.status = -3;
            return res;
        }
        std::sort(active_ids.begin(), active_ids.end(), [&](std::size_t a, std::size_t b) {
            const BigInt sa = leaves[a].index << (seen_depth - leaves[a].depth);
            const BigInt sb = leaves[b].index << (seen_depth - leaves[b].depth);
            return sa < sb;
        });
        res.cover.reserve(active_ids.size());
        for (std::size_t id : active_ids) {
            const auto lo = static_cast<std::uint64_t>(leaves[id].index);
            const auto hi = static_cast<std::uint64_t>(leaves[id].index >> 64u);
            res.cover.push_back({hi, lo, static_cast<std::uint32_t>(leaves[id].depth), 0u});
        }
    }

    res.status = 1;
    return res;
}

} // namespace phase_delay_detail

namespace phase_delay_verifier_detail {

constexpr unsigned kVerifierDelayShift = 128u;

inline BigInt floor_div_pos_v(const BigInt& num, const BigInt& den) {
    auto [q, r] = divmod(num, den);
    if (r.is_negative()) q -= BigInt(1);
    return q;
}

inline BigInt ceil_div_pos_v(const BigInt& num, const BigInt& den) {
    auto [q, r] = divmod(num, den);
    if (!r.is_zero() && !r.is_negative()) q += BigInt(1);
    return q;
}

inline bool decode_signed_double_v(double v, BigInt& num, BigInt& den) {
    std::int64_t m = 0;
    int e = 0;
    if (!partitioned_verifier_detail::decode_exact(v, m, e)) return false;
    if (m == 0) {
        num = BigInt(0);
        den = BigInt(1);
        return true;
    }
    const std::uint64_t mag = m < 0
        ? (static_cast<std::uint64_t>(0) - static_cast<std::uint64_t>(m))
        : static_cast<std::uint64_t>(m);
    num = BigInt(mag);
    den = BigInt(1);
    if (e >= 0) num <<= static_cast<unsigned>(e);
    else den <<= static_cast<unsigned>(-e);
    if (m < 0) num = -num;
    return true;
}

inline void div_interval_pos_128_v(
    const BigInt& l_lo,
    const BigInt& l_hi,
    const BigInt& m_lo,
    const BigInt& m_hi,
    BigInt& q_lo,
    BigInt& q_hi
) {
    const BigInt& den_lo = l_lo.is_negative() ? m_lo : m_hi;
    q_lo = floor_div_pos_v(l_lo << kVerifierDelayShift, den_lo);
    const BigInt& den_hi = l_hi.is_negative() ? m_hi : m_lo;
    q_hi = ceil_div_pos_v(l_hi << kVerifierDelayShift, den_hi);
}

struct VerifierDelayPoly {
    BigInt n0, n1, n2, ln0, ln1;
    BigInt d0, d1, d2, ld0, ld1;
};

template <class Float>
inline int verify_delay_cover_impl(
    const Float* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec_ptr,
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
    if ((spec.has_min_delay != 0u && spec.has_min_delay != 1u) ||
        (spec.has_max_delay != 0u && spec.has_max_delay != 1u) ||
        (spec.has_max_ripple != 0u && spec.has_max_ripple != 1u) ||
        (spec.has_min_delay == 0u && spec.has_max_delay == 0u && spec.has_max_ripple == 0u)) {
        return -1;
    }

    BigInt f_lo_n, f_lo_d, f_hi_n, f_hi_d, fs_n, fs_d;
    if (!mask_verifier_detail::decode_nonneg_double(spec.low_hz, f_lo_n, f_lo_d) ||
        !mask_verifier_detail::decode_nonneg_double(spec.high_hz, f_hi_n, f_hi_d) ||
        !mask_verifier_detail::decode_nonneg_double(spec.sample_rate_hz, fs_n, fs_d) ||
        fs_n.is_zero() || spec.high_hz < spec.low_hz) {
        return -1;
    }
    const BigInt r_lo_num = (f_lo_n << 1u) * fs_d;
    const BigInt r_lo_den = f_lo_d * fs_n;
    const BigInt r_hi_num = (f_hi_n << 1u) * fs_d;
    const BigInt r_hi_den = f_hi_d * fs_n;
    if (r_hi_num > r_hi_den) return -1;

    const bool has_min = (spec.has_min_delay == 1u);
    const bool has_max = (spec.has_max_delay == 1u);
    const bool has_ripple = (spec.has_max_ripple == 1u);
    BigInt p_min(0), q_min(1), p_max(0), q_max(1), p_rip(0), q_rip(1);
    if (has_min && !decode_signed_double_v(spec.min_delay_samples, p_min, q_min)) return -1;
    if (has_max && !decode_signed_double_v(spec.max_delay_samples, p_max, q_max)) return -1;
    if (has_min && has_max && (p_min * q_max >= p_max * q_min)) return -1;
    if (has_ripple && (!mask_verifier_detail::decode_nonneg_double(spec.max_ripple_samples, p_rip, q_rip) || p_rip.is_zero())) {
        return -1;
    }

    BigInt cert_lo_q64, cert_hi_q64;
    if (!mask_verifier_detail::unpack_q64(bracket_ptr->lo_sign, bracket_ptr->lo_mag_hi, bracket_ptr->lo_mag_lo, cert_lo_q64) ||
        !mask_verifier_detail::unpack_q64(bracket_ptr->hi_sign, bracket_ptr->hi_mag_hi, bracket_ptr->hi_mag_lo, cert_hi_q64) ||
        cert_lo_q64 > cert_hi_q64) {
        return 0;
    }

    // Independently check outwardness of [cert_lo_q64, cert_hi_q64] against 192-bit cosine bounds.
    BigInt v_lo_192, unused_hi, unused_lo, v_hi_192;
    mask_verifier_detail::verifier_cos_pi_192(r_hi_num, r_hi_den, v_lo_192, unused_hi);
    mask_verifier_detail::verifier_cos_pi_192(r_lo_num, r_lo_den, unused_lo, v_hi_192);
    if ((cert_lo_q64 << 128u) > v_lo_192 || (cert_hi_q64 << 128u) < v_hi_192) {
        return 0;
    }

    std::vector<VerifierDelayPoly> polys(count);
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
        polys[s_idx] = {
            db * db + c[1] * c[1],
            BigInt(2) * c[1] * (c[0] + c[2]),
            BigInt(4) * c[0] * c[2],
            (c[2] - c[0]) * (c[2] + c[0]),
            (c[2] - c[0]) * c[1],
            da * da + c[3] * c[3],
            BigInt(2) * c[3] * (s + c[4]),
            BigInt(4) * s * c[4],
            (c[4] - s) * (c[4] + s),
            (c[4] - s) * c[3]
        };
    }

    const BigInt p_min_128 = p_min << kVerifierDelayShift;
    const BigInt p_max_128 = p_max << kVerifierDelayShift;
    const BigInt p_rip_128 = p_rip << kVerifierDelayShift;
    const BigInt den_q64 = BigInt(1) << 64u;

    if (cert_lo_q64 == cert_hi_q64) {
        if (leaf_count != 1u || leaves[0].reserved != 0u || leaves[0].depth != 0u ||
            leaves[0].index_hi != 0ULL || leaves[0].index_lo != 0ULL) {
            return 0;
        }
        const BigInt w2 = den_q64 * den_q64;
        const BigInt uw = cert_lo_q64 * den_q64;
        const BigInt u2 = cert_lo_q64 * cert_lo_q64;
        BigInt total_lo(0), total_hi(0);
        for (const auto& p : polys) {
            const BigInt nv = p.n0 * w2 + p.n1 * uw + p.n2 * u2;
            const BigInt dv = p.d0 * w2 + p.d1 * uw + p.d2 * u2;
            if (nv <= 0 || dv <= 0) return 0;
            const BigInt ln = den_q64 * (p.ln0 * den_q64 + p.ln1 * cert_lo_q64);
            const BigInt ld = den_q64 * (p.ld0 * den_q64 + p.ld1 * cert_lo_q64);
            const BigInt qn_lo = floor_div_pos_v(ln << kVerifierDelayShift, nv);
            const BigInt qn_hi = ceil_div_pos_v(ln << kVerifierDelayShift, nv);
            const BigInt qd_lo = floor_div_pos_v(ld << kVerifierDelayShift, dv);
            const BigInt qd_hi = ceil_div_pos_v(ld << kVerifierDelayShift, dv);
            total_lo += qn_lo - qd_hi;
            total_hi += qn_hi - qd_lo;
        }
        if (has_min && total_lo * q_min <= p_min_128) return 0;
        if (has_max && total_hi * q_max >= p_max_128) return 0;
        if (has_ripple && (total_hi - total_lo) * q_rip >= p_rip_128) return 0;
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
    bool has_global = false;
    BigInt global_lo(0), global_hi(0);

    for (const auto& pl : parsed) {
        if (ops + count > max_operations) return -3;
        ops += count;

        const BigInt w = den_q64 << pl.depth;
        const BigInt u0 = (cert_lo_q64 << pl.depth) + pl.idx * delta;
        const BigInt u1 = u0 + delta;
        const BigInt m_sum = u0 + u1;

        const BigInt w2 = w * w;
        const BigInt two_w = w << 1u;
        const BigInt two_w2 = w2 << 1u;
        const BigInt u0_w = u0 * w;
        const BigInt u1_w = u1 * w;
        const BigInt m_w = m_sum * w;
        const BigInt u0_2 = u0 * u0;
        const BigInt u1_2 = u1 * u1;
        const BigInt two_u0_u1 = (u0 * u1) << 1u;

        BigInt total_lo(0), total_hi(0);
        for (const auto& p : polys) {
            const BigInt bn0 = (p.n0 * w2 + p.n1 * u0_w + p.n2 * u0_2) << 1u;
            const BigInt bn1 = p.n0 * two_w2 + p.n1 * m_w + p.n2 * two_u0_u1;
            const BigInt bn2 = (p.n0 * w2 + p.n1 * u1_w + p.n2 * u1_2) << 1u;
            BigInt low_n = bn0 < bn1 ? bn0 : bn1;
            if (bn2 < low_n) low_n = bn2;
            if (low_n <= 0) return 0;
            BigInt high_n = bn0 > bn1 ? bn0 : bn1;
            if (bn2 > high_n) high_n = bn2;

            const BigInt bd0 = (p.d0 * w2 + p.d1 * u0_w + p.d2 * u0_2) << 1u;
            const BigInt bd1 = p.d0 * two_w2 + p.d1 * m_w + p.d2 * two_u0_u1;
            const BigInt bd2 = (p.d0 * w2 + p.d1 * u1_w + p.d2 * u1_2) << 1u;
            BigInt low_d = bd0 < bd1 ? bd0 : bd1;
            if (bd2 < low_d) low_d = bd2;
            if (low_d <= 0) return 0;
            BigInt high_d = bd0 > bd1 ? bd0 : bd1;
            if (bd2 > high_d) high_d = bd2;

            const BigInt ln_a = two_w * (p.ln0 * w + p.ln1 * u0);
            const BigInt ln_b = two_w * (p.ln0 * w + p.ln1 * u1);
            BigInt qn_lo, qn_hi;
            div_interval_pos_128_v(
                ln_a < ln_b ? ln_a : ln_b,
                ln_a > ln_b ? ln_a : ln_b,
                low_n, high_n, qn_lo, qn_hi
            );

            const BigInt ld_a = two_w * (p.ld0 * w + p.ld1 * u0);
            const BigInt ld_b = two_w * (p.ld0 * w + p.ld1 * u1);
            BigInt qd_lo, qd_hi;
            div_interval_pos_128_v(
                ld_a < ld_b ? ld_a : ld_b,
                ld_a > ld_b ? ld_a : ld_b,
                low_d, high_d, qd_lo, qd_hi
            );

            total_lo += qn_lo - qd_hi;
            total_hi += qn_hi - qd_lo;
        }

        if (has_min && total_lo * q_min <= p_min_128) return 0;
        if (has_max && total_hi * q_max >= p_max_128) return 0;
        if (!has_global) {
            has_global = true;
            global_lo = std::move(total_lo);
            global_hi = std::move(total_hi);
        } else {
            if (total_lo < global_lo) global_lo = std::move(total_lo);
            if (total_hi > global_hi) global_hi = std::move(total_hi);
        }
    }

    if (has_ripple && (global_hi - global_lo) * q_rip >= p_rip_128) return 0;
    return 1;
}

} // namespace phase_delay_verifier_detail

namespace hz_enclosure_detail {

inline double pos_rat_to_approx_double(const BigInt& num, const BigInt& den) {
    if (num.is_zero()) return 0.0;
    const unsigned nb = num.bit_width();
    const unsigned db = den.bit_width();
    const int n_shift = nb > 53u ? static_cast<int>(nb - 53u) : 0;
    const int d_shift = db > 53u ? static_cast<int>(db - 53u) : 0;
    const double n_top = static_cast<double>(
        static_cast<std::uint64_t>(n_shift > 0 ? (num >> static_cast<unsigned>(n_shift)) : num)
    );
    const double d_top = static_cast<double>(
        static_cast<std::uint64_t>(d_shift > 0 ? (den >> static_cast<unsigned>(d_shift)) : den)
    );
    return std::ldexp(n_top / d_top, n_shift - d_shift);
}

inline int compare_double_to_pos_rat(double cand, const BigInt& num, const BigInt& den) {
    if (cand <= 0.0) return num.is_zero() ? 0 : -1;
    if (!detail::finite_bits(cand)) return 1;
    const Dyadic d = detail::decode_ieee(cand);
    BigInt cn(static_cast<std::uint64_t>(d.mant));
    BigInt cd(1);
    if (d.exp >= 0) cn <<= static_cast<unsigned>(d.exp);
    else cd <<= static_cast<unsigned>(-d.exp);
    const BigInt lhs = cn * den;
    const BigInt rhs = num * cd;
    if (lhs < rhs) return -1;
    if (lhs > rhs) return 1;
    return 0;
}

inline double outward_pos_rat_to_double(const BigInt& num, const BigInt& den, bool upper) {
    if (num.is_zero()) return 0.0;
    double approx = pos_rat_to_approx_double(num, den);
    if (!detail::finite_bits(approx)) {
        return upper ? std::numeric_limits<double>::infinity() : std::numeric_limits<double>::max();
    }
    if (approx < 0.0) approx = 0.0;

    if (upper) {
        for (int k = 0; k < 16 && compare_double_to_pos_rat(approx, num, den) < 0; ++k) {
            approx = std::nextafter(approx, std::numeric_limits<double>::infinity());
        }
        return approx;
    }
    for (int k = 0; k < 16 && compare_double_to_pos_rat(approx, num, den) > 0; ++k) {
        approx = std::nextafter(approx, 0.0);
    }
    return approx;
}

// Monotone 64-iteration dyadic bisection against verifier_cos_pi_192.
// Given exact rational c = c_num / c_den in [-1, 1] (c_den > 0):
//   - upper == false: returns r_num / r_den <= arccos(c) / pi
//   - upper == true:  returns r_num / r_den >= arccos(c) / pi
// Exact at c = -1 (1/1), c = 0 (1/2), c = +1 (0/1).
inline void arccos_over_pi_bound(
    const BigInt& c_num,
    const BigInt& c_den,
    bool upper,
    BigInt& r_num_out,
    BigInt& r_den_out
) {
    if (c_num == c_den) {
        r_num_out = BigInt(0);
        r_den_out = BigInt(1);
        return;
    }
    if (c_num.is_zero()) {
        r_num_out = BigInt(1);
        r_den_out = BigInt(2);
        return;
    }
    if (c_num == -c_den) {
        r_num_out = BigInt(1);
        r_den_out = BigInt(1);
        return;
    }

    constexpr unsigned kBits = 64u;
    const BigInt c_scaled_192 = c_num << 192u;
    BigInt lo(0);
    BigInt hi = BigInt(1) << kBits;

    for (unsigned it = 0u; it < kBits; ++it) {
        const BigInt mid = (lo + hi) >> 1u;
        const auto mid_u64 = static_cast<std::uint64_t>(mid);
        const unsigned tz = static_cast<unsigned>(std::countr_zero(mid_u64));
        const BigInt m_num(mid_u64 >> tz);
        const BigInt m_den = BigInt(1) << (kBits - tz);
        BigInt cos_lo_192, cos_hi_192;
        mask_verifier_detail::verifier_cos_pi_192(m_num, m_den, cos_lo_192, cos_hi_192);
        if (!upper) {
            // Certify cos(pi * mid) >= c  =>  mid <= arccos(c) / pi.
            if (cos_lo_192 * c_den >= c_scaled_192) {
                lo = mid;
            } else {
                hi = mid;
            }
        } else {
            // Certify cos(pi * mid) <= c  =>  mid >= arccos(c) / pi.
            if (cos_hi_192 * c_den <= c_scaled_192) {
                hi = mid;
            } else {
                lo = mid;
            }
        }
    }

    r_num_out = upper ? std::move(hi) : std::move(lo);
    r_den_out = BigInt(1) << kBits;
}

inline int cos_rat_to_hz_enclosure(
    const BigInt& c_lo_num,
    const BigInt& c_lo_den,
    const BigInt& c_hi_num,
    const BigInt& c_hi_den,
    double sample_rate_hz,
    dexted_dsp_hz_enclosure* out
) {
    if (!out) return -1;
    if (!detail::valid_gamma(sample_rate_hz) || c_lo_den <= 0 || c_hi_den <= 0 ||
        c_lo_num < -c_lo_den || c_hi_num > c_hi_den || c_lo_num * c_hi_den > c_hi_num * c_lo_den) {
        *out = {0.0, 0.0, -1};
        return -1;
    }

    BigInt r_lo_n, r_lo_d, r_hi_n, r_hi_d;
    arccos_over_pi_bound(c_hi_num, c_hi_den, false, r_lo_n, r_lo_d);
    arccos_over_pi_bound(c_lo_num, c_lo_den, true, r_hi_n, r_hi_d);

    BigInt fs_n, fs_d;
    mask_detail::double_to_nonneg_rational(sample_rate_hz, fs_n, fs_d);

    const double low_hz = outward_pos_rat_to_double(r_lo_n * fs_n, (r_lo_d * fs_d) << 1u, false);
    const double high_hz = outward_pos_rat_to_double(r_hi_n * fs_n, (r_hi_d * fs_d) << 1u, true);
    out->low_hz = low_hz;
    out->high_hz = high_hz;
    out->status = 1;
    return 1;
}

struct SignedRat {
    BigInt num;
    BigInt den; // always > 0

    void normalize() {
        if (num.is_zero()) {
            den = BigInt(1);
            return;
        }
        if (den.is_negative()) {
            num = -num;
            den = -den;
        }
        BigInt g = partitioned_detail::gcd_bigint(num, den);
        if (g > 1) {
            num /= g;
            den /= g;
        }
    }
};

inline bool rat_lt(const SignedRat& a, const SignedRat& b) {
    return a.num * b.den < b.num * a.den;
}

inline bool rat_le(const SignedRat& a, const SignedRat& b) {
    return a.num * b.den <= b.num * a.den;
}

inline SignedRat rat_mid(const SignedRat& a, const SignedRat& b) {
    SignedRat out{a.num * b.den + b.num * a.den, (a.den * b.den) << 1u};
    out.normalize();
    return out;
}

inline SignedRat eval_quad_rat(const BigInt& p0, const BigInt& p1, const BigInt& p2, const SignedRat& x) {
    const BigInt d2 = x.den * x.den;
    SignedRat out{p0 * d2 + p1 * x.num * x.den + p2 * x.num * x.num, d2};
    out.normalize();
    return out;
}

inline void quad_range_on_interval(
    const BigInt& p0,
    const BigInt& p1,
    const BigInt& p2,
    const SignedRat& lo,
    const SignedRat& hi,
    SignedRat& min_out,
    SignedRat& max_out
) {
    SignedRat v_lo = eval_quad_rat(p0, p1, p2, lo);
    SignedRat v_hi = eval_quad_rat(p0, p1, p2, hi);
    min_out = rat_lt(v_lo, v_hi) ? v_lo : v_hi;
    max_out = rat_lt(v_lo, v_hi) ? v_hi : v_lo;
    if (!p2.is_zero()) {
        SignedRat vtx{-p1, p2 << 1u};
        vtx.normalize();
        if (rat_lt(lo, vtx) && rat_lt(vtx, hi)) {
            SignedRat v_vtx = eval_quad_rat(p0, p1, p2, vtx);
            if (rat_lt(v_vtx, min_out)) min_out = v_vtx;
            if (rat_lt(max_out, v_vtx)) max_out = v_vtx;
        }
    }
}

template <class Float>
inline int biquad_peak_hz_impl(
    const Float* coefficients,
    double sample_rate_hz,
    unsigned isolation_bits,
    dexted_dsp_hz_enclosure* out
) {
    if (!out) return -1;
    if (!coefficients || !detail::valid_gamma(sample_rate_hz) || isolation_bits > 64u) {
        *out = {0.0, 0.0, -1};
        return -1;
    }
    for (unsigned j = 0u; j < 5u; ++j) {
        if (!detail::finite_bits(coefficients[j])) {
            *out = {0.0, 0.0, -1};
            return -1;
        }
    }

    partitioned_detail::SectionQuad q;
    if (!partitioned_detail::build_section_quad(coefficients, q)) {
        *out = {0.0, 0.0, 0};
        return 0;
    }

    // Derivative numerator T(c) = N'(c)D(c) - N(c)D'(c) = t0 + t1*c + t2*c^2.
    const BigInt t0 = q.n1 * q.d0 - q.n0 * q.d1;
    const BigInt t1 = BigInt(2) * (q.n2 * q.d0 - q.n0 * q.d2);
    const BigInt t2 = q.n2 * q.d1 - q.n1 * q.d2;

    if (t0.is_zero() && t1.is_zero() && t2.is_zero()) {
        return cos_rat_to_hz_enclosure(BigInt(-1), BigInt(1), BigInt(1), BigInt(1), sample_rate_hz, out);
    }

    const SignedRat neg_one{BigInt(-1), BigInt(1)};
    const SignedRat pos_one{BigInt(1), BigInt(1)};
    std::vector<SignedRat> knots{neg_one, pos_one};
    if (!t2.is_zero()) {
        SignedRat vtx{-t1, t2 << 1u};
        vtx.normalize();
        if (rat_lt(neg_one, vtx) && rat_lt(vtx, pos_one)) {
            knots.push_back(std::move(vtx));
        }
    }
    std::sort(knots.begin(), knots.end(), rat_lt);

    struct Interval {
        SignedRat lo;
        SignedRat hi;
    };
    std::vector<Interval> candidates{{neg_one, neg_one}, {pos_one, pos_one}};

    for (std::size_t i = 0u; i + 1u < knots.size(); ++i) {
        SignedRat lo = knots[i];
        SignedRat hi = knots[i + 1u];
        SignedRat f_lo = eval_quad_rat(t0, t1, t2, lo);
        SignedRat f_hi = eval_quad_rat(t0, t1, t2, hi);
        if (f_lo.num.is_zero()) candidates.push_back({lo, lo});
        if (f_hi.num.is_zero()) candidates.push_back({hi, hi});
        if (f_lo.num.is_zero() || f_hi.num.is_zero() || (f_lo.num.is_negative() == f_hi.num.is_negative())) {
            continue;
        }
        const unsigned steps = isolation_bits + 3u;
        for (unsigned k = 0u; k < steps; ++k) {
            SignedRat mid = rat_mid(lo, hi);
            SignedRat f_mid = eval_quad_rat(t0, t1, t2, mid);
            if (f_mid.num.is_zero()) {
                lo = mid;
                hi = mid;
                break;
            }
            if (f_lo.num.is_negative() != f_mid.num.is_negative()) {
                hi = std::move(mid);
                f_hi = std::move(f_mid);
            } else {
                lo = std::move(mid);
                f_lo = std::move(f_mid);
            }
        }
        candidates.push_back({std::move(lo), std::move(hi)});
    }

    struct RatioBounds {
        SignedRat lo;
        SignedRat hi;
    };
    std::vector<RatioBounds> ratios;
    ratios.reserve(candidates.size());
    bool has_global_lo = false;
    SignedRat global_lo{BigInt(0), BigInt(1)};

    for (const auto& iv : candidates) {
        SignedRat n_lo, n_hi, d_lo, d_hi;
        quad_range_on_interval(q.n0, q.n1, q.n2, iv.lo, iv.hi, n_lo, n_hi);
        quad_range_on_interval(q.d0, q.d1, q.d2, iv.lo, iv.hi, d_lo, d_hi);
        SignedRat r_lo{n_lo.num * d_hi.den, n_lo.den * d_hi.num};
        r_lo.normalize();
        SignedRat r_hi{n_hi.num * d_lo.den, n_hi.den * d_lo.num};
        r_hi.normalize();
        if (!has_global_lo || rat_lt(global_lo, r_lo)) {
            has_global_lo = true;
            global_lo = r_lo;
        }
        ratios.push_back({std::move(r_lo), std::move(r_hi)});
    }

    bool has_hull = false;
    SignedRat hull_lo{BigInt(1), BigInt(1)};
    SignedRat hull_hi{BigInt(-1), BigInt(1)};
    for (std::size_t i = 0u; i < candidates.size(); ++i) {
        if (rat_le(global_lo, ratios[i].hi)) {
            if (!has_hull) {
                has_hull = true;
                hull_lo = candidates[i].lo;
                hull_hi = candidates[i].hi;
            } else {
                if (rat_lt(candidates[i].lo, hull_lo)) hull_lo = candidates[i].lo;
                if (rat_lt(hull_hi, candidates[i].hi)) hull_hi = candidates[i].hi;
            }
        }
    }

    if (!has_hull) {
        hull_lo = neg_one;
        hull_hi = pos_one;
    }
    return cos_rat_to_hz_enclosure(hull_lo.num, hull_lo.den, hull_hi.num, hull_hi.den, sample_rate_hz, out);
}

} // namespace hz_enclosure_detail

inline int certify_delay_band_f32(
    const float* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 40000u
) {
    return phase_delay_detail::produce_delay_band(rows, count, spec, max_depth, max_nodes, false).status;
}

inline int certify_delay_band_f64(
    const double* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 40000u
) {
    return phase_delay_detail::produce_delay_band(rows, count, spec, max_depth, max_nodes, false).status;
}

inline int verify_delay_band_cover_f32(
    const float* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec,
    const dexted_dsp_cosine_q64* bracket,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return phase_delay_verifier_detail::verify_delay_cover_impl(
        rows, count, spec, bracket, leaves, leaf_count, max_operations
    );
}

inline int verify_delay_band_cover_f64(
    const double* rows,
    std::size_t count,
    const dexted_dsp_delay_band_spec* spec,
    const dexted_dsp_cosine_q64* bracket,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return phase_delay_verifier_detail::verify_delay_cover_impl(
        rows, count, spec, bracket, leaves, leaf_count, max_operations
    );
}

inline int cos_to_hz_enclosure(
    double cos_lo,
    double cos_hi,
    double sample_rate_hz,
    dexted_dsp_hz_enclosure* out
) {
    if (!out) return -1;
    if (!detail::finite_bits(cos_lo) || !detail::finite_bits(cos_hi) ||
        !detail::valid_gamma(sample_rate_hz) ||
        cos_lo < -1.0 || cos_hi > 1.0 || cos_lo > cos_hi) {
        *out = {0.0, 0.0, -1};
        return -1;
    }
    BigInt c_lo_n, c_lo_d, c_hi_n, c_hi_d;
    phase_delay_detail::double_to_signed_rational(cos_lo, c_lo_n, c_lo_d);
    phase_delay_detail::double_to_signed_rational(cos_hi, c_hi_n, c_hi_d);
    return hz_enclosure_detail::cos_rat_to_hz_enclosure(
        c_lo_n, c_lo_d, c_hi_n, c_hi_d, sample_rate_hz, out
    );
}

inline int biquad_peak_hz_f32(
    const float* coefficients,
    double sample_rate_hz,
    unsigned isolation_bits,
    dexted_dsp_hz_enclosure* out
) {
    return hz_enclosure_detail::biquad_peak_hz_impl(coefficients, sample_rate_hz, isolation_bits, out);
}

inline int biquad_peak_hz_f64(
    const double* coefficients,
    double sample_rate_hz,
    unsigned isolation_bits,
    dexted_dsp_hz_enclosure* out
) {
    return hz_enclosure_detail::biquad_peak_hz_impl(coefficients, sample_rate_hz, isolation_bits, out);
}

} // namespace dexted_dsp
