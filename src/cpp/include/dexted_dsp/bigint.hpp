// SPDX-License-Identifier: MIT
// Zero-dependency exact arbitrary-precision signed integer for C++20.
#pragma once

#include <algorithm>
#include <bit>
#include <compare>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <type_traits>
#include <utility>
#include <vector>

namespace dexted_dsp {

template <class T>
concept NonBoolIntegral = std::integral<T> && !std::same_as<std::remove_cv_t<T>, bool>;

class BigInt {
public:
    BigInt() noexcept = default;

    template <NonBoolIntegral T>
    BigInt(T value) {
        if (value == 0) return;
        std::uint64_t mag = 0;
        if constexpr (std::is_signed_v<T>) {
            if (value < 0) {
                neg_ = true;
                mag = static_cast<std::uint64_t>(0) - static_cast<std::uint64_t>(value);
            } else {
                mag = static_cast<std::uint64_t>(value);
            }
        } else {
            mag = static_cast<std::uint64_t>(value);
        }
        const auto lo = static_cast<std::uint32_t>(mag & 0xFFFFFFFFULL);
        const auto hi = static_cast<std::uint32_t>(mag >> 32);
        if (hi != 0) {
            limbs_.reserve(2);
            limbs_.push_back(lo);
            limbs_.push_back(hi);
        } else {
            limbs_.push_back(lo);
        }
    }

    bool is_zero() const noexcept { return limbs_.empty(); }
    bool is_negative() const noexcept { return neg_; }

    unsigned bit_width() const noexcept {
        if (limbs_.empty()) return 0u;
        return static_cast<unsigned>((limbs_.size() - 1u) * 32u + std::bit_width(limbs_.back()));
    }

    explicit operator std::uint64_t() const noexcept {
        if (limbs_.empty()) return 0ULL;
        std::uint64_t out = limbs_[0];
        if (limbs_.size() > 1u) out |= (static_cast<std::uint64_t>(limbs_[1]) << 32);
        return out;
    }

    BigInt operator-() const {
        BigInt out = *this;
        if (!out.limbs_.empty()) out.neg_ = !out.neg_;
        return out;
    }

    friend BigInt abs(const BigInt& x) {
        BigInt out = x;
        out.neg_ = false;
        return out;
    }

    friend bool operator==(const BigInt& a, const BigInt& b) noexcept {
        return a.neg_ == b.neg_ && a.limbs_ == b.limbs_;
    }

    friend std::strong_ordering operator<=>(const BigInt& a, const BigInt& b) noexcept {
        if (a.neg_ != b.neg_) return a.neg_ ? std::strong_ordering::less : std::strong_ordering::greater;
        const int cmp = cmp_abs(a.limbs_, b.limbs_);
        if (cmp == 0) return std::strong_ordering::equal;
        if (!a.neg_) return cmp < 0 ? std::strong_ordering::less : std::strong_ordering::greater;
        return cmp < 0 ? std::strong_ordering::greater : std::strong_ordering::less;
    }

    template <NonBoolIntegral T>
    friend bool operator==(const BigInt& a, T b) { return a == BigInt(b); }

    template <NonBoolIntegral T>
    friend std::strong_ordering operator<=>(const BigInt& a, T b) { return a <=> BigInt(b); }

    BigInt& operator<<=(unsigned shift) {
        if (limbs_.empty() || shift == 0u) return *this;
        const std::size_t word_shift = shift / 32u;
        const unsigned bit_shift = shift % 32u;
        const std::size_t old_n = limbs_.size();
        limbs_.resize(old_n + word_shift + (bit_shift ? 1u : 0u), 0u);
        if (bit_shift == 0u) {
            for (std::size_t i = old_n; i > 0u; --i) limbs_[i - 1u + word_shift] = limbs_[i - 1u];
        } else {
            const std::uint32_t top_carry = limbs_[old_n - 1u] >> (32u - bit_shift);
            for (std::size_t i = old_n; i > 0u; --i) {
                const std::uint32_t hi = limbs_[i - 1u] << bit_shift;
                const std::uint32_t lo = (i > 1u) ? (limbs_[i - 2u] >> (32u - bit_shift)) : 0u;
                limbs_[i - 1u + word_shift] = hi | lo;
            }
            limbs_[old_n + word_shift] = top_carry;
        }
        for (std::size_t i = 0u; i < word_shift; ++i) limbs_[i] = 0u;
        trim();
        return *this;
    }

