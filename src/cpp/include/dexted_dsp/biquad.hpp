// SPDX-License-Identifier: MIT
// Exact represented binary32/binary64 coefficients, positive binary64 gamma.
// 1=certified, 0=condition failed, -1=invalid. Header calls may allocate/throw.
#pragma once
#include <boost/multiprecision/cpp_int.hpp>
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <type_traits>

#if defined(__FAST_MATH__) || (defined(_M_FP_FAST) && _M_FP_FAST)
#error "Dexted DSP exact predicates must not be built with fast-math"
#endif

namespace dexted_dsp {
using boost::multiprecision::cpp_int;
static_assert(sizeof(float)==4 && sizeof(double)==8);
static_assert(std::numeric_limits<float>::is_iec559 && std::numeric_limits<double>::is_iec559);
struct Dyadic { std::int64_t mant; int exp; };

namespace detail {
template<class Float> struct Ieee;
template<> struct Ieee<float> {
    using UInt=std::uint32_t;
    static constexpr unsigned fraction_bits=23, exponent_bits=8;
    static constexpr int bias=127;
};
template<> struct Ieee<double> {
    using UInt=std::uint64_t;
    static constexpr unsigned fraction_bits=52, exponent_bits=11;
    static constexpr int bias=1023;
};
template<class Float> inline bool finite_bits(Float x) {
    using F=Ieee<Float>; using U=typename F::UInt;
    const U u=std::bit_cast<U>(x);
    const U mask=(U(1)<<F::exponent_bits)-1;
    return ((u>>F::fraction_bits)&mask)!=mask;
}
inline bool valid_gamma(double x) {
    const auto u=std::bit_cast<std::uint64_t>(x);
    return (u>>63)==0 && u!=0 && finite_bits(x);
}
template<class Float> inline bool abs_at_least_one(Float x) {
    using F=Ieee<Float>; using U=typename F::UInt;
    constexpr unsigned total_bits=sizeof(U)*8;
    const U magnitude=std::bit_cast<U>(x)&((U(1)<<(total_bits-1))-1);
    return magnitude >= (U(F::bias)<<F::fraction_bits);
}
template<class Float> inline Dyadic decode_ieee(Float x) {
    using F=Ieee<Float>; using U=typename F::UInt;
    const U u=std::bit_cast<U>(x);
    const U mask=(U(1)<<F::exponent_bits)-1;
    const U e=(u>>F::fraction_bits)&mask;
    if(e==mask) throw std::invalid_argument("non-finite IEEE coefficient");
    U m=u&((U(1)<<F::fraction_bits)-1);
    if(e) m|=U(1)<<F::fraction_bits;
    if(!m) return {0,0};
    int p=(e?static_cast<int>(e):1)-F::bias-static_cast<int>(F::fraction_bits);
    const unsigned trailing=std::countr_zero(m);
    m>>=trailing; p+=static_cast<int>(trailing);
    const auto signed_m=static_cast<std::int64_t>(m); // at most 53 bits
    return {(u>>(sizeof(U)*8-1))?-signed_m:signed_m,p};
}
template<class Int> inline Int scaled_integer(const Dyadic& d,int shift) {
    if(!d.mant) return Int(0);
    // Never left-shift a negative signed value, including Boost checked types.
    Int out=d.mant<0?-d.mant:d.mant;
    out<<=static_cast<unsigned>(d.exp+shift);
    if(d.mant<0) out=-out;
    return out;
}
template<class Int> inline std::array<Int,3> square_values(const Int& x,const Int& y,const Int& z) {
    const Int delta=x-z;
    return {Int(delta*delta+y*y),Int(2*y*(x+z)),Int(4*x*z)};
}
struct DecodedBiquad {
    std::array<Dyadic,5> row;
    Dyadic gamma;
    int scale_exp=0;
    unsigned width=1;
};
template<class Float> inline DecodedBiquad decode_biquad(const Float* v,double gamma) {
    DecodedBiquad out;
    for(unsigned j=0;j<5;++j) {
        out.row[j]=decode_ieee(v[j]);
        out.scale_exp=std::max(out.scale_exp,-out.row[j].exp);
    }
    out.width=static_cast<unsigned>(out.scale_exp)+1;
    for(const auto& d:out.row) if(d.mant) {
        const auto magnitude=static_cast<std::uint64_t>(d.mant<0?-d.mant:d.mant);
        out.width=std::max(out.width,static_cast<unsigned>(std::bit_width(magnitude)+d.exp+out.scale_exp));
    }
    out.gamma=decode_ieee(gamma);
    return out;
}
template<class Int> inline int biquad_integer_decision(const DecodedBiquad& d) {
    const Int s=Int(1)<<static_cast<unsigned>(d.scale_exp);
    std::array<Int,5> w;
    for(unsigned j=0;j<5;++j) w[j]=scaled_integer<Int>(d.row[j],d.scale_exp);
    const Int a2_abs=w[4]<0?-w[4]:w[4];
    if(a2_abs>=s || s+w[3]+w[4]<=0 || s-w[3]+w[4]<=0) return 0;
    const auto n=square_values(w[0],w[1],w[2]);
    const auto q=square_values(s,w[3],w[4]);
    Int gn=d.gamma.mant,gd=1;
    if(d.gamma.exp>=0) gn<<=static_cast<unsigned>(d.gamma.exp);
    else gd<<=static_cast<unsigned>(-d.gamma.exp);
    gn*=gn;gd*=gd;
    const Int c=gn*q[0]-gd*n[0],b=gn*q[1]-gd*n[1],a=gn*q[2]-gd*n[2];
    if(a-b+c<=0 || a+b+c<=0) return 0;
    if(a>0) {
        const Int twice_a=2*a;
        if(b>-twice_a && b<twice_a && 4*a*c-b*b<=0) return 0;
    }
    return 1;
}
template<unsigned Bits> using CheckedInteger=boost::multiprecision::number<
    boost::multiprecision::cpp_int_backend<Bits,Bits,
        boost::multiprecision::signed_magnitude,boost::multiprecision::checked,void>,
    boost::multiprecision::et_off>;

// The width estimate selects a path, never a mathematical answer. Checked
// arithmetic traps overflow before accepting a result, then exact cpp_int runs.
// Define DEXTED_DSP_DISABLE_FIXED_WIDTH for a same-contract ablation build.
struct BiquadEvaluation { int status; unsigned arithmetic_bits; bool fallback; };
inline BiquadEvaluation evaluate_biquad(const DecodedBiquad& d) {
#ifndef DEXTED_DSP_DISABLE_FIXED_WIDTH
    const unsigned gm=std::bit_width(static_cast<std::uint64_t>(d.gamma.mant));
    const unsigned gwidth=std::max(gm+static_cast<unsigned>(std::max(d.gamma.exp,0)),
                                  1+static_cast<unsigned>(std::max(-d.gamma.exp,0)));
    const unsigned gap_width=2*(d.width+gwidth)+4;
    const unsigned required=2*gap_width+3;
    try {
        if(required<=64) return {biquad_integer_decision<CheckedInteger<64>>(d),64,false};
        if(required<=128) return {biquad_integer_decision<CheckedInteger<128>>(d),128,false};
    } catch(const std::overflow_error&) {
        return {biquad_integer_decision<cpp_int>(d),0,true};
    }
#endif
    return {biquad_integer_decision<cpp_int>(d),0,false};
}
template<class Float> inline int certify_biquad(const Float* v,double gamma) {
    if(!v || !valid_gamma(gamma)) return -1;
    for(unsigned j=0;j<5;++j) if(!finite_bits(v[j])) return -1;
    if(abs_at_least_one(v[4])) return 0;
    return evaluate_biquad(decode_biquad(v,gamma)).status;
}
} // namespace detail

inline Dyadic decode_float(float x) { return detail::decode_ieee(x); }
inline Dyadic decode_double(double x) { return detail::decode_ieee(x); }
inline void positive_double_ratio(double x,cpp_int& n,cpp_int& d) {
    if(!detail::valid_gamma(x)) throw std::invalid_argument("gamma must be positive and finite");
    const auto dy=decode_double(x);
    n=dy.mant; d=1;
    if(dy.exp>=0) n<<=static_cast<unsigned>(dy.exp);
    else d<<=static_cast<unsigned>(-dy.exp);
}
inline void square_coeff(const cpp_int& x,const cpp_int& y,const cpp_int& z,cpp_int out[3]) {
    const auto result=detail::square_values(x,y,z);
    for(unsigned j=0;j<3;++j) out[j]=result[j];
}
inline int certify_biquad_f32(const float* v,double gamma) { return detail::certify_biquad(v,gamma); }
inline int certify_biquad_f64(const double* v,double gamma) { return detail::certify_biquad(v,gamma); }
} // namespace dexted_dsp
