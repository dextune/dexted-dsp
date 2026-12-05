// SPDX-License-Identifier: MIT
// Exact dyadic quadratic-Bernstein product producer and independent consumer
// for 1..64 SOS sections in standard C++20.
#pragma once

#include "dexted_dsp/c_api.h"
#include "dexted_dsp/bigint.hpp"
#include "dexted_dsp/biquad.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

#if defined(__FAST_MATH__) || (defined(_M_FP_FAST) && _M_FP_FAST)
#error "Dexted DSP exact verifiers must not be built with fast-math"
#endif

namespace dexted_dsp {

namespace partitioned_detail {

constexpr std::size_t kMaxPartitionedSections = 64u;
constexpr unsigned kMaxDepth = 128u;
constexpr std::size_t kMaxNodes = 100000u;

struct SectionQuad {
    BigInt n0, n1, n2;
    BigInt d0, d1, d2;
};

inline BigInt gcd_bigint(BigInt a, BigInt b) {
    if (a.is_negative()) a = -a;
    if (b.is_negative()) b = -b;
    while (!b.is_zero()) {
        BigInt r = a % b;
        a = std::move(b);
        b = std::move(r);
    }
    return a;
}

template <class Float>
inline bool build_section_quad(const Float* v, SectionQuad& out) {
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
    const BigInt a2_abs = w[4].is_negative() ? -w[4] : w[4];
    if (a2_abs >= s || (s + w[3] + w[4]) <= 0 || (s - w[3] + w[4]) <= 0) {
        return false;
    }
    const auto n = detail::square_values(w[0], w[1], w[2]);
    const auto d = detail::square_values(s, w[3], w[4]);
    BigInt g = gcd_bigint(n[0], n[1]);
    g = gcd_bigint(std::move(g), n[2]);
    g = gcd_bigint(std::move(g), d[0]);
    g = gcd_bigint(std::move(g), d[1]);
    g = gcd_bigint(std::move(g), d[2]);
    if (g > 1) {
        out = {n[0] / g, n[1] / g, n[2] / g, d[0] / g, d[1] / g, d[2] / g};
    } else {
        out = {n[0], n[1], n[2], d[0], d[1], d[2]};
    }
    return true;
}

inline bool violates_at_point(
    const std::vector<SectionQuad>& quads,
    const BigInt& u,
    const BigInt& w,
    const BigInt& p_g2,
    const BigInt& q_g2
) {
    const BigInt w2 = w * w;
    const BigInt uw = u * w;
    const BigInt u2 = u * u;
    BigInt prod_n = q_g2;
    BigInt prod_d = p_g2;
    for (const auto& q : quads) {
        prod_n *= (q.n0 * w2 + q.n1 * uw + q.n2 * u2);
        prod_d *= (q.d0 * w2 + q.d1 * uw + q.d2 * u2);
    }
    return prod_n >= prod_d;
}

struct PartitionedResult {
    int status = -1;
    bool denominator_stable = false;
    std::uint32_t nodes = 0u;
    std::uint32_t max_depth = 0u;
    std::vector<dexted_dsp_dyadic_leaf> cover;
};

inline PartitionedResult run_partitioned_quads(
    const std::vector<SectionQuad>& quads,
    const BigInt& p_gamma,
    const BigInt& q_gamma,
    unsigned max_depth,
    std::size_t max_nodes,
    bool record_cover
) {
    PartitionedResult res;
    res.denominator_stable = true;
    const BigInt p_g2 = p_gamma * p_gamma;
    const BigInt q_g2 = q_gamma * q_gamma;

    if (violates_at_point(quads, BigInt(-1), BigInt(1), p_g2, q_g2) ||
        violates_at_point(quads, BigInt(1), BigInt(1), p_g2, q_g2)) {
        res.status = 0;
        res.nodes = 1u;
        res.max_depth = 0u;
        return res;
    }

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

        const BigInt w = BigInt(1) << cur.depth;
        const BigInt u0 = (cur.index << 1u) - w;
        const BigInt m = u0 + BigInt(1);
        const BigInt u1 = u0 + BigInt(2);
        const BigInt w2 = w * w;
        const BigInt u0_w = u0 * w;
        const BigInt m_w = m * w;
        const BigInt u1_w = u1 * w;
        const BigInt u0_2 = u0 * u0;
        const BigInt u1_2 = u1 * u1;
        const BigInt u0_u1 = u0 * u1;

        BigInt prod_u = q_g2;
        BigInt prod_l = p_g2;
        bool leaf_valid = true;

        for (const auto& q : quads) {
            const BigInt dl0 = q.d0 * w2 + q.d1 * u0_w + q.d2 * u0_2;
            const BigInt dl1 = q.d0 * w2 + q.d1 * m_w + q.d2 * u0_u1;
            const BigInt dl2 = q.d0 * w2 + q.d1 * u1_w + q.d2 * u1_2;
            BigInt low_d = dl0 < dl1 ? dl0 : dl1;
            if (dl2 < low_d) low_d = dl2;
            if (low_d <= 0) {
                leaf_valid = false;
                break;
            }
            const BigInt nu0 = q.n0 * w2 + q.n1 * u0_w + q.n2 * u0_2;
            const BigInt nu1 = q.n0 * w2 + q.n1 * m_w + q.n2 * u0_u1;
            const BigInt nu2 = q.n0 * w2 + q.n1 * u1_w + q.n2 * u1_2;
            BigInt high_n(0);
            if (nu0 > high_n) high_n = nu0;
            if (nu1 > high_n) high_n = nu1;
            if (nu2 > high_n) high_n = nu2;
            prod_u *= high_n;
            prod_l *= low_d;
        }

        if (leaf_valid && prod_u < prod_l) {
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

        if (violates_at_point(quads, m, w, p_g2, q_g2)) {
            res.status = 0;
            res.nodes = static_cast<std::uint32_t>(nodes);
            res.max_depth = static_cast<std::uint32_t>(cur.depth + 1u);
            res.cover.clear();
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
inline PartitionedResult produce_partitioned_cascade(
    const Float* rows,
    std::size_t count,
    double gamma,
    unsigned max_depth,
    std::size_t max_nodes,
    bool record_cover
) {
    PartitionedResult res;
    if (!rows || count == 0u || count > kMaxPartitionedSections || !detail::valid_gamma(gamma)) {
        res.status = -1;
        return res;
    }
    if (max_depth > kMaxDepth || max_nodes == 0u || max_nodes > kMaxNodes) {
        res.status = -1;
        return res;
    }
    for (std::size_t i = 0u; i < count * 5u; ++i) {
        if (!detail::finite_bits(rows[i])) {
            res.status = -1;
            return res;
        }
    }

    std::vector<SectionQuad> quads(count);
    for (std::size_t i = 0u; i < count; ++i) {
        if (!build_section_quad(rows + 5u * i, quads[i])) {
            res.status = 0;
            res.denominator_stable = false;
            return res;
        }
    }

    BigInt p_gamma, q_gamma;
    positive_double_ratio(gamma, p_gamma, q_gamma);
    return run_partitioned_quads(quads, p_gamma, q_gamma, max_depth, max_nodes, record_cover);
}

} // namespace partitioned_detail

inline int certify_partitioned_cascade_f32(
    const float* rows,
    std::size_t count,
    double gamma,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 20000u
) {
    return partitioned_detail::produce_partitioned_cascade(rows, count, gamma, max_depth, max_nodes, false).status;
}

inline int certify_partitioned_cascade_f64(
    const double* rows,
    std::size_t count,
    double gamma,
    unsigned max_depth = 48u,
    std::size_t max_nodes = 20000u
) {
    return partitioned_detail::produce_partitioned_cascade(rows, count, gamma, max_depth, max_nodes, false).status;
}

namespace partitioned_verifier_detail {

template <class Float>
struct IeeeSpec;

template <>
struct IeeeSpec<float> {
    using Bits = std::uint32_t;
    static constexpr unsigned frac = 23u, exp = 8u;
    static constexpr int bias = 127;
};

template <>
struct IeeeSpec<double> {
    using Bits = std::uint64_t;
    static constexpr unsigned frac = 52u, exp = 11u;
    static constexpr int bias = 1023;
};

template <class Float>
inline bool decode_exact(Float val, std::int64_t& mant_out, int& exp_out) {
    using S = IeeeSpec<Float>;
    using B = typename S::Bits;
    const B bits = std::bit_cast<B>(val);
    const B exp_mask = (B(1) << S::exp) - 1u;
    const B e = (bits >> S::frac) & exp_mask;
    if (e == exp_mask) return false;
    B m = bits & ((B(1) << S::frac) - 1u);
    if (e != 0u) m |= (B(1) << S::frac);
    if (m == 0u) {
        mant_out = 0;
        exp_out = 0;
        return true;
    }
    int p = (e != 0u ? static_cast<int>(e) : 1) - S::bias - static_cast<int>(S::frac);
    const unsigned tz = std::countr_zero(m);
    m >>= tz;
    p += static_cast<int>(tz);
    const auto sm = static_cast<std::int64_t>(m);
    mant_out = ((bits >> (sizeof(B) * 8u - 1u)) != 0u) ? -sm : sm;
    exp_out = p;
    return true;
}

struct VerifierQuad {
    BigInt n0, n1, n2;
    BigInt d0, d1, d2;
};

template <class Float>
inline int verify_cover_impl(
    const Float* rows,
    std::size_t count,
    double gamma,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations
) {
    if (!rows || !leaves || count == 0u || count > 64u || leaf_count == 0u ||
        leaf_count > DEXTED_DSP_PROOF_MAX_LEAVES || max_operations == 0u || max_operations > 20000000u) {
        return -1;
    }
    std::int64_t gm = 0;
    int ge = 0;
    if (!decode_exact(gamma, gm, ge) || gm <= 0) return -1;
    BigInt p_g(gm), q_g(1);
    if (ge >= 0) p_g <<= static_cast<unsigned>(ge);
    else q_g <<= static_cast<unsigned>(-ge);
    const BigInt p_g2 = p_g * p_g;
    const BigInt q_g2 = q_g * q_g;

    std::vector<VerifierQuad> quads(count);
    for (std::size_t s_idx = 0u; s_idx < count; ++s_idx) {
        std::array<std::int64_t, 5> mants{};
        std::array<int, 5> exps{};
        int scale_shift = 0;
        for (unsigned j = 0u; j < 5u; ++j) {
            if (!decode_exact(rows[5u * s_idx + j], mants[j], exps[j])) return -1;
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
        const BigInt a2_abs = c[4].is_negative() ? -c[4] : c[4];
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
        const BigInt limit = BigInt(1) << lf.depth;
        if (idx >= limit) return 0;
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

    std::size_t ops = 0u;
    for (const auto& pl : parsed) {
        if (ops + count > max_operations) return -3;
        ops += count;

        const BigInt w = BigInt(1) << pl.depth;
        const BigInt u0 = (pl.idx << 1u) - w;
        const BigInt m = u0 + BigInt(1);
        const BigInt u1 = u0 + BigInt(2);
        const BigInt w2 = w * w;
        const BigInt u0_w = u0 * w;
        const BigInt m_w = m * w;
        const BigInt u1_w = u1 * w;
        const BigInt u0_2 = u0 * u0;
        const BigInt u1_2 = u1 * u1;
        const BigInt u0_u1 = u0 * u1;

        BigInt prod_u = q_g2;
        BigInt prod_l = p_g2;
        for (const auto& q : quads) {
            const BigInt dl0 = q.d0 * w2 + q.d1 * u0_w + q.d2 * u0_2;
            const BigInt dl1 = q.d0 * w2 + q.d1 * m_w + q.d2 * u0_u1;
            const BigInt dl2 = q.d0 * w2 + q.d1 * u1_w + q.d2 * u1_2;
            BigInt low_d = dl0 < dl1 ? dl0 : dl1;
            if (dl2 < low_d) low_d = dl2;
            if (low_d <= 0) return 0;

            const BigInt nu0 = q.n0 * w2 + q.n1 * u0_w + q.n2 * u0_2;
            const BigInt nu1 = q.n0 * w2 + q.n1 * m_w + q.n2 * u0_u1;
            const BigInt nu2 = q.n0 * w2 + q.n1 * u1_w + q.n2 * u1_2;
            BigInt high_n(0);
            if (nu0 > high_n) high_n = nu0;
            if (nu1 > high_n) high_n = nu1;
            if (nu2 > high_n) high_n = nu2;

            prod_u *= high_n;
            prod_l *= low_d;
        }
        if (prod_u >= prod_l) return 0;
    }

    return 1;
}

} // namespace partitioned_verifier_detail

inline int verify_partitioned_cover_f32(
    const float* rows,
    std::size_t count,
    double gamma,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return partitioned_verifier_detail::verify_cover_impl(rows, count, gamma, leaves, leaf_count, max_operations);
}

inline int verify_partitioned_cover_f64(
    const double* rows,
    std::size_t count,
    double gamma,
    const dexted_dsp_dyadic_leaf* leaves,
    std::size_t leaf_count,
    std::size_t max_operations = 2000000u
) {
    return partitioned_verifier_detail::verify_cover_impl(rows, count, gamma, leaves, leaf_count, max_operations);
}

} // namespace dexted_dsp