    BigInt& operator>>=(unsigned shift) {
        if (limbs_.empty() || shift == 0u) return *this;
        const std::size_t word_shift = shift / 32u;
        if (word_shift >= limbs_.size()) {
            limbs_.clear();
            neg_ = false;
            return *this;
        }
        const unsigned bit_shift = shift % 32u;
        const std::size_t new_n = limbs_.size() - word_shift;
        if (bit_shift == 0u) {
            for (std::size_t i = 0u; i < new_n; ++i) limbs_[i] = limbs_[i + word_shift];
        } else {
            for (std::size_t i = 0u; i < new_n; ++i) {
                std::uint32_t val = limbs_[i + word_shift] >> bit_shift;
                if (i + 1u < new_n) val |= limbs_[i + 1u + word_shift] << (32u - bit_shift);
                limbs_[i] = val;
            }
        }
        limbs_.resize(new_n);
        trim();
        return *this;
    }

    friend BigInt operator<<(BigInt a, unsigned shift) {
        a <<= shift;
        return a;
    }

    friend BigInt operator>>(BigInt a, unsigned shift) {
        a >>= shift;
        return a;
    }

    friend BigInt operator&(const BigInt& a, const BigInt& b) {
        const std::size_t n = std::min(a.limbs_.size(), b.limbs_.size());
        BigInt out;
        out.limbs_.resize(n);
        for (std::size_t i = 0u; i < n; ++i) out.limbs_[i] = a.limbs_[i] & b.limbs_[i];
        out.trim();
        return out;
    }

    BigInt& operator+=(const BigInt& rhs) {
        if (rhs.limbs_.empty()) return *this;
        if (limbs_.empty()) {
            *this = rhs;
            return *this;
        }
        if (neg_ == rhs.neg_) {
            add_abs_inplace(limbs_, rhs.limbs_);
        } else {
            const int cmp = cmp_abs(limbs_, rhs.limbs_);
            if (cmp == 0) {
                limbs_.clear();
                neg_ = false;
            } else if (cmp > 0) {
                sub_abs_inplace(limbs_, rhs.limbs_);
            } else {
                std::vector<std::uint32_t> tmp = rhs.limbs_;
                sub_abs_inplace(tmp, limbs_);
                limbs_ = std::move(tmp);
                neg_ = rhs.neg_;
            }
        }
        return *this;
    }

    BigInt& operator-=(const BigInt& rhs) {
        if (rhs.limbs_.empty()) return *this;
        return *this += (-rhs);
    }

    BigInt& operator*=(const BigInt& rhs) {
        *this = (*this) * rhs;
        return *this;
    }

    BigInt& operator/=(const BigInt& rhs) {
        *this = (*this) / rhs;
        return *this;
    }

    BigInt& operator%=(const BigInt& rhs) {
        *this = (*this) % rhs;
        return *this;
    }

    friend BigInt operator+(BigInt a, const BigInt& b) {
        a += b;
        return a;
    }

    friend BigInt operator-(BigInt a, const BigInt& b) {
        a -= b;
        return a;
    }

