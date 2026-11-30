#include <dexted_dsp/verify.hpp>
#include <cstdlib>
#include <new>
#include <iostream>
#include <vector>
using namespace dexted_dsp::verifier_detail;
static bool watch=false;
static size_t allocations=0,bytes=0;
void* operator new(std::size_t n) {
    if(watch){++allocations;bytes+=n;}
    if(void* p=std::malloc(n?n:1))return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept{std::free(p);}
void operator delete(void* p,std::size_t) noexcept{std::free(p);}
static unsigned literal_bits(const Integer& x){if(x==0)return 0;const Integer a=x<0?-x:x;return boost::multiprecision::msb(a)+1;}
struct Literal {
    size_t maximum,used=0;
    void tick(){if(used>=maximum)throw VerificationBudgetExceeded();++used;}
    void check(const Rational& r){if(literal_bits(numerator(r))>integer_limit||literal_bits(denominator(r))>integer_limit)throw VerificationBudgetExceeded();}
    Rational add(const Rational&a,const Rational&b){tick();const unsigned an=literal_bits(numerator(a)),ad=literal_bits(denominator(a)),bn=literal_bits(numerator(b)),bd=literal_bits(denominator(b));if(std::max(an+bd,bn+ad)+1>integer_limit||ad+bd>integer_limit)throw VerificationBudgetExceeded();Rational r=a+b;check(r);return r;}
    Rational multiply(const Rational&a,const Rational&b){tick();if(literal_bits(numerator(a))+literal_bits(numerator(b))>integer_limit||literal_bits(denominator(a))+literal_bits(denominator(b))>integer_limit)throw VerificationBudgetExceeded();Rational r=a*b;check(r);return r;}
};
int main(){
    std::vector<Integer> integers{0,1,-1};
    for(unsigned n:{1u,2u,31u,32u,63u,64u,65u,127u,128u,129u,255u,256u,257u,1023u,1024u,4096u,131071u,131072u,262143u,262144u,262145u}){
        Integer x=Integer(1)<<n;
        for(int d:{-1,0,1}){Integer y=x+d;integers.push_back(y);integers.push_back(-y);}
    }
    size_t count=0,errors=0;
    for(const auto& x:integers){++count;if(bits(x)!=literal_bits(x)){++errors;std::cout<<"bit mismatch "<<literal_bits(x)<<'\n';}}
    std::vector<Rational> rationals;
    for(const auto& x:integers){rationals.emplace_back(x);if(x!=0)rationals.push_back(Rational(1)/Rational(x));}
    for(const auto& r:rationals){++count;if(numerator_bits(r)!=literal_bits(numerator(r))||denominator_bits(r)!=literal_bits(denominator(r))){++errors;std::cout<<"component mismatch\n";}}
    for(size_t i=0;i<rationals.size();++i){
        const auto& a=rationals[i];const auto& b=rationals[(i*37+11)%rationals.size()];
        for(size_t cap:{0u,1u,2u})for(int op=0;op<3;++op){
            Literal l{cap};Budget r{cap};Rational x,y;bool lx=true,rx=true;
            try{if(op==0)l.check(a);else if(op==1)x=l.add(a,b);else x=l.multiply(a,b);}catch(const VerificationBudgetExceeded&){lx=false;}
            try{if(op==0)r.check(a);else if(op==1)y=r.add(a,b);else y=r.multiply(a,b);}catch(const VerificationBudgetExceeded&){rx=false;}
            ++count;if(lx!=rx||l.used!=r.used||(lx&&x!=y)){++errors;std::cout<<"budget mismatch "<<i<<' '<<cap<<' '<<op<<'\n';}
        }
    }
    volatile unsigned sink=0;
    allocations=bytes=0;watch=true;
    for(const auto& r:rationals)sink=sink+literal_bits(numerator(r))+literal_bits(denominator(r));
    watch=false;std::cout<<"literal allocations "<<allocations<<" bytes "<<bytes<<'\n';
    allocations=bytes=0;watch=true;
    for(const auto& r:rationals)sink=sink+numerator_bits(r)+denominator_bits(r);
    watch=false;std::cout<<"borrowed allocations "<<allocations<<" bytes "<<bytes<<'\n';
    std::cout<<"integers "<<integers.size()<<" rationals "<<rationals.size()<<" comparisons "<<count<<" errors "<<errors<<" checksum "<<sink<<'\n';
    return errors!=0;
}
