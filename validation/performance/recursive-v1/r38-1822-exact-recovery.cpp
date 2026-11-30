#include <dexted_dsp/verify.hpp>
#include <iostream>
#include <random>
using namespace dexted_dsp::verifier_detail;
using Row=std::vector<Rational>;
using Choose=std::vector<std::vector<Integer>>;
Choose table(std::size_t n){Choose c(n+1);for(std::size_t i=0;i<=n;++i){c[i].resize(i+1);c[i].front()=c[i].back()=1;for(std::size_t j=1;j<i;++j)c[i][j]=c[i-1][j-1]+c[i-1][j];}return c;}
int literal(const Row& t,const Choose& c,Budget& b){
    const auto n=t.size()-1;
    for(std::size_t i=0;i<=n;++i){
        Rational coefficient=0;
        for(std::size_t k=0;k<=i;++k){
            const Rational factor=Rational(c[i][k])/Rational(c[n][k]);
            coefficient=b.add(coefficient,b.multiply(t[k],factor));
        }
        if(coefficient<=0)return 0;
    }
    return 1;
}
struct Result{int code;std::size_t used;};
Result run(const Row& t,const Choose& c,std::size_t cap,bool candidate){
    Budget b{cap};int result=-3;
    try{result=candidate?integer_bernstein_signs(t,c,b):-1;if(result<0)result=literal(t,c,b);}catch(const VerificationBudgetExceeded&){result=-3;}
    return {result,b.used};
}
int main(){
    std::mt19937_64 rng(20261130);std::size_t count=0,fail=0,admitted=0,fallback=0;
    auto compare=[&](const Row& t,const Choose& c,std::size_t cap){
        const auto a=run(t,c,cap,false),b=run(t,c,cap,true);
        ++count;std::cout<<"case "<<count<<' '<<t.size()-1<<' '<<cap<<' '<<a.code<<' '<<a.used<<' '<<b.code<<' '<<b.used<<'\n';if(a.code!=b.code || a.used!=b.used){++fail;std::cerr<<"mismatch "<<t.size()-1<<' '<<cap<<' '<<a.code<<' '<<a.used<<' '<<b.code<<' '<<b.used<<'\n';}
    };
    for(auto n:{0,1,15,16,17,32,64}){
        const auto c=table(n);
        for(unsigned i=0;i<64;++i){
            Row t(n+1);
            for(auto& x:t){
                Integer num=static_cast<long long>(rng()%2001)-1000;
                if(i%4==0)num=abs(num);
                if(i%4==1)num=-abs(num);
                if(i%4==2)num<<=static_cast<unsigned>(rng()%512);
                const Integer den=Integer(1)<<static_cast<unsigned>(rng()%256);
                x=Rational(num)/Rational(den);
            }
            if(i%11==0)t[0]=0;
            if(i%13==0)t[n]=Rational(1)/3;
            Budget guard{100000};
            int fast=integer_bernstein_signs(t,c,guard);
            if(fast<0)++fallback;else ++admitted;
            auto end=run(t,c,100000,false);
            for(auto cap:{std::size_t(0),std::size_t(1),end.used?end.used-1:0,end.used,end.used+1,std::size_t(100000)})compare(t,c,cap);
        }
    }
    // Width rejection before the fast path; literal exits at the first width
    // refusal without constructing a huge common-denominator product.
    Row wide(17,Rational(1));wide[0]=Rational(Integer(1)<<262143);auto c=table(16);
    Budget guard{100000};if(integer_bernstein_signs(wide,c,guard)!=-1 || guard.used!=0)++fail;
    for(auto cap:{std::size_t(0),std::size_t(1),std::size_t(2),std::size_t(100000)})compare(wide,c,cap);
    std::cout<<"comparisons "<<count<<" admitted "<<admitted<<" fallback "<<fallback<<" failures "<<fail<<'\n';
    return fail?1:0;
}