    friend BigInt operator*(const BigInt& a, const BigInt& b) {
        if (a.limbs_.empty() || b.limbs_.empty()) return BigInt{};
        BigInt out;
        out.neg_ = (a.neg_ != b.neg_);
        out.limbs_.assign(a.limbs_.size() + b.limbs_.size(), 0u);
        for (std::size_t i = 0u; i < a.limbs_.size(); ++i) {
            std::uint64_t carry = 0ULL;
            const std::uint64_t ai = a.limbs_[i];
            for (std::size_t j = 0u; j < b.limbs_.size(); ++j) {
                const std::uint64_t cur = out.limbs_[i + j] + ai * b.limbs_[j] + carry;
                out.limbs_[i + j] = static_cast<std::uint32_t>(cur & 0xFFFFFFFFULL);
                carry = cur >> 32;
            }
            out.limbs_[i + b.limbs_.size()] = static_cast<std::uint32_t>(carry);
        }
        out.trim();
        return out;
    }

    friend std::pair<BigInt, BigInt> divmod(const BigInt& a, const BigInt& b) {
        if (b.limbs_.empty()) throw std::domain_error("BigInt division by zero");
        if (a.limbs_.empty()) return {BigInt{}, BigInt{}};
        const int cmp = cmp_abs(a.limbs_, b.limbs_);
        if (cmp < 0) return {BigInt{}, a};
        if (cmp == 0) {
            BigInt q(1);
            q.neg_ = (a.neg_ != b.neg_);
            return {q, BigInt{}};
        }
        auto [q_limbs, r_limbs] = divmod_abs(a.limbs_, b.limbs_);
        BigInt q, r;
        q.limbs_ = std::move(q_limbs);
        q.neg_ = (a.neg_ != b.neg_);
        q.trim();
        r.limbs_ = std::move(r_limbs);
        r.neg_ = a.neg_;
        r.trim();
        return {std::move(q), std::move(r)};
    }

    friend BigInt operator/(const BigInt& a, const BigInt& b) {
        return divmod(a, b).first;
    }

    friend BigInt operator%(const BigInt& a, const BigInt& b) {
        return divmod(a, b).second;
    }

    template <NonBoolIntegral T>
    friend BigInt operator+(BigInt a, T b) { return a += BigInt(b); }
    template <NonBoolIntegral T>
    friend BigInt operator+(T a, const BigInt& b) { return BigInt(a) + b; }
    template <NonBoolIntegral T>
    friend BigInt operator-(BigInt a, T b) { return a -= BigInt(b); }
    template <NonBoolIntegral T>
    friend BigInt operator-(T a, const BigInt& b) { return BigInt(a) - b; }
    template <NonBoolIntegral T>
    friend BigInt operator*(const BigInt& a, T b) { return a * BigInt(b); }
    template <NonBoolIntegral T>
    friend BigInt operator*(T a, const BigInt& b) { return BigInt(a) * b; }
    template <NonBoolIntegral T>
    friend BigInt operator/(const BigInt& a, T b) { return a / BigInt(b); }
    template <NonBoolIntegral T>
    friend BigInt operator/(T a, const BigInt& b) { return BigInt(a) / b; }
    template <NonBoolIntegral T>
    friend BigInt operator%(const BigInt& a, T b) { return a % BigInt(b); }
    template <NonBoolIntegral T>
    friend BigInt operator%(T a, const BigInt& b) { return BigInt(a) % b; }

private:
    bool neg_ = false;
    std::vector<std::uint32_t> limbs_;

    void trim() noexcept {
        while (!limbs_.empty() && limbs_.back() == 0u) limbs_.pop_back();
        if (limbs_.empty()) neg_ = false;
    }

    static int cmp_abs(const std::vector<std::uint32_t>& a, const std::vector<std::uint32_t>& b) noexcept {
        if (a.size() != b.size()) return a.size() < b.size() ? -1 : 1;
        for (std::size_t i = a.size(); i > 0u; --i) {
            if (a[i - 1u] != b[i - 1u]) return a[i - 1u] < b[i - 1u] ? -1 : 1;
        }
        return 0;
    }

