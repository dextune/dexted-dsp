// SPDX-License-Identifier: MIT
// Independent exact-rational dyadic-cover consumer. This header intentionally
// does not include or call the integer producer, its decoder or subdivision.
#pragma once
#include "dexted_dsp/c_api.h"
#include <boost/multiprecision/cpp_int.hpp>
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <type_traits>
#include <vector>

#if defined(__FAST_MATH__) || (defined(_M_FP_FAST) && _M_FP_FAST)
#error "Dexted DSP exact verifiers must not be built with fast-math"
#endif

namespace dexted_dsp {
namespace verifier_detail {
using Integer=boost::multiprecision::cpp_int;
using Rational=boost::multiprecision::cpp_rational;
inline constexpr unsigned integer_limit=262144;
struct VerificationBudgetExceeded : std::runtime_error {
    VerificationBudgetExceeded():std::runtime_error("native verifier resource budget exhausted") {}
};
inline unsigned bits(const Integer& x) {
    if(x==0) return 0;
    const Integer magnitude=x<0?-x:x;
    return boost::multiprecision::msb(magnitude)+1;
}
struct Budget {
    std::size_t maximum, used=0;
    void tick() { if(used>=maximum) throw VerificationBudgetExceeded(); ++used; }
    void check(const Rational& r) {
        if(bits(numerator(r))>integer_limit || bits(denominator(r))>integer_limit)
            throw VerificationBudgetExceeded();
    }
    Rational add(const Rational& a,const Rational& b) {
        tick();
        const unsigned an=bits(numerator(a)),ad=bits(denominator(a));
        const unsigned bn=bits(numerator(b)),bd=bits(denominator(b));
        if(std::max(an+bd,bn+ad)+1>integer_limit || ad+bd>integer_limit)
            throw VerificationBudgetExceeded();
        Rational r=a+b;check(r);return r;
    }
    Rational multiply(const Rational& a,const Rational& b) {
        tick();
        if(bits(numerator(a))+bits(numerator(b))>integer_limit ||
           bits(denominator(a))+bits(denominator(b))>integer_limit)
            throw VerificationBudgetExceeded();
        Rational r=a*b;check(r);return r;
    }
};
// Independent import, without producer's dyadic reduction or scale selection.
// All shifts here apply to nonnegative arbitrary-precision integers.
template<class Float> inline Rational rational_value(Float value) {
    static_assert((sizeof(Float)==4 || sizeof(Float)==8) && std::numeric_limits<Float>::is_iec559);
    constexpr unsigned fraction=sizeof(Float)==4?23:52;
    constexpr unsigned exponent_bits=sizeof(Float)==4?8:11;
    constexpr int bias=sizeof(Float)==4?127:1023;
    using UInt=std::conditional_t<sizeof(Float)==4,std::uint32_t,std::uint64_t>;
    const UInt raw=std::bit_cast<UInt>(value);
    const UInt e=(raw>>fraction)&((UInt(1)<<exponent_bits)-1);
    if(e==((UInt(1)<<exponent_bits)-1)) throw std::invalid_argument("non-finite coefficient");
    Integer num=raw&((UInt(1)<<fraction)-1);
    if(e) num+=Integer(1)<<fraction;
    const int power=(e?static_cast<int>(e):1)-bias-static_cast<int>(fraction);
    Integer den=1;
    if(power>=0) num<<=static_cast<unsigned>(power);
    else den<<=static_cast<unsigned>(-power);
    if(raw>>(sizeof(Float)*8-1)) num=-num;
    return Rational(num)/Rational(den);
}
template<class Float> inline bool finite(Float value) {
    constexpr unsigned fraction=sizeof(Float)==4?23:52;
    constexpr unsigned exponent_bits=sizeof(Float)==4?8:11;
    using UInt=std::conditional_t<sizeof(Float)==4,std::uint32_t,std::uint64_t>;
    const UInt mask=(UInt(1)<<exponent_bits)-1;
    return ((std::bit_cast<UInt>(value)>>fraction)&mask)!=mask;
}
inline std::vector<Rational> squared_magnitude(const Rational& x,const Rational& y,
                                             const Rational& z,Budget& budget) {
    const auto xx=budget.multiply(x,x),yy=budget.multiply(y,y),zz=budget.multiply(z,z);
    const auto xz=budget.multiply(x,z);
    return {budget.add(budget.add(budget.add(xx,yy),zz),budget.multiply(-2,xz)),
            budget.multiply(2,budget.add(budget.multiply(x,y),budget.multiply(y,z))),
            budget.multiply(4,xz)};
}
inline std::vector<Rational> convolution(const std::vector<Rational>& a,
                                        const std::vector<Rational>& b,Budget& budget) {
    std::vector<Rational> out(a.size()+b.size()-1);
    for(std::size_t k=0;k<out.size();++k) {
        const std::size_t first=k>=b.size()?k-b.size()+1:0;
        const std::size_t last=std::min(k,a.size()-1);
        for(std::size_t j=first;j<=last;++j)
            out[k]=budget.add(out[k],budget.multiply(a[j],b[k-j]));
    }
    return out;
}
struct Interval { Integer lo,hi,index;unsigned depth; };
inline bool cover_intervals(const dexted_dsp_dyadic_leaf* leaves,std::size_t count,
                             std::vector<Interval>& result) {
    if(!leaves || count<1 || count>50000) return false;
    result.reserve(count);
    for(std::size_t j=0;j<count;++j) {
        const auto& leaf=leaves[j];
        if(leaf.depth>128 || leaf.reserved!=0) return false;
        const Integer index=(Integer(leaf.index_hi)<<64)+leaf.index_lo;
        if(index>=(Integer(1)<<leaf.depth)) return false;
        result.push_back({index<<(128-leaf.depth),(index+1)<<(128-leaf.depth),index,leaf.depth});
    }
    std::sort(result.begin(),result.end(),[](const auto& a,const auto& b){return a.lo<b.lo;});
    Integer end=0;
    for(const auto& interval:result) { if(interval.lo!=end) return false;end=interval.hi; }
    return end==(Integer(1)<<128);
}
inline bool positive_on_leaf(const std::vector<Rational>& p,const Interval& leaf,
                              const std::vector<std::vector<Integer>>& choose,Budget& budget) {
    const auto n=p.size()-1;
    const Rational denominator=Integer(1)<<leaf.depth;
    const Rational lo=2*Rational(leaf.index)/denominator-1;
    const Rational width=2/denominator;
    std::vector<Rational> lo_powers(n+1),width_powers(n+1),translated(n+1);
    lo_powers[0]=width_powers[0]=1;
    for(std::size_t k=1;k<=n;++k) {
        lo_powers[k]=budget.multiply(lo_powers[k-1],lo);
        width_powers[k]=budget.multiply(width_powers[k-1],width);
    }
    // Substitute c=lo+width*t directly into the rational power polynomial.
    for(std::size_t k=0;k<=n;++k) {
        Rational sum=0;
        for(std::size_t j=k;j<=n;++j)
            sum=budget.add(sum,budget.multiply(budget.multiply(p[j],Rational(choose[j][k])),lo_powers[j-k]));
        translated[k]=budget.multiply(sum,width_powers[k]);
    }
    // Power-to-Bernstein on [0,1], independently of producer's scaled transform.
    for(std::size_t i=0;i<=n;++i) {
        Rational coefficient=0;
        for(std::size_t k=0;k<=i;++k) {
            const Rational factor=Rational(choose[i][k])/Rational(choose[n][k]);
            coefficient=budget.add(coefficient,budget.multiply(translated[k],factor));
        }
        if(coefficient<=0) return false;
    }
    return true;
}
template<class Float> inline int verify_cover(const Float* rows,std::size_t count,double gamma,
                                              const dexted_dsp_dyadic_leaf* leaves,std::size_t leaf_count,
                                              unsigned expected_degree,std::size_t max_operations) {
    if(!rows || count<1 || count>32 || !finite(gamma) ||
       max_operations<1 || max_operations>20000000) return -1;
    const auto gamma_bits=std::bit_cast<std::uint64_t>(gamma);
    if((gamma_bits>>63) || gamma_bits==0) return -1;
    for(std::size_t i=0;i<5*count;++i) if(!finite(rows[i])) return -1;
    if(expected_degree>64) return 0;
    try {
        std::vector<Interval> intervals;
        if(!cover_intervals(leaves,leaf_count,intervals)) return 0;
        Budget budget{max_operations};
        std::vector<Rational> num{1},den{1};
        for(std::size_t j=0;j<count;++j) {
            std::array<Rational,5> v;
            for(std::size_t k=0;k<5;++k) { budget.tick();v[k]=rational_value(rows[5*j+k]); }
            if(v[4]<=-1 || v[4]>=1 || budget.add(budget.add(1,v[3]),v[4])<=0 ||
               budget.add(budget.add(1,-v[3]),v[4])<=0) return 0;
            num=convolution(num,squared_magnitude(v[0],v[1],v[2],budget),budget);
            den=convolution(den,squared_magnitude(1,v[3],v[4],budget),budget);
        }
        const Rational g=rational_value(gamma),gg=budget.multiply(g,g);
        std::vector<Rational> p(num.size());
        for(std::size_t j=0;j<p.size();++j) p[j]=budget.add(budget.multiply(gg,den[j]),-num[j]);
        while(p.size()>1 && p.back()==0) p.pop_back();
        if(expected_degree!=p.size()-1) return 0;
        std::vector<std::vector<Integer>> choose(p.size());
        for(std::size_t i=0;i<p.size();++i) {
            choose[i].resize(i+1);choose[i].front()=choose[i].back()=1;
            for(std::size_t j=1;j<i;++j) choose[i][j]=choose[i-1][j-1]+choose[i-1][j];
        }
        for(const auto& interval:intervals)
            if(!positive_on_leaf(p,interval,choose,budget)) return 0;
        return 1;
    } catch(const VerificationBudgetExceeded&) { return -3; }
}
} // namespace verifier_detail

inline int verify_cascade_cover_f32(const float* rows,std::size_t count,double gamma,
                                   const dexted_dsp_dyadic_leaf* leaves,std::size_t leaf_count,
                                   unsigned degree,std::size_t max_operations=2000000) {
    return verifier_detail::verify_cover(rows,count,gamma,leaves,leaf_count,degree,max_operations);
}
inline int verify_cascade_cover_f64(const double* rows,std::size_t count,double gamma,
                                   const dexted_dsp_dyadic_leaf* leaves,std::size_t leaf_count,
                                   unsigned degree,std::size_t max_operations=2000000) {
    return verifier_detail::verify_cover(rows,count,gamma,leaves,leaf_count,degree,max_operations);
}
} // namespace dexted_dsp
