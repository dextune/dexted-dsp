// Diagnostic only: separate phase instrumentation, no production edits.
#include <dexted_dsp/biquad.hpp>
#include <chrono>
#include <ctime>
using namespace dexted_dsp::detail;
using clock_type = std::chrono::steady_clock;
template<class T> void paths(const T* rows, size_t n, double gamma, int* out,
                            unsigned long long* counts, unsigned long long* nanos) {
    for(size_t i=0;i<n;++i) {
        const auto* v=rows+5*i;
        auto start=clock_type::now();
        bool valid=valid_gamma(gamma);
        for(unsigned j=0; valid && j<5; ++j) valid=finite_bits(v[j]);
        bool early=valid && abs_at_least_one(v[4]);
        auto gate=clock_type::now();
        nanos[0]+=std::chrono::duration_cast<std::chrono::nanoseconds>(gate-start).count();
        if(!valid) { ++counts[0]; out[i]=-1; continue; }
        if(early) { ++counts[1]; out[i]=0; continue; }
        try {
            auto d=decode_biquad(v,gamma);
            auto decoded=clock_type::now();
            auto e=evaluate_biquad(d);
            auto done=clock_type::now();
            nanos[1]+=std::chrono::duration_cast<std::chrono::nanoseconds>(decoded-gate).count();
            nanos[2]+=std::chrono::duration_cast<std::chrono::nanoseconds>(done-decoded).count();
            ++counts[e.arithmetic_bits==64 ? 2 : e.arithmetic_bits==128 ? 3 : e.fallback ? 5 : 4];
            out[i]=e.status;
        } catch(...) { ++counts[6]; out[i]=-2; }
    }
}
extern "C" void paths_f32(const float* r,size_t n,double g,int* o,unsigned long long* c,unsigned long long* t){paths(r,n,g,o,c,t);}
extern "C" void paths_f64(const double* r,size_t n,double g,int* o,unsigned long long* c,unsigned long long* t){paths(r,n,g,o,c,t);}
