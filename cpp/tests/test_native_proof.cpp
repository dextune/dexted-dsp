#include <dexted_dsp/cascade.hpp>
#include <dexted_dsp/verify.hpp>
#include <array>
#include <iostream>
#include <limits>

int main() {
    int errors=0;
    auto expect=[&](bool value,const char* label) { if(!value) { ++errors;std::cerr<<label<<'\n'; } };
    auto fresh=[] { return dexted_dsp_proof_info{sizeof(dexted_dsp_proof_info),DEXTED_DSP_PROOF_ABI_VERSION,-1,0,0,0,0,0,0}; };
    const std::array<double,5> constant{.5,0,0,0,0};
    const std::array<double,5> high_q{2.6702880859375e-05,0,-2.6702880859375e-05,0,.99993896484375};
    auto info=fresh();
    int code=dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,nullptr,0);
    expect(code==-4 && info.math_status==1 && info.flags==3 && info.required_leaves==1,"size query is not an exported proof");
    std::array<dexted_dsp_dyadic_leaf,3> leaves{{{91,92,93,94},{81,82,83,84},{71,72,73,74}}};
    code=dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,leaves.data()+1,1);
    expect(code==1 && info.math_status==1 && info.flags==7 && info.required_leaves==1,"complete export");
    expect(leaves[1].index_hi==0 && leaves[1].index_lo==0 && leaves[1].depth==0 && leaves[1].reserved==0,"canonical root leaf");
    expect(leaves[0].index_hi==91 && leaves[0].reserved==94 && leaves[2].index_hi==71 && leaves[2].reserved==74,"buffer canaries");
    expect(dexted_dsp_verify_cascade_cover_f64(constant.data(),1,1,leaves.data()+1,1,info.degree,2000000)==1,"independent verification of native export");
    leaves[1]={81,82,83,84};
    code=dexted_dsp_cascade_proof_f64(high_q.data(),1,1,48,20000,&info,leaves.data()+1,1);
    expect(code==-4 && info.flags==3 && info.required_leaves==2,"insufficient buffer sized exactly");
    expect(leaves[1].index_hi==81 && leaves[1].reserved==84,"insufficient buffer untouched");
    std::array<dexted_dsp_dyadic_leaf,2> full;
    code=dexted_dsp_cascade_proof_f64(high_q.data(),1,1,48,20000,&info,full.data(),2);
    expect(code==1 && info.nodes==3 && info.max_depth==1 && info.degree==2,"export telemetry");
    expect(dexted_dsp_verify_cascade_cover_f64(high_q.data(),1,1,full.data(),2,2,2000000)==1,"native producer/consumer high-Q");
    code=dexted_dsp_cascade_proof_f64(high_q.data(),1,1,0,20000,&info,leaves.data()+1,1);
    expect(code==-3 && info.math_status==-3 && !(info.flags&4) && info.required_leaves==0,"unknown has no partial proof");
    expect(leaves[1].index_hi==81 && leaves[1].reserved==84,"unknown buffer untouched");
    code=dexted_dsp_cascade_proof_f64(constant.data(),1,.5,48,20000,&info,leaves.data()+1,1);
    expect(code==0 && info.flags==3 && info.required_leaves==0,"strict equality has no proof");
    code=dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,nullptr,1);
    expect(code==-1 && info.math_status==-1 && info.flags==0,"invalid output pointer fails closed");
    code=dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,leaves.data(),50001);
    expect(code==-1 && info.flags==0,"capacity is bounded");
    info.abi_version=2;
    expect(dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,leaves.data(),3)==-1,"unknown ABI rejected");
    info=fresh();--info.struct_size;
    expect(dexted_dsp_cascade_proof_f64(constant.data(),1,1,48,20000,&info,leaves.data(),3)==-1,"wrong struct size rejected");
    info=fresh();
    const std::array<double,5> unstable{1,-2,1,-2,1};
    expect(dexted_dsp_cascade_proof_f64(unstable.data(),1,2,48,20000,&info,leaves.data(),3)==0 && info.flags==0,"canceled unstable original section");
    const std::array<double,10> invalid_tail{1,0,0,0,1,std::numeric_limits<double>::infinity(),0,0,0,0};
    expect(dexted_dsp_cascade_proof_f64(invalid_tail.data(),2,1,48,20000,&info,leaves.data(),3)==-1,"full request validation before rejection");
    const std::array<float,5> constant32{.5f,0,0,0,0};
    expect(dexted_dsp_cascade_proof_f32(constant32.data(),1,1,48,20000,&info,leaves.data(),3)==1,"binary32 export");
    expect(dexted_dsp_verify_cascade_cover_f32(constant32.data(),1,1,leaves.data(),info.required_leaves,info.degree,2000000)==1,"binary32 native consumer");
    const double tiny=std::numeric_limits<double>::denorm_min();
    const std::array<double,5> subnormal{tiny,0,0,0,0};
    expect(dexted_dsp_cascade_proof_f64(subnormal.data(),1,2*tiny,48,20000,&info,leaves.data(),3)==1,"binary64 subnormal export");
    expect(dexted_dsp_verify_cascade_cover_f64(subnormal.data(),1,2*tiny,leaves.data(),info.required_leaves,info.degree,2000000)==1,"binary64 subnormal consumer");
    // A positive polynomial whose narrow minimum requires indices beyond 64 bits.
    // p(c)=2^200 (3c-1)^2+1, so its exact minimum is strictly positive.
    const dexted_dsp::cpp_int scale=dexted_dsp::cpp_int(1)<<200;
    dexted_dsp::CascadeProof deep;
    expect(dexted_dsp::detail::positive_cover({scale+1,-6*scale,9*scale},128,1000,deep)==1,"deep positive cover generated");
    expect(deep.max_depth>64 && deep.max_depth<=128,"producer exercised high index word");
    // Independent consumer verifies the generated complete topology using a
    // constant positive filter; this check does not stand in for p's positivity.
    expect(dexted_dsp_verify_cascade_cover_f64(constant.data(),1,1,deep.cover.data(),deep.cover.size(),0,2000000)==1,"128-bit exported topology round-trip");
    std::cout<<"native proof export tests: "<<(errors?"FAIL":"PASS")<<"\n";
    return errors?1:0;
}