    static void add_abs_inplace(std::vector<std::uint32_t>& a, const std::vector<std::uint32_t>& b) {
        const std::size_t n = std::max(a.size(), b.size());
        a.resize(n, 0u);
        std::uint64_t carry = 0ULL;
        for (std::size_t i = 0u; i < n; ++i) {
            const std::uint64_t bi = i < b.size() ? b[i] : 0ULL;
            const std::uint64_t sum = std::uint64_t(a[i]) + bi + carry;
            a[i] = static_cast<std::uint32_t>(sum & 0xFFFFFFFFULL);
            carry = sum >> 32;
        }
        if (carry != 0ULL) a.push_back(static_cast<std::uint32_t>(carry));
    }

    static void sub_abs_inplace(std::vector<std::uint32_t>& a, const std::vector<std::uint32_t>& b) noexcept {
        std::int64_t borrow = 0;
        for (std::size_t i = 0u; i < a.size(); ++i) {
            const std::int64_t bi = i < b.size() ? std::int64_t(b[i]) : 0;
            std::int64_t diff = std::int64_t(a[i]) - bi - borrow;
            if (diff < 0) {
                diff += (1LL << 32);
                borrow = 1;
            } else {
                borrow = 0;
            }
            a[i] = static_cast<std::uint32_t>(diff);
        }
        while (!a.empty() && a.back() == 0u) a.pop_back();
    }

    static std::pair<std::vector<std::uint32_t>, std::vector<std::uint32_t>> divmod_abs(
        const std::vector<std::uint32_t>& u,
        const std::vector<std::uint32_t>& v
    ) {
        const std::size_t n = v.size();
        const std::size_t m = u.size() - n;
        if (n == 1u) {
            std::vector<std::uint32_t> q(u.size(), 0u);
            std::uint64_t rem = 0ULL;
            const std::uint64_t d0 = v[0];
            for (std::size_t i = u.size(); i > 0u; --i) {
                const std::uint64_t cur = (rem << 32) | u[i - 1u];
                q[i - 1u] = static_cast<std::uint32_t>(cur / d0);
                rem = cur % d0;
            }
            std::vector<std::uint32_t> r;
            if (rem != 0ULL) r.push_back(static_cast<std::uint32_t>(rem));
            return {std::move(q), std::move(r)};
        }

        // Knuth Vol. 2 Algorithm D in base 2^32.
        const unsigned shift = static_cast<unsigned>(std::countl_zero(v[n - 1u]));
        std::vector<std::uint32_t> vn(n, 0u);
        std::vector<std::uint32_t> un(u.size() + 1u, 0u);
        if (shift == 0u) {
            vn = v;
            for (std::size_t i = 0u; i < u.size(); ++i) un[i] = u[i];
        } else {
            for (std::size_t i = n - 1u; i > 0u; --i) {
                vn[i] = (v[i] << shift) | (v[i - 1u] >> (32u - shift));
            }
            vn[0] = v[0] << shift;
            un[u.size()] = u.back() >> (32u - shift);
            for (std::size_t i = u.size() - 1u; i > 0u; --i) {
                un[i] = (u[i] << shift) | (u[i - 1u] >> (32u - shift));
            }
            un[0] = u[0] << shift;
        }

        std::vector<std::uint32_t> q(m + 1u, 0u);
        constexpr std::uint64_t base = 1ULL << 32;
        for (std::size_t jj = m + 1u; jj > 0u; --jj) {
            const std::size_t j = jj - 1u;
            const std::uint64_t top = (std::uint64_t(un[j + n]) << 32) | un[j + n - 1u];
            std::uint64_t qhat = top / vn[n - 1u];
            std::uint64_t rhat = top % vn[n - 1u];
            while (qhat >= base || qhat * vn[n - 2u] > (rhat << 32) + un[j + n - 2u]) {
                --qhat;
                rhat += vn[n - 1u];
                if (rhat >= base) break;
            }

            std::int64_t borrow = 0;
            for (std::size_t i = 0u; i < n; ++i) {
                const std::uint64_t p = qhat * vn[i];
                const std::int64_t sub = std::int64_t(un[j + i]) - borrow - std::int64_t(p & 0xFFFFFFFFULL);
                un[j + i] = static_cast<std::uint32_t>(sub);
                borrow = std::int64_t(p >> 32) - (sub >> 32);
            }
            const std::int64_t sub_top = std::int64_t(un[j + n]) - borrow;
            un[j + n] = static_cast<std::uint32_t>(sub_top);

            if (sub_top < 0) {
                --qhat;
                std::uint64_t carry = 0ULL;
                for (std::size_t i = 0u; i < n; ++i) {
                    const std::uint64_t sum = std::uint64_t(un[j + i]) + vn[i] + carry;
                    un[j + i] = static_cast<std::uint32_t>(sum & 0xFFFFFFFFULL);
                    carry = sum >> 32;
                }
                un[j + n] = static_cast<std::uint32_t>(std::uint64_t(un[j + n]) + carry);
            }
            q[j] = static_cast<std::uint32_t>(qhat);
        }

        std::vector<std::uint32_t> r(n, 0u);
        if (shift == 0u) {
            for (std::size_t i = 0u; i < n; ++i) r[i] = un[i];
        } else {
            for (std::size_t i = 0u; i + 1u < n; ++i) {
                r[i] = (un[i] >> shift) | (un[i + 1u] << (32u - shift));
            }
            r[n - 1u] = un[n - 1u] >> shift;
        }
        return {std::move(q), std::move(r)};
    }
};

template <unsigned Bits>
class CheckedBigInt {
public:
    CheckedBigInt() noexcept = default;

