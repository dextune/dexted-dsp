#include <dexted_dsp/cascade.hpp>
#include <random>
#include <iostream>
using namespace dexted_dsp;
using namespace dexted_dsp::detail;
int main(){
    std::mt19937_64 rng(20261130);
    unsigned errors=0;
    auto check=[&](std::vector<cpp_int> n,std::vector<cpp_int> d,unsigned i){
        auto a=n,b=d;
        const auto g=gcd(content(a),content(b));
        if(g>1){for(auto& x:a)x/=g;for(auto& x:b)x/=g;}
        normalize_pair(n,d);
        bool equal=a==n&&b==d;
        std::cout<<i<<' '<<a.size()<<' '<<b.size()<<' '<<integer_bits(g)<<' '<<equal<<'\n';
        errors+=!equal;
    };
    for(unsigned i=0;i<1024;++i){
        size_t ns=rng()%66,ds=rng()%66;
        std::vector<cpp_int> n(ns),d(ds);
        unsigned words=1+i%32;
        cpp_int common=1;
        if(i%3==0)common=(cpp_int(1)<<(i%127))+1;
        auto fill=[&](auto& v,bool zero){
            for(auto& x:v){
                if(zero||rng()%7==0){x=0;continue;}
                for(unsigned j=0;j<words;++j){x<<=64;x+=rng();}
                x*=common;if(rng()%2)x=-x;
            }
        };
        fill(n,i%13==0);fill(d,i%17==0);
        if(i%11==0&&!n.empty())n[0]=1;
        check(n,d,i);
    }
    check({}, {},1024);check({0,0},{0,0},1025);
    check({-6,0},{},1026);check({},{-6,12},1027);
    std::cout<<"errors "<<errors<<'\n';return errors!=0;
}
