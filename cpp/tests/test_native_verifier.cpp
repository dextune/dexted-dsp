#include <dexted_dsp/verify.hpp>
#include <array>
#include <iostream>
#include <limits>

int main() {
    int errors=0;
    auto expect=[&](bool value,const char* label) {
        if(!value) { ++errors;std::cerr<<label<<'\n'; }
    };
    const std::array<double,5> constant{.5,0,0,0,0};
    const std::array<float,5> constant32{.5f,0,0,0,0};
    const dexted_dsp_dyadic_leaf whole{0,0,0,0};
    auto check=[&](const dexted_dsp_dyadic_leaf* leaves,std::size_t size,int expected,
                   unsigned degree=0,double gamma=1.,std::size_t operations=2000000) {
        expect(dexted_dsp::verify_cascade_cover_f64(constant.data(),1,gamma,leaves,size,degree,operations)==expected,"f64 header cover");
        expect(dexted_dsp_verify_cascade_cover_f64(constant.data(),1,gamma,leaves,size,degree,operations)==expected,"f64 ABI cover");
        expect(dexted_dsp_verify_cascade_cover_f32(constant32.data(),1,gamma,leaves,size,degree,operations)==expected,"f32 ABI cover");
    };
    check(&whole,1,1);
    check(&whole,1,0,1); // incorrect degree
    check(&whole,1,0,0,.5); // equality
    check(&whole,1,-1,0,0.);
    check(&whole,1,-3,0,1.,1); // exhausted verification work
    check(&whole,1,-1,0,1.,0); // invalid caller limit
    check(nullptr,1,0);
    check(&whole,0,0);
    const dexted_dsp_dyadic_leaf reserved{0,0,0,1},outside{0,1,0,0},deep{0,0,129,0};
    check(&reserved,1,0);check(&outside,1,0);check(&deep,1,0);
    const std::array<dexted_dsp_dyadic_leaf,2> reversed{{{0,1,1,0},{0,0,1,0}}};
    check(reversed.data(),2,1);
    const std::array<dexted_dsp_dyadic_leaf,2> duplicate{{{0,0,1,0},{0,0,1,0}}};
    check(duplicate.data(),2,0);
    check(reversed.data(),1,0); // uncovered half
    const std::array<dexted_dsp_dyadic_leaf,2> overlap{{{0,0,0,0},{0,1,1,0}}};
    check(overlap.data(),2,0);
    const std::array<double,5> high_q{2.6702880859375e-05,0,-2.6702880859375e-05,0,.99993896484375};
    expect(dexted_dsp_verify_cascade_cover_f64(high_q.data(),1,1,&whole,1,2,2000000)==0,"whole interval insufficient");
    expect(dexted_dsp_verify_cascade_cover_f64(high_q.data(),1,1,reversed.data(),2,2,2000000)==1,"direct rational child positivity");
    const std::array<double,10> bad_tail{1,0,0,0,1,std::numeric_limits<double>::quiet_NaN(),0,0,0,0};
    expect(dexted_dsp_verify_cascade_cover_f64(bad_tail.data(),2,1,&whole,1,0,2000000)==-1,"invalid coefficient precedence");
    const std::array<double,5> canceled{1,-2,1,-2,1};
    expect(dexted_dsp_verify_cascade_cover_f64(canceled.data(),1,2,&whole,1,0,2000000)==0,"original unstable denominator");
    // Cover [0,1] with every left sibling and the final 2^-128 interval.
    std::vector<dexted_dsp_dyadic_leaf> very_deep;
    dexted_dsp::verifier_detail::Integer i=0;
    for(unsigned depth=1;depth<=128;++depth) {
        very_deep.push_back({static_cast<std::uint64_t>(i>>64),static_cast<std::uint64_t>(i&((dexted_dsp::verifier_detail::Integer(1)<<64)-1)),depth,0});
        i=(i+1)*2;
    }
    very_deep.push_back({std::numeric_limits<std::uint64_t>::max(),std::numeric_limits<std::uint64_t>::max(),128,0});
    check(very_deep.data(),very_deep.size(),1);
    std::cout<<"native verifier tests: "<<(errors?"FAIL":"PASS")<<"\n";
    return errors?1:0;
}
