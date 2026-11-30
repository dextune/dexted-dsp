#include <dexted_dsp/verify.hpp>
#include <iostream>
#include <random>
#include <set>
#include <string>
using namespace dexted_dsp::verifier_detail;
using Vec=std::vector<Rational>;
struct Result { int status; std::size_t used; Vec out; };
Result call(const Vec& a,const Vec& b,std::size_t cap,std::size_t start,bool fast) {
    Budget budget{cap,start};
    try {
        Vec out=fast?convolution(a,b,budget):literal_convolution(a,b,budget);
        return {1,budget.used,std::move(out)};
    } catch(const VerificationBudgetExceeded&) {return {-3,budget.used,{}};}
}
bool same(const Result& x,const Result& y) {
    return x.status==y.status && x.used==y.used && x.out==y.out;
}
int main() {
    std::mt19937 rng(20261130);
    std::size_t total=0, bad=0, admitted=0, declined=0, vectors=0;
    auto check=[&](const Vec& a,const Vec& b,const std::string& id){
        ++vectors;
        const std::size_t cost=2*a.size()*b.size();
        for(std::size_t start:{0u,3u}){
            std::set<std::size_t> caps{start,start+1,start+cost/2,start+cost-1,start+cost,start+cost+1};
            for(auto cap:caps){
                auto literal=call(a,b,cap,start,false),candidate=call(a,b,cap,start,true);
                Budget budget{cap,start};Vec out;bool direct=dyadic_convolution(a,b,budget,out);
                bool ok=same(literal,candidate);
                if(direct){++admitted;ok=ok && literal.status==1 && literal.out==out && literal.used==budget.used;}
                else{++declined;ok=ok && budget.used==start && out.empty();}
                ++total;bad+=!ok;
                std::cout<<id<<' '<<start<<' '<<cap<<' '<<literal.status<<' '<<literal.used<<' '<<candidate.status<<' '<<candidate.used<<' '<<direct<<' '<<ok<<'\n';
            }
        }
    };
    auto randvec=[&](std::size_t n,unsigned max_exp) {
        Vec v;
        for(std::size_t j=0;j<n;++j){
            int num=int(rng()%2001)-1000;
            unsigned exp=rng()%(max_exp+1);
            v.emplace_back(Integer(num),Integer(1)<<exp);
        }
        return v;
    };
    for(unsigned i=0;i<160;++i){
        unsigned n=2+rng()%62,m=2+rng()%std::min(16u,65-n);
        // n+m-1 <=65
        check(randvec(n,i%2?1074:32),randvec(m,i%3?149:512),"random-"+std::to_string(i));
    }
    check(Vec{1},Vec{1,2,3},"scalar");
    check(Vec{0,0,0},Vec{0,0,0},"zero");
    check(Vec{1,-1,1,-1},Vec{1,1},"cancellation");
    check(Vec{Rational(1,3),1},Vec{2,3},"non-dyadic");
    check(Vec{1,2},Vec{Rational(7,9),3},"non-dyadic-right");
    check(Vec(65,1),Vec{1,1},"degree-limit");
    check(Vec{Rational(Integer(1)<<131070),1},Vec{Rational(Integer(1)<<131070),-1},"width-numerator");
    check(Vec{Rational(1,Integer(1)<<131070),1},Vec{Rational(1,Integer(1)<<131070),-1},"width-denominator");
    std::cout<<"summary vectors="<<vectors<<" comparisons="<<total<<" admitted="<<admitted<<" declined="<<declined<<" failures="<<bad<<'\n';
    return bad?1:0;
}
