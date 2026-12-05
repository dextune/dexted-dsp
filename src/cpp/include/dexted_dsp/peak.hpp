// SPDX-License-Identifier: MIT
// Certified [lower_bound, upper_bound] peak-gain enclosures in standard C++20
// for single biquads and 1..64 SOS cascades.
#pragma once

#include "dexted_dsp/c_api.h"
#include "dexted_dsp/bigint.hpp"
#include "dexted_dsp/biquad.hpp"
#include "dexted_dsp/partitioned.hpp"
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

namespace dexted_dsp {

namespace peak_detail {

struct PosRat {
    BigInt num;
    BigInt den;

    void normalize() {
        if (num.is_zero()) {
            den = BigInt(1);
            return;
        }
        BigInt g = partitioned_detail::gcd_bigint(num, den);
        if (g > 1) {
            num /= g;
            den /= g;
        }
    }
};

inline bool rat_less(const PosRat& a, const PosRat& b) {
    return (a.num * b.den) < (b.num * a.den);
}

inline PosRat rat_mid(const PosRat& a, const PosRat& b) {
    PosRat out{a.num * b.den + b.num * a.den, (a.den * b.den) << 1u};
    out.normalize();
    return out;
}

inline BigInt bigint_isqrt(const BigInt& n) {
    if (n.is_zero()) return BigInt(0);
    const unsigned bw = n.bit_width();
    BigInt x = BigInt(1) << ((bw + 1u) / 2u);
    while (true) {
        BigInt y = (x + n / x) >> 1u;
        if (y >= x) return x;
        x = std::move(y);
    }
}

inline double bigint_to_approx_double(const BigInt& x) {
    if (x.is_zero()) return 0.0;
    const unsigned bw = x.bit_width();
    if (bw <= 64u) {
        return static_cast<double>(static_cast<std::uint64_t>(x));
    }
    const unsigned shift = bw - 53u;
    const auto top = static_cast<std::uint64_t>(x >> shift);
    return std::ldexp(static_cast<double>(top), static_cast<int>(shift));
}

inline int compare_double_to_pos_rat(double cand, const PosRat& r) {
    if (cand <= 0.0) return r.num.is_zero() ? 0 : -1;
    if (!std::isfinite(cand)) return 1;
    const Dyadic d = detail::decode_ieee(cand);
    BigInt cn(d.mant), cd(1);
    if (d.exp >= 0) cn <<= static_cast<unsigned>(d.exp);
    else cd <<= static_cast<unsigned>(-d.exp);
    const BigInt lhs = cn * r.den;
    const BigInt rhs = r.num * cd;
    if (lhs < rhs) return -1;
    if (lhs > rhs) return 1;
    return 0;
}

inline double outward_double(const PosRat& r, bool upper) {
    if (r.num.is_zero()) return 0.0;
    const int nb = static_cast<int>(r.num.bit_width());
    const int db = static_cast<int>(r.den.bit_width());
    const int shift = std::max(0, std::max(nb, db) - 53);
    const double nf = bigint_to_approx_double(shift > 0 ? (r.num >> static_cast<unsigned>(shift)) : r.num);
    const double df = bigint_to_approx_double(shift > 0 ? (r.den >> static_cast<unsigned>(shift)) : r.den);
    double approx = (df > 0.0) ? (nf / df) : std::numeric_limits<double>::infinity();
    if (!std::isfinite(approx)) {
        return upper ? std::numeric_limits<double>::infinity() : std::numeric_limits<double>::max();
    }
    if (approx < 0.0) approx = 0.0;

    if (upper) {
        for (int k = 0; k < 8 && compare_double_to_pos_rat(approx, r) < 0; ++k) {
            approx = std::nextafter(approx, std::numeric_limits<double>::infinity());
        }
        return approx;
    }
    for (int k = 0; k < 8 && compare_double_to_pos_rat(approx, r) > 0; ++k) {
        approx = std::nextafter(approx, 0.0);
    }
    return approx;
}

inline PosRat sample_lower_bound(const std::vector<partitioned_detail::SectionQuad>& quads) {
    PosRat best{BigInt(0), BigInt(1)};
    for (int c : {-1, 0, 1}) {
        BigInt pn(1), pd(1);
        const BigInt cb(c);
        const BigInt c2(c * c);
        for (const auto& q : quads) {
            pn *= (q.n0 + q.n1 * cb + q.n2 * c2);
            pd *= (q.d0 + q.d1 * cb + q.d2 * c2);
        }
        PosRat cur{std::move(pn), std::move(pd)};
        cur.normalize();
        if (rat_less(best, cur)) best = std::move(cur);
    }
    if (best.num.is_zero()) return best;
    const int diff = static_cast<int>(best.den.bit_width()) - static_cast<int>(best.num.bit_width());
    const unsigned scale = static_cast<unsigned>(std::max(24, diff / 2 + 24));
    const BigInt scaled = (best.num << (2u * scale)) / best.den;
    PosRat root{bigint_isqrt(scaled), BigInt(1) << scale};
    root.normalize();
    return root;
}

template <class Float>
inline int compute_cascade_peak(
    const Float* rows,
    std::size_t count,
    unsigned precision_bits,
    unsigned max_depth,
    std::size_t max_nodes,
    dexted_dsp_peak_bounds* out
) {
    if (!rows || !out || count == 0u || count > 64u || precision_bits > 48u ||
        max_depth > 128u || max_nodes == 0u || max_nodes > 100000u) {
        if (out) *out = {0.0, 0.0, 0u, -1};
        return -1;
    }
    for (std::size_t i = 0u; i < count * 5u; ++i) {
        if (!detail::finite_bits(rows[i])) {
            *out = {0.0, 0.0, 0u, -1};
            return -1;
        }
    }

    std::vector<partitioned_detail::SectionQuad> quads(count);
    bool all_zero_num = true;
    for (std::size_t i = 0u; i < count; ++i) {
        if (!partitioned_detail::build_section_quad(rows + 5u * i, quads[i])) {
            *out = {0.0, 0.0, 0u, 0};
            return 0;
        }
        if (quads[i].n0.is_zero() && quads[i].n1.is_zero() && quads[i].n2.is_zero()) {
            // Exact zero section makes entire cascade identically zero
            *out = {0.0, 0.0, 0u, 1};
            return 1;
        }
        all_zero_num = false;
    }
    (void)all_zero_num;

    PosRat lo = sample_lower_bound(quads);
    PosRat hi{lo.num << 1u, lo.den};
    hi.normalize();
    if (rat_less(hi, PosRat{BigInt(1), BigInt(1)})) {
        hi = PosRat{BigInt(1), BigInt(1)};
    }

    bool bracketed = false;
    for (unsigned step = 0u; step < 48u; ++step) {
        const auto r = partitioned_detail::run_partitioned_quads(
            quads, hi.num, hi.den, max_depth, max_nodes, false
        );
        if (r.status == 1) {
            bracketed = true;
            break;
        }
        hi.num <<= 1u;
        hi.normalize();
    }
    if (!bracketed) {
        *out = {0.0, 0.0, 0u, -3};
        return -3;
    }

    // If count == 1 and lo == 0, tighten initial bracket downward if peak < 0.5
    if (count == 1u && lo.num.is_zero()) {
        PosRat probe = hi;
        for (unsigned k = 0u; k < 1075u; ++k) {
            PosRat half{probe.num, probe.den << 1u};
            half.normalize();
            const auto r = partitioned_detail::run_partitioned_quads(
                quads, half.num, half.den, max_depth, max_nodes, false
            );
            if (r.status == 1) {
                hi = std::move(half);
                probe = hi;
            } else {
                if (r.status == 0) lo = std::move(half);
                break;
            }
        }
    }

    unsigned completed = 0u;
    int final_status = 1;
    for (unsigned bit = 0u; bit < precision_bits; ++bit) {
        PosRat mid = rat_mid(lo, hi);
        if (mid.num.is_zero()) break;
        const auto r = partitioned_detail::run_partitioned_quads(
            quads, mid.num, mid.den, max_depth, max_nodes, false
        );
        if (r.status == 1) {
            hi = std::move(mid);
        } else if (r.status == 0) {
            lo = std::move(mid);
        } else {
            final_status = 2; // budget_limited, enclosure remains valid!
            break;
        }
        ++completed;
    }

    out->lower_bound = outward_double(lo, false);
    out->upper_bound = outward_double(hi, true);
    out->refinements = static_cast<std::uint32_t>(completed);
    out->status = final_status;
    return final_status;
}

} // namespace peak_detail

inline int bound_biquad_peak_f32(const float* row, unsigned precision_bits, dexted_dsp_peak_bounds* out) {
    return peak_detail::compute_cascade_peak(row, 1u, precision_bits, 32u, 4096u, out);
}

inline int bound_biquad_peak_f64(const double* row, unsigned precision_bits, dexted_dsp_peak_bounds* out) {
    return peak_detail::compute_cascade_peak(row, 1u, precision_bits, 32u, 4096u, out);
}

inline int bound_cascade_peak_f32(
    const float* rows,
    std::size_t count,
    unsigned precision_bits,
    unsigned max_depth,
    std::size_t max_nodes,
    dexted_dsp_peak_bounds* out
) {
    return peak_detail::compute_cascade_peak(rows, count, precision_bits, max_depth, max_nodes, out);
}

inline int bound_cascade_peak_f64(
    const double* rows,
    std::size_t count,
    unsigned precision_bits,
    unsigned max_depth,
    std::size_t max_nodes,
    dexted_dsp_peak_bounds* out
) {
    return peak_detail::compute_cascade_peak(rows, count, precision_bits, max_depth, max_nodes, out);
}

} // namespace dexted_dsp
