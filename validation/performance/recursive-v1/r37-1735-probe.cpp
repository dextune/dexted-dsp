#include <dexted_dsp/cascade.hpp>
#include <chrono>
#include <ctime>
#include <cstdlib>
#include <new>
#include <iostream>
#include <string>
#include <iomanip>
static bool measuring=false;
static size_t allocations=0, requested=0;
void* operator new(size_t n) {
    if(measuring){++allocations;requested+=n;}
    if(void* p=std::malloc(n?n:1)) return p;
    throw std::bad_alloc();
}
void* operator new[](size_t n){return ::operator new(n);}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete[](void* p) noexcept {std::free(p);}
void operator delete(void* p,size_t) noexcept {std::free(p);}
void operator delete[](void* p,size_t) noexcept {std::free(p);}
using namespace dexted_dsp;
using namespace dexted_dsp::detail;
template<class F> void phase(F f) {
    allocations=requested=0;
    auto t=std::chrono::steady_clock::now();auto c=std::clock();
    measuring=true;
    f();
    measuring=false;
    auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();
    std::cout<<' '<<ns<<' '<<double(std::clock()-c)/CLOCKS_PER_SEC<<' '<<allocations<<' '<<requested;
}
template<class T> void run(size_t n,double gamma) {
    std::vector<T> v(5*n);
    for(auto& x:v){std::string s;std::cin>>s;x=static_cast<T>(std::strtod(s.c_str(),nullptr));}
    PreparedCascade prep;std::vector<cpp_int> b;CascadeProof proof;
    phase([&]{prep=prepare_cascade(v.data(),n,gamma);});
    if(!prep.stable){std::cout<<" 0 0 0 0 0 0 0 0 0 0 0 0 0\n";return;}
    phase([&]{b=bernstein_scaled(prep.gap);});
    phase([&]{proof.status=positive_cover(prep.gap,48,20000,proof);});
    std::cout<<' '<<proof.status<<' '<<prep.gap.size()-1<<' '<<check_bits(prep.gap)<<' '<<check_bits(b)<<' '<<proof.nodes<<'\n';
}
int main(){
    size_t n;std::string id,p,g;
    while(std::cin>>id>>p>>n>>g){
        std::cout<<id;
        if(p=="float32")run<float>(n,std::strtod(g.c_str(),nullptr));
        else run<double>(n,std::strtod(g.c_str(),nullptr));
    }
}
