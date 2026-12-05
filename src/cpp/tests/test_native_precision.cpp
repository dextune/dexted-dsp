#include <dexted_dsp/biquad.hpp>
#include <dexted_dsp/cascade.hpp>
#include <dexted_dsp/c_api.h>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <random>
#include <vector>

int main() {
    using namespace dexted_dsp;
    int errors=0;
    auto expect=[&](bool result,const char* label) {
        if(!result) { ++errors;std::cerr<<label<<'\n'; }
    };
    auto check=[&](const std::array<double,5>& row,double gamma,int result) {
        expect(certify_biquad_f64(row.data(),gamma)==result,"f64 header decision");
        expect(dexted_dsp_biquad_f64(row.data(),gamma)==result,"f64 ABI decision");
    };
    const double tiny=std::numeric_limits<double>::denorm_min();
    const double largest=std::numeric_limits<double>::max();
    check({.5,0,0,0,0},1,1);
    check({1,0,0,0,0},1,0);
    check({1,0,0,0,0},std::nextafter(1.,2.),1);
    check({1,0,0,0,0},std::nextafter(1.,0.),0);
    check({tiny,0,0,0,0},tiny,0);
    check({tiny,0,0,0,0},2*tiny,1);
    check({0,0,0,0,0},tiny,1);
    check({largest,0,0,0,0},largest,0);
    check({largest,0,0,0,0},1,0);
    check({.5,-0.,0,0,0},largest,1);
    check({0,0,0,0,std::nextafter(1.,0.)},1,1);
    check({0,0,0,0,1},1,0);
    check({1,0,0,0,0},-0.,-1);
    check({1,0,0,0,0},std::numeric_limits<double>::infinity(),-1);
    check({std::numeric_limits<double>::quiet_NaN(),0,0,0,0},1,-1);
    expect(decode_double(tiny).mant==1 && decode_double(tiny).exp==-1074,"binary64 subnormal decode");
    expect(decode_double(-tiny).mant==-1,"negative subnormal decode");
    expect(decode_double(-0.).mant==0,"negative zero decode");
    expect(decode_double(largest).mant==9007199254740991LL && decode_double(largest).exp==971,
           "binary64 max finite decode");
    expect(decode_float(std::numeric_limits<float>::denorm_min()).exp==-149,"binary32 subnormal decode");

    const std::array<double,5> low{.5,-.25,.125,-.25,.125};
    const auto low_d=detail::decode_biquad(low.data(),1);
    expect(detail::evaluate_biquad(low_d).status==detail::biquad_integer_decision<cpp_int>(low_d),"checked64 agreement");
#ifndef DEXTED_DSP_DISABLE_FIXED_WIDTH
    expect(detail::evaluate_biquad(low_d).arithmetic_bits==64,"checked64 path");
    const std::array<double,5> mid{0x1.00001p-1,0x1p-20,0,-.25,.125};
    const auto mid_d=detail::decode_biquad(mid.data(),1);
    expect(detail::evaluate_biquad(mid_d).arithmetic_bits==128,"checked128 path");
    auto force_overflow=mid_d;
    force_overflow.row[0]={9007199254740991LL,0};
    force_overflow.scale_exp=0;
    for(unsigned j=1;j<5;++j) force_overflow.row[j]={0,0};
    force_overflow.width=1; // Deliberately wrong estimate must still fail safely.
    const auto fallback=detail::evaluate_biquad(force_overflow);
    expect(fallback.fallback && fallback.status==0,"checked overflow falls back exactly");
#endif
    const std::array<double,5> full{.123456789,0,0,-.456789123,.25};
    expect(detail::evaluate_biquad(detail::decode_biquad(full.data(),1)).arithmetic_bits==0,"arbitrary precision path");

    std::mt19937_64 rng(95532026);
    for(unsigned i=0;i<1000;++i) {
        std::array<double,5> row;
        for(auto& v:row) v=static_cast<double>(static_cast<int>(rng()%16384)-8192)/16384.;
        row[4]=static_cast<double>(rng()%8192)/16384.;
        const auto d=detail::decode_biquad(row.data(),1);
        expect(detail::evaluate_biquad(d).status==detail::biquad_integer_decision<cpp_int>(d),"fixed/exact random differential");
    }
    const std::array<double,10> invalid_tail{1,0,0,0,1,
        std::numeric_limits<double>::infinity(),0,0,0,0};
    expect(dexted_dsp_cascade_f64(invalid_tail.data(),2,1,48,20000)==-1,"f64 invalid tail precedence");
    const std::array<float,10> invalid_tail_f32{1,0,0,0,1,
        std::numeric_limits<float>::infinity(),0,0,0,0};
    expect(dexted_dsp_cascade_f32(invalid_tail_f32.data(),2,1,48,20000)==-1,"f32 invalid tail precedence");
    const std::array<double,10> compensating{1,-.75,0,-.125,0,.75,-.09375,0,-.75,0};
    expect(dexted_dsp_cascade_f64(compensating.data(),2,1,48,20000)==1,"f64 compensating cascade");
    expect(dexted_dsp_cascade_f64(compensating.data(),2,.7,48,20000)==0,"f64 cascade rejection");
    const std::array<double,5> high_q{2.6702880859375e-05,0,-2.6702880859375e-05,0,0.99993896484375};
    expect(dexted_dsp_cascade_f64(high_q.data(),1,1,0,20000)==-3,"f64 explicit depth limit");
    expect(dexted_dsp_cascade_f64(high_q.data(),1,1,48,20000)==1,"f64 high-Q");
    std::vector<double> cascade(32*5);
    for(unsigned j=0;j<32;++j) cascade[5*j]=.5;
    expect(dexted_dsp_cascade_f64(cascade.data(),32,1,48,20000)==1,"32 section acceptance");
    expect(dexted_dsp_cascade_f64(cascade.data(),33,1,48,20000)==-1,"section upper bound");
    std::array<int,4> out{117,99,99,173};
    dexted_dsp_batch_f64(compensating.data(),2,1,out.data()+1);
    expect(out[0]==117 && out[3]==173 && out[1]==0 && out[2]==0,"f64 batch and canaries");
    dexted_dsp_batch_f64(nullptr,2,1,out.data()+1);
    expect(out[1]==-1 && out[2]==-1,"f64 null batch");
    expect(dexted_dsp_biquad_f64(nullptr,1)==-1,"f64 null input");
    expect(dexted_dsp_cascade_f64(nullptr,1,1,48,20000)==-1,"f64 null cascade");
    bool budget=false;
    try { detail::multiply({cpp_int(1)<<detail::max_integer_bits},{1}); }
    catch(const detail::IntegerBudgetExceeded&) { budget=true; }
    expect(budget,"multiplication bit limit");
    std::vector<cpp_int> n{0,12,24},d{6,18,30};
    detail::normalize_pair(n,d);
    expect(n==std::vector<cpp_int>({0,2,4}) && d==std::vector<cpp_int>({1,3,5}),"relative scale preserved");

    // Stress BigInt Knuth-D division, shifts, and add-back boundary cases.
    {
        // Classic Knuth D qhat add-back trigger: u = (2^64 - 1) * 2^64, v = (2^32 - 1) * 2^32 + (2^32 - 1)
        const cpp_int u_edge = ((cpp_int(1) << 64) - 1) << 64;
        const cpp_int v_edge = ((cpp_int(1) << 63) + ((cpp_int(1) << 32) - 1));
        const auto [q_e, r_e] = divmod(u_edge, v_edge);
        expect(q_e * v_edge + r_e == u_edge && r_e >= 0 && r_e < v_edge, "Knuth D add-back boundary");

        for (unsigned trial = 0; trial < 10000; ++trial) {
            cpp_int a = 0, b = 0;
            const unsigned a_limbs = 1 + static_cast<unsigned>(rng() % 8);
            const unsigned b_limbs = 1 + static_cast<unsigned>(rng() % 5);
            for (unsigned k = 0; k < a_limbs; ++k) {
                const std::uint32_t word = (trial % 7 == 0) ? 0xFFFFFFFFu : static_cast<std::uint32_t>(rng());
                a = (a << 32) + word;
            }
            for (unsigned k = 0; k < b_limbs; ++k) {
                const std::uint32_t word = (trial % 11 == 0) ? 0xFFFFFFFFu : static_cast<std::uint32_t>(rng());
                b = (b << 32) + word;
            }
            if (b == 0) b = 1;
            if (rng() & 1) a = -a;
            if (rng() & 2) b = -b;
            const cpp_int q = a / b;
            const cpp_int r = a % b;
            if (q * b + r != a || abs(r) >= abs(b) || (r != 0 && (r < 0) != (a < 0))) {
                expect(false, "BigInt randomized divmod identity");
                break;
            }
            const unsigned sh = static_cast<unsigned>(rng() % 100);
            if (a >= 0 && ((a << sh) >> sh) != a) {
                expect(false, "BigInt shift roundtrip");
                break;
            }
        }
    }

    std::cout<<"native precision tests: "<<(errors?"FAIL":"PASS")<<"\n";
    return errors?1:0;
}
