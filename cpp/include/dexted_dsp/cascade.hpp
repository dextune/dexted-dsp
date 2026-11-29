// SPDX-License-Identifier: MIT
// Exact binary32/binary64 serial-SOS predicate. Offline only.
#pragma once
#include "dexted_dsp/biquad.hpp"
#include <array>
#include <cstddef>
#include <utility>
#include <vector>

namespace dexted_dsp {
namespace detail {
inline constexpr unsigned max_integer_bits=262144;
struct IntegerBudgetExceeded : std::runtime_error {
    IntegerBudgetExceeded():std::runtime_error("native integer bit budget exhausted") {}
};
inline unsigned integer_bits(const cpp_int& x) {
    if(x==0) return 0;
    return boost::multiprecision::msb(x<0?-x:x)+1;
}
inline unsigned check_bits(const std::vector<cpp_int>& values) {
    unsigned largest=0;
    for(const auto& x:values) largest=std::max(largest,integer_bits(x));
    if(largest>max_integer_bits) throw IntegerBudgetExceeded();
    return largest;
}
inline cpp_int gcd(cpp_int a,cpp_int b) {
    if(a<0) a=-a;
    if(b<0) b=-b;
    while(b!=0) { cpp_int r=a%b;a=std::move(b);b=std::move(r); }
    return a;
}
inline cpp_int content(const std::vector<cpp_int>& p) {
    cpp_int g=0;
    for(const auto& x:p) { g=gcd(g,x);if(g==1) break; }
    return g;
}
inline void primitive_positive(std::vector<cpp_int>& p) {
    const auto g=content(p);
    if(g>1) for(auto& x:p) x/=g;
}
inline void normalize_pair(std::vector<cpp_int>& n,std::vector<cpp_int>& d) {
    const auto g=gcd(content(n),content(d));
    // A common POSITIVE scale is removed from both sides of the ratio.
    // Never normalize numerator and denominator independently.
    if(g>1) { for(auto& x:n) x/=g; for(auto& x:d) x/=g; }
}
inline std::vector<cpp_int> multiply(const std::vector<cpp_int>& a,
                                    const std::vector<cpp_int>& b) {
    if(a.empty() || b.empty() || a.size()+b.size()>66)
        throw std::invalid_argument("native polynomial degree must be 0..64");
    const auto estimate=check_bits(a)+check_bits(b)+std::bit_width(std::min(a.size(),b.size()))+1;
    if(estimate>max_integer_bits) throw IntegerBudgetExceeded();
    std::vector<cpp_int> out(a.size()+b.size()-1);
    for(std::size_t i=0;i<a.size();++i)
        for(std::size_t j=0;j<b.size();++j) out[i+j]+=a[i]*b[j];
    check_bits(out);
    return out;
}
inline std::vector<std::vector<cpp_int>> binomials(std::size_t n) {
    if(n>64) throw std::invalid_argument("native polynomial degree must be 0..64");
    std::vector<std::vector<cpp_int>> choose(n+1);
    for(std::size_t i=0;i<=n;++i) {
        choose[i].resize(i+1);choose[i][0]=choose[i][i]=1;
        for(std::size_t j=1;j<i;++j) choose[i][j]=choose[i-1][j-1]+choose[i-1][j];
    }
    return choose;
}
inline std::vector<cpp_int> bernstein_scaled(const std::vector<cpp_int>& p) {
    if(p.empty() || p.size()>65) throw std::invalid_argument("native polynomial degree must be 0..64");
    const std::size_t n=p.size()-1;
    // Includes power conversion, binomial factors, lcm and sums before allocation.
    if(check_bits(p)+4*n*n+4*n+16>max_integer_bits) throw IntegerBudgetExceeded();
    const auto choose=binomials(n);
    cpp_int lcm=1;
    for(std::size_t k=0;k<=n;++k) lcm=(lcm/gcd(lcm,choose[n][k]))*choose[n][k];
    std::vector<cpp_int> power(n+1),bern(n+1);
    for(std::size_t k=0;k<=n;++k) {
        cpp_int acc=0;
        for(std::size_t j=k;j<=n;++j) {
            const cpp_int term=p[j]*choose[j][k];
            if((j-k)%2) acc-=term;else acc+=term;
        }
        power[k]=acc*(cpp_int(1)<<k);
    }
    for(std::size_t i=0;i<=n;++i)
        for(std::size_t k=0;k<=i;++k)
            bern[i]+=power[k]*choose[i][k]*(lcm/choose[n][k]);
    check_bits(bern);
    primitive_positive(bern);
    return bern;
}
inline std::pair<std::vector<cpp_int>,std::vector<cpp_int>> split_scaled(
        const std::vector<cpp_int>& coeffs) {
    if(coeffs.empty() || coeffs.size()>65) throw std::invalid_argument("native Bernstein degree must be 0..64");
    const std::size_t n=coeffs.size()-1;
    if(check_bits(coeffs)+n+2>max_integer_bits) throw IntegerBudgetExceeded();
    std::vector<cpp_int> v=coeffs,left,right;
    left.reserve(n+1);right.reserve(n+1);
    left.push_back(coeffs.front()*(cpp_int(1)<<n));
    right.push_back(coeffs.back()*(cpp_int(1)<<n));
    for(std::size_t r=1;r<=n;++r) {
        for(std::size_t i=0;i<=n-r;++i) v[i]+=v[i+1];
        left.push_back(v[0]*(cpp_int(1)<<(n-r)));
        right.push_back(v[n-r]*(cpp_int(1)<<(n-r)));
    }
    std::reverse(right.begin(),right.end());
    check_bits(left);check_bits(right);
    primitive_positive(left);primitive_positive(right);
    return {std::move(left),std::move(right)};
}
inline int positive_over_interval(const std::vector<cpp_int>& p,
                                 unsigned max_depth,std::size_t max_nodes) {
    struct Node { std::vector<cpp_int> coeffs;unsigned depth; };
    std::vector<Node> stack;
    stack.push_back({bernstein_scaled(p),0});
    std::size_t nodes=0;
    while(!stack.empty()) {
        if(nodes>=max_nodes) return -3;
        Node node=std::move(stack.back());stack.pop_back();++nodes;
        const auto& b=node.coeffs;
        if(b.front()<=0 || b.back()<=0) return 0;
        bool positive=true;
        for(const auto& x:b) if(x<=0) { positive=false;break; }
        if(positive) continue;
        if(node.depth>=max_depth || nodes>=max_nodes) return -3;
        auto [left,right]=split_scaled(b);
        stack.push_back({std::move(right),node.depth+1});
        stack.push_back({std::move(left),node.depth+1});
    }
    return 1;
}

template<class Float> inline int certify_cascade(const Float* rows,std::size_t count,double gamma,
                                                unsigned max_depth,std::size_t max_nodes) {
    if(!rows || count<1 || count>32 || !valid_gamma(gamma) ||
       max_depth>128 || max_nodes<1 || max_nodes>100000) return -1;
    // Invalid rows anywhere in a request take precedence over early rejection.
    for(std::size_t i=0;i<5*count;++i) if(!finite_bits(rows[i])) return -1;
    try {
        std::vector<cpp_int> num{1},den{1};
        for(std::size_t i=0;i<count;++i) {
            const Float* v=rows+5*i;
            if(abs_at_least_one(v[4])) return 0;
            const auto decoded=decode_biquad(v,gamma);
            const cpp_int scale=cpp_int(1)<<decoded.scale_exp;
            std::array<cpp_int,5> w;
            for(unsigned j=0;j<5;++j) w[j]=scaled_integer<cpp_int>(decoded.row[j],decoded.scale_exp);
            if(boost::multiprecision::abs(w[4])>=scale ||
               scale+w[3]+w[4]<=0 || scale-w[3]+w[4]<=0) return 0;
            const auto n=square_values(w[0],w[1],w[2]);
            const auto d=square_values(scale,w[3],w[4]);
            std::vector<cpp_int> nf(n.begin(),n.end()),df(d.begin(),d.end());
            normalize_pair(nf,df);
            num=multiply(num,nf);den=multiply(den,df);
            normalize_pair(num,den);
        }
        cpp_int gn,gd;positive_double_ratio(gamma,gn,gd);
        gn*=gn;gd*=gd;
        if(std::max(integer_bits(gn),integer_bits(gd))+
           std::max(check_bits(num),check_bits(den))+1>max_integer_bits) throw IntegerBudgetExceeded();
        std::vector<cpp_int> gap(num.size());
        for(std::size_t i=0;i<gap.size();++i) gap[i]=gn*den[i]-gd*num[i];
        while(gap.size()>1 && gap.back()==0) gap.pop_back();
        primitive_positive(gap);
        check_bits(gap);
        return positive_over_interval(gap,max_depth,max_nodes);
    } catch(const IntegerBudgetExceeded&) { return -3; }
}
} // namespace detail

// 1=certified, 0=condition failed, -1=invalid, -3=resource-limited unknown.
// Allocation errors may throw: use the C ABI for exception-contained -2 errors.
inline int certify_cascade_f32(const float* rows,std::size_t count,double gamma,
                               unsigned max_depth=48,std::size_t max_nodes=20000) {
    return detail::certify_cascade(rows,count,gamma,max_depth,max_nodes);
}
inline int certify_cascade_f64(const double* rows,std::size_t count,double gamma,
                               unsigned max_depth=48,std::size_t max_nodes=20000) {
    return detail::certify_cascade(rows,count,gamma,max_depth,max_nodes);
}
} // namespace dexted_dsp
