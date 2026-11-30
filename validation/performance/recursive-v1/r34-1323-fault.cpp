// Linux-only independent allocation fault injection. No production edits.
#include <cstdlib>
#include <new>
#include <iostream>
#include <limits>
#include <array>
#include <dexted_dsp/biquad.hpp>
#include <dexted_dsp/c_api.h>
namespace {
int failure_mode=0; // 0 normal, 1 next allocation, 2 all allocations
unsigned faults=0;
}
void* operator new(std::size_t n) {
    if(failure_mode) {
        ++faults;
        if(failure_mode==1) failure_mode=0;
        throw std::bad_alloc();
    }
    if(void* p=std::malloc(n?n:1)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p,std::size_t) noexcept { std::free(p); }
void* operator new[](std::size_t n){return ::operator new(n);}
void operator delete[](void* p) noexcept {::operator delete(p);}
void operator delete[](void* p,std::size_t) noexcept {::operator delete(p);}
int main() {
    using namespace dexted_dsp;
    const double gamma=std::numeric_limits<double>::denorm_min();
    int errors=0;
    auto expect=[&](bool ok,const char* what) {
        if(!ok){++errors;std::cerr<<"FAIL "<<what<<"\n";}
    };
    detail::BiquadGammaCache<cpp_int> cache;
    unsigned before=faults;
    failure_mode=1;
    const auto* result=cache.get(decode_double(gamma));
    failure_mode=0;
    expect(faults==before+1 && !result && cache.disabled && !cache.squares,
           "actual bad_alloc disables optional preparation");
    expect(!cache.get(decode_double(gamma)),"no retry of failed cache");
    const double rows[20]={0,0,0,0,0, .5,0,0,0,0,
                          0,0,0,0,1, std::numeric_limits<double>::quiet_NaN(),0,0,0,1};
    int normal[4],once[4],always[4],after[4];
    dexted_dsp_batch_f64(rows,4,gamma,normal);
    before=faults;failure_mode=1;
    dexted_dsp_batch_f64(rows,4,gamma,once);
    failure_mode=0;
    expect(faults==before+1,"actual shared-library allocation fault");
    for(unsigned i=0;i<4;++i)
        expect(normal[i]==once[i],"optional setup failure preserves row result");
    before=faults;failure_mode=2;
    dexted_dsp_batch_f64(rows,4,gamma,always);
    failure_mode=0;
    expect(faults>before,"persistent allocation fault exercised");
    expect(always[0]==-2 && always[1]==-2 && always[2]==0 && always[3]==-1,
           "resource errors isolated; early stability and invalid results preserved");
    dexted_dsp_batch_f64(rows,4,gamma,after);
    for(unsigned i=0;i<4;++i) expect(normal[i]==after[i],"no cross-batch cached failure");
    std::cout<<"faults="<<faults<<" errors="<<errors<<" normal=";
    for(int x:normal) std::cout<<x<<",";
    std::cout<<" once=";for(int x:once) std::cout<<x<<",";
    std::cout<<" persistent=";for(int x:always) std::cout<<x<<",";
    std::cout<<"\n";
    return errors?1:0;
}