    template <NonBoolIntegral T>
    CheckedBigInt(T value) : v_(value) { enforce(); }

    explicit CheckedBigInt(BigInt value) : v_(std::move(value)) { enforce(); }

    CheckedBigInt operator-() const { return CheckedBigInt(-v_); }

    friend bool operator==(const CheckedBigInt& a, const CheckedBigInt& b) noexcept { return a.v_ == b.v_; }
    friend std::strong_ordering operator<=>(const CheckedBigInt& a, const CheckedBigInt& b) noexcept { return a.v_ <=> b.v_; }

    template <NonBoolIntegral T>
    friend bool operator==(const CheckedBigInt& a, T b) { return a.v_ == b; }
    template <NonBoolIntegral T>
    friend std::strong_ordering operator<=>(const CheckedBigInt& a, T b) { return a.v_ <=> b; }

    CheckedBigInt& operator<<=(unsigned s) {
        v_ <<= s;
        enforce();
        return *this;
    }

    friend CheckedBigInt operator<<(CheckedBigInt a, unsigned s) {
        a <<= s;
        return a;
    }

    CheckedBigInt& operator+=(const CheckedBigInt& rhs) {
        v_ += rhs.v_;
        enforce();
        return *this;
    }

    CheckedBigInt& operator-=(const CheckedBigInt& rhs) {
        v_ -= rhs.v_;
        enforce();
        return *this;
    }

    CheckedBigInt& operator*=(const CheckedBigInt& rhs) {
        v_ *= rhs.v_;
        enforce();
        return *this;
    }

    friend CheckedBigInt operator+(CheckedBigInt a, const CheckedBigInt& b) { return a += b; }
    friend CheckedBigInt operator-(CheckedBigInt a, const CheckedBigInt& b) { return a -= b; }
    friend CheckedBigInt operator*(const CheckedBigInt& a, const CheckedBigInt& b) { return CheckedBigInt(a.v_ * b.v_); }

    template <NonBoolIntegral T>
    friend CheckedBigInt operator*(T a, const CheckedBigInt& b) { return CheckedBigInt(a) * b; }
    template <NonBoolIntegral T>
    friend CheckedBigInt operator*(const CheckedBigInt& a, T b) { return a * CheckedBigInt(b); }

private:
    BigInt v_;
    void enforce() const {
        if (v_.bit_width() > Bits) throw std::overflow_error("checked integer overflow");
    }
};

using cpp_int = BigInt;

} // namespace dexted_dsp
